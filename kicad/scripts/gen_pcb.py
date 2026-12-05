"""Build the KiCad 7 PCB from design.py: footprints, nets, outline, rules. Routing is done separately."""
import json
import sys

import pcbnew
from pcbnew import FromMM, VECTOR2I

from design import PARTS, PLACEMENT, BOARD_W, BOARD_H, ORIGIN

FPDIR = '/usr/share/kicad/footprints'
# silkscreen reference positions that would otherwise collide (board mm, relative to part)
REF_OFFSET = {'Q1': (-2.6, 0.0), 'R3': (-2.4, 0.0), 'R5': (1.6, 0.0), 'D1': (0.0, -2.0)}


def pt(x, y):
    return VECTOR2I(FromMM(ORIGIN[0] + x), FromMM(ORIGIN[1] + y))


def set_rules(board):
    ds = board.GetDesignSettings()
    # JLCPCB standard 2-layer capabilities with margin
    ds.m_MinClearance = FromMM(0.2)
    ds.m_TrackMinWidth = FromMM(0.2)
    ds.m_ViasMinSize = FromMM(0.6)
    ds.m_MinThroughDrill = FromMM(0.3)
    ds.m_CopperEdgeClearance = FromMM(0.3)
    ds.m_HoleClearance = FromMM(0.25)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(FromMM(0.2))
    nc.SetTrackWidth(FromMM(0.3))
    nc.SetViaDiameter(FromMM(0.6))
    nc.SetViaDrill(FromMM(0.3))


def add_outline(board):
    corners = [(0, 0), (BOARD_W, 0), (BOARD_W, BOARD_H), (0, BOARD_H)]
    for i in range(4):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(FromMM(0.1))
        seg.SetStart(pt(*corners[i]))
        seg.SetEnd(pt(*corners[(i + 1) % 4]))
        board.Add(seg)


def add_text(board, text, x, y, layer, size=0.8):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    t.SetTextThickness(FromMM(0.15))
    board.Add(t)


MODEL_FIX = {
    'Buzzer_Murata_PKMCS0909E.wrl': 'Buzzer_Murata_PKMCS0909E4000-R1.wrl',
    'Package_SO.3dshapes/SOP-8_3.9x4.9mm_P1.27mm.wrl': 'Package_SO.3dshapes/SOIC-8_3.9x4.9mm_P1.27mm.wrl',
}


def main(out_path, uuids_path):
    syms = json.load(open(uuids_path))['symbols']
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    set_rules(board)

    netinfo = {}

    def net(name):
        if name not in netinfo:
            n = pcbnew.NETINFO_ITEM(board, name)
            board.Add(n)
            netinfo[name] = n
        return netinfo[name]

    for ref, (lib_id, value, fp_id, lcsc, _xy, _rot, pinmap) in PARTS.items():
        lib, name = fp_id.split(':')
        fp = pcbnew.FootprintLoad(f'{FPDIR}/{lib}.pretty', name)
        for model in fp.Models():  # some library footprints point at 3D models that KiCad 7 doesn't ship
            for old, new in MODEL_FIX.items():
                model.m_Filename = model.m_Filename.replace(old, new)
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetFPIDAsString(fp_id)
        fp.SetPath(pcbnew.KIID_PATH('/' + syms[ref]))
        if lcsc:
            fp.SetProperty('LCSC', lcsc)
        x, y, rot = PLACEMENT[ref]
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num in pinmap:
                pad.SetNet(net(pinmap[num]))
        # small silkscreen refs keep the 30 mm board readable
        fp.Reference().SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8)))
        fp.Reference().SetTextThickness(FromMM(0.12))
        fp.Value().SetVisible(False)
        if ref in REF_OFFSET:
            dx, dy = REF_OFFSET[ref]
            fp.Reference().SetTextAngleDegrees(0)
            fp.Reference().SetPosition(pt(x + dx, y + dy))

    add_outline(board)
    add_text(board, 'SVETLYACHOK rev A', BOARD_W / 2, BOARD_H - 1.2, pcbnew.B_SilkS)
    pcbnew.SaveBoard(out_path, board)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
