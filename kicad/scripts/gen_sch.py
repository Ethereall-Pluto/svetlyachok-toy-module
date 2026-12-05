"""Generate a KiCad 7 schematic from design.py: symbols + wire stubs + net labels / power symbols."""
import math
import sys
import uuid

from sexp import Sym, parse, dump, find, first
from design import PROJECT, PARTS, POWER_NETS

LIBDIR = '/usr/share/kicad/symbols'
_libcache = {}

# per-part field offsets (reference, value) relative to the symbol origin
FIELD_AT = {
    'U1': ((-15.24, -6.35), (3.81, 8.89)),
    'BZ1': ((5.08, -2.54), (5.08, 0)),
    'Q1': ((5.08, -2.54), (5.08, 0)),
    'J1': ((-2.54, -5.08), (-2.54, 5.08)),
    'H1': ((-2.54, -3.81), (-2.54, 3.81)),
    'H2': ((-2.54, -3.81), (-2.54, 3.81)),
}


def uid():
    return str(uuid.uuid4())


def lib_symbol(lib_id):
    lib, name = lib_id.split(':')
    if lib not in _libcache:
        _libcache[lib] = parse(open(f'{LIBDIR}/{lib}.kicad_sym').read())[0]
    root = _libcache[lib]
    node = next(s for s in find(root, 'symbol') if s[1] == name)
    ext = first(node, 'extends')
    if ext:
        parent = lib_symbol(f'{lib}:{ext[1]}')
        flat = [Sym('symbol'), lib_id]
        flat += [x for x in node[2:] if isinstance(x, list) and x[0] in ('property', 'pin_names', 'pin_numbers', 'in_bom', 'on_board', 'exclude_from_sim')]
        have = {x[0] for x in flat[2:] if isinstance(x, list)}
        for x in parent[2:]:
            if isinstance(x, list) and x[0] == 'symbol':
                sub = list(x)
                sub[1] = sub[1].replace(ext[1], name, 1)
                flat.append(sub)
            elif isinstance(x, list) and x[0] not in have and x[0] != 'property':
                flat.append(x)
        return flat
    out = list(node)
    out[1] = lib_id
    return out


def pins_of(symnode):
    """pin number -> (x, y, angle) in symbol coords (unit 1 / common)."""
    pins = {}
    for sub in find(symnode, 'symbol'):
        for p in find(sub, 'pin'):
            at = first(p, 'at')
            num = first(p, 'number')[1]
            pins.setdefault(num, (float(at[1]), float(at[2]), float(at[3])))
    return pins


def prop(name, value, x, y, hide=False, rot=0):
    eff = [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]
    if hide:
        eff.append(Sym('hide'))
    return [Sym('property'), name, value, [Sym('at'), x, y, rot], eff]


def prop_at(name, value, x, y, justify=None, hide=False):
    eff = [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]
    if justify:
        eff.append([Sym('justify'), Sym(justify)])
    if hide:
        eff.append(Sym('hide'))
    return [Sym('property'), name, value, [Sym('at'), x, y, 0], eff]


def placed_symbol(lib_id, ref, value, footprint, x, y, rot, pins, root_uuid, lcsc='', extra_hide_ref=False,
                  ref_at=None, val_at=None, justify=None):
    ref_at = ref_at or (x, y - 6.35)
    val_at = val_at or (x, y + 6.35)
    node = [Sym('symbol'), [Sym('lib_id'), lib_id], [Sym('at'), x, y, rot], [Sym('unit'), 1],
            [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')], [Sym('dnp'), Sym('no')],
            [Sym('uuid'), uid()],
            prop_at('Reference', ref, ref_at[0], ref_at[1], justify, hide=extra_hide_ref),
            prop_at('Value', value, val_at[0], val_at[1], justify),
            prop('Footprint', footprint, x, y, hide=True),
            prop('Datasheet', '~', x, y, hide=True)]
    if lcsc:
        node.append(prop('LCSC', lcsc, x, y, hide=True))
    for num in pins:
        node.append([Sym('pin'), num, [Sym('uuid'), uid()]])
    node.append([Sym('instances'), [Sym('project'), PROJECT,
                 [Sym('path'), '/' + root_uuid, [Sym('reference'), ref], [Sym('unit'), 1]]]])
    return node


def rotate(px, py, rot):
    r = math.radians(rot)
    return px * math.cos(r) - py * math.sin(r), px * math.sin(r) + py * math.cos(r)


def main(out_path):
    root_uuid = uid()
    used_libs = {}
    items = []
    pwr_n = 0
    sym_uuids = {}

    def lib(lib_id):
        if lib_id not in used_libs:
            used_libs[lib_id] = lib_symbol(lib_id)
        return used_libs[lib_id]

    def power_symbol(net, x, y, out_deg):
        nonlocal pwr_n
        pwr_n += 1
        lib_id = POWER_NETS[net]
        lib(lib_id)
        body = 270 if net == 'GND' else 90  # symbol's natural body direction
        rot = (out_deg - body) % 360
        vx = x + 5.08 * math.cos(math.radians(out_deg))
        vy = y - 5.08 * math.sin(math.radians(out_deg))
        items.append(placed_symbol(lib_id, f'#PWR0{pwr_n:02d}', net, '', x, y, rot, ['1'], root_uuid, extra_hide_ref=True,
                                   ref_at=(x, y), val_at=(round(vx, 2), round(vy, 2))))

    for ref, (lib_id, value, fp, lcsc, (sx, sy), srot, pinmap) in PARTS.items():
        sym = lib(lib_id)
        pins = pins_of(sym)
        if ref in FIELD_AT:
            (rdx, rdy), (vdx, vdy) = FIELD_AT[ref]
            kw = dict(ref_at=(sx + rdx, sy + rdy), val_at=(sx + vdx, sy + vdy), justify='left')
        elif pins and all(int(a) in (90, 270) for _, _, a in pins.values()):
            kw = dict(ref_at=(sx + 2.54, sy - 1.27), val_at=(sx + 2.54, sy + 1.27), justify='left')
        else:
            kw = dict(ref_at=(sx, sy - 3.81), val_at=(sx, sy + 3.81))
        node = placed_symbol(lib_id, ref, value, fp, sx, sy, srot, sorted(pins), root_uuid, lcsc, **kw)
        sym_uuids[ref] = first(node, 'uuid')[1]
        items.append(node)
        for num, net in pinmap.items():
            px, py, ang = pins[num]
            rx, ry = rotate(px, py, srot)
            x0, y0 = round(sx + rx, 2), round(sy - ry, 2)
            out = (ang + 180 + srot) % 360
            dx, dy = round(math.cos(math.radians(out))), -round(math.sin(math.radians(out)))
            x1, y1 = round(x0 + 2.54 * dx, 2), round(y0 + 2.54 * dy, 2)
            items.append([Sym('wire'), [Sym('pts'), [Sym('xy'), x0, y0], [Sym('xy'), x1, y1]],
                          [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')]], [Sym('uuid'), uid()]])
            if net in POWER_NETS:
                power_symbol(net, x1, y1, out)
            else:
                just = {0: 'left', 90: 'left', 180: 'right', 270: 'right'}[int(out)]
                items.append([Sym('label'), net, [Sym('at'), x1, y1, int(out)],
                              [Sym('fields_autoplaced')],
                              [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('justify'), Sym(just), Sym('bottom')]],
                              [Sym('uuid'), uid()]])
        # unconnected pins (none expected except mounting holes)

    # PWR_FLAGs on VBAT, VDD, GND so ERC knows these nets are driven by the battery
    lib('power:PWR_FLAG')
    flag_y = 25.4
    for i, net in enumerate(['VBAT', 'VDD', 'GND']):
        fx = 33.02 + i * 15.24
        pwr_n += 1
        items.append(placed_symbol('power:PWR_FLAG', f'#FLG0{i + 1}', 'PWR_FLAG', '', fx, flag_y, 0, ['1'], root_uuid, extra_hide_ref=True,
                                   ref_at=(fx, flag_y), val_at=(fx, flag_y - 5.08)))
        items.append([Sym('wire'), [Sym('pts'), [Sym('xy'), fx, flag_y], [Sym('xy'), fx, flag_y + 2.54]],
                      [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')]], [Sym('uuid'), uid()]])
        if net in POWER_NETS:
            power_symbol(net, fx, flag_y + 2.54, 270)
        else:
            items.append([Sym('label'), net, [Sym('at'), fx, flag_y + 2.54, 0], [Sym('fields_autoplaced')],
                          [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('justify'), Sym('left'), Sym('bottom')]],
                          [Sym('uuid'), uid()]])

    notes = [
        ('Світлячок — тестовий модуль дерев\'яної іграшки. Живлення 3xAAA через JST PH, захист SS14.', 25.4, 190.5),
        ('Усі SMD з одного боку. TP1-TP3 — пади під pogo-pin для заводської прошивки (SWIO) і самотесту.', 25.4, 195.58),
    ]
    for text, x, y in notes:
        items.append([Sym('text'), text, [Sym('at'), x, y, 0],
                      [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('justify'), Sym('left'), Sym('bottom')]],
                      [Sym('uuid'), uid()]])

    doc = [Sym('kicad_sch'), [Sym('version'), 20230121], [Sym('generator'), Sym('eeschema')],
           [Sym('uuid'), root_uuid], [Sym('paper'), 'A4'],
           [Sym('title_block'), [Sym('title'), 'Svetlyachok'], [Sym('date'), '2026-12-05'], [Sym('rev'), 'A'],
            [Sym('comment'), 1, 'CH32V003J4M6, 3xAAA, 3 LED + piezo']],
           [Sym('lib_symbols')] + list(used_libs.values())]
    doc += items
    doc.append([Sym('sheet_instances'), [Sym('path'), '/', [Sym('page'), '1']]])
    open(out_path, 'w').write(dump(doc) + '\n')
    return root_uuid, sym_uuids


if __name__ == '__main__':
    import json
    root, syms = main(sys.argv[1])
    json.dump({'root': root, 'symbols': syms}, open(sys.argv[2], 'w'), indent=1)
