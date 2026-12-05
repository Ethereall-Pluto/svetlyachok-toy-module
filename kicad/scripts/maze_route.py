"""Small 2-layer grid maze router (A*, 8 directions, vias) for the «Світлячок» board.

All pads are SMD on F.Cu, so B.Cu is free for crossings. Every net is routed as a tree:
start from one pad, repeatedly connect the nearest unconnected pad. Nets that fail are retried
with a different order (rip-up of everything). Clearances follow the board's design rules.
"""
import heapq
import itertools
import random
import sys

import numpy as np
import pcbnew
from pcbnew import FromMM, ToMM
from shapely import contains_xy
from shapely.geometry import LineString, Point, Polygon

from design import BOARD_W, BOARD_H, ORIGIN

G = 0.1           # grid step, mm
TRACK = 0.3       # track width
POWER_TRACK = 0.4
VIA_D, VIA_DRILL = 0.6, 0.3
CLR = 0.2         # copper clearance
MARGIN = 0.03     # safety for grid discretisation
EDGE = 0.35       # copper to board edge
POWER = {'GND', 'VDD', 'VBAT'}
VIA_COST, TURN_COST = 25.0, 0.4

NX, NY = int(round(BOARD_W / G)) + 1, int(round(BOARD_H / G)) + 1
XS = np.arange(NX) * G
YS = np.arange(NY) * G
GX, GY = np.meshgrid(XS, YS, indexing='ij')
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


def width(net):
    return POWER_TRACK if net in POWER else TRACK


def to_board(x, y):
    return x - ORIGIN[0], y - ORIGIN[1]


def pad_polygon(pad):
    o = pad.GetEffectivePolygon().Outline(0)
    return Polygon([to_board(ToMM(o.CPoint(i).x), ToMM(o.CPoint(i).y)) for i in range(o.PointCount())])


def raster(geom):
    """Boolean mask of grid points inside geom (bbox-limited)."""
    minx, miny, maxx, maxy = geom.bounds
    i0, i1 = max(0, int(minx / G) - 1), min(NX, int(maxx / G) + 2)
    j0, j1 = max(0, int(miny / G) - 1), min(NY, int(maxy / G) + 2)
    mask = np.zeros((NX, NY), bool)
    if i0 < i1 and j0 < j1:
        mask[i0:i1, j0:j1] = contains_xy(geom, GX[i0:i1, j0:j1], GY[i0:i1, j0:j1])
    return mask


class Grid:
    """owner[layer] cell: 0 free, k>0 only net k may place a centreline here, -1 nobody."""

    def __init__(self, net_ids):
        self.net_ids = net_ids
        self.owner = np.zeros((2, NX, NY), np.int32)
        edge = (GX < EDGE) | (GX > BOARD_W - EDGE) | (GY < EDGE) | (GY > BOARD_H - EDGE)
        self.owner[:, edge] = -1

    def block(self, layer, geom, net, own_width):
        """Mark copper `geom` of `net`: other nets' centrelines must stay clear."""
        # cells where a centreline of a *different* net would violate clearance
        reach = CLR + MARGIN + max(POWER_TRACK, VIA_D) / 2
        mask = raster(geom.buffer(reach))
        layers = [0, 1] if layer is None else [layer]
        for L in layers:
            cur = self.owner[L]
            nid = self.net_ids[net] if net else -1
            free = mask & (cur == 0)
            cur[free] = nid
            clash = mask & (cur > 0) & (cur != nid)
            cur[clash] = -1

    def allowed(self, layer, net):
        nid = self.net_ids[net]
        o = self.owner[layer]
        return (o == 0) | (o == nid)


def cell_of(x, y):
    return int(round(x / G)), int(round(y / G))


def astar(ok, sources, targets):
    """ok: [2][NX][NY] bool; sources/targets: sets of (l,i,j). Returns path list or None."""
    tlist = np.array([(i, j) for _, i, j in targets])

    def h(i, j):
        d = np.abs(tlist - (i, j))
        return float(np.min(np.maximum(d[:, 0], d[:, 1]) + 0.414 * np.minimum(d[:, 0], d[:, 1])))

    openq = []
    best = {}
    came = {}
    cnt = itertools.count()
    for s in sources:
        best[(s, None)] = 0.0
        heapq.heappush(openq, (h(s[1], s[2]), next(cnt), 0.0, s, None))
    seen = set()
    while openq:
        f, _, g, cur, d = heapq.heappop(openq)
        key = (cur, d)
        if key in seen:
            continue
        seen.add(key)
        if cur in targets:
            path = [cur]
            k = key
            while k in came:
                k = came[k]
                path.append(k[0])
            return path[::-1]
        l, i, j = cur
        for nd in DIRS:
            ni, nj = i + nd[0], j + nd[1]
            if not (0 <= ni < NX and 0 <= nj < NY) or not ok[l][ni, nj]:
                continue
            if nd[0] and nd[1] and not (ok[l][ni, j] and ok[l][i, nj]):
                continue  # no corner cutting
            step = 1.414 if nd[0] and nd[1] else 1.0
            ng = g + step + (TURN_COST if d is not None and d != nd else 0)
            nk = ((l, ni, nj), nd)
            if ng < best.get(nk, 1e18):
                best[nk] = ng
                came[nk] = key
                heapq.heappush(openq, (ng + h(ni, nj), next(cnt), ng, (l, ni, nj), nd))
        # via
        ol = 1 - l
        if ok[ol][i, j] and via_ok(ok, i, j):
            ng = g + VIA_COST
            nk = ((ol, i, j), None)
            if ng < best.get(nk, 1e18):
                best[nk] = ng
                came[nk] = key
                heapq.heappush(openq, (ng + h(i, j), next(cnt), ng, (ol, i, j), None))
    return None


VIA_R = int(np.ceil((VIA_D / 2 - TRACK / 2) / G))


def via_ok(ok, i, j):
    i0, i1, j0, j1 = i - VIA_R, i + VIA_R + 1, j - VIA_R, j + VIA_R + 1
    if i0 < 0 or j0 < 0 or i1 > NX or j1 > NY:
        return False
    return bool(ok[0][i0:i1, j0:j1].all() and ok[1][i0:i1, j0:j1].all())


def simplify(path):
    """Split path into per-layer polylines (corner points) and via locations."""
    segs, vias = [], []
    run = [path[0]]
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]:
            segs.append(run)
            vias.append((a[1], a[2]))
            run = [b]
        else:
            run.append(b)
    segs.append(run)
    polylines = []
    for run in segs:
        if len(run) < 2:
            continue
        pts = [run[0]]
        for k in range(1, len(run) - 1):
            d1 = (run[k][1] - run[k - 1][1], run[k][2] - run[k - 1][2])
            d2 = (run[k + 1][1] - run[k][1], run[k + 1][2] - run[k][2])
            if d1 != d2:
                pts.append(run[k])
        pts.append(run[-1])
        polylines.append((run[0][0], [(float(p[1] * G), float(p[2] * G)) for p in pts]))
    return polylines, [(float(i * G), float(j * G)) for i, j in vias]


def pad_key(pad):
    # pads can share a number (e.g. both '1' pads of a tact switch); each must be reached
    pos = pad.GetPosition()
    return (pad.GetParent().GetReference(), pad.GetNumber(), pos.x, pos.y)


def route_all(board, order):
    nets = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                nets.setdefault(pad.GetNetname(), []).append(pad)
    net_ids = {n: k + 1 for k, n in enumerate(sorted(nets))}
    grid = Grid(net_ids)
    pad_cells = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            poly = pad_polygon(pad)
            net = pad.GetNetname()
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                grid.block(None, poly, None, 0)
                continue
            grid.block(0, poly, net or None, 0)
            if net:
                # pad interior is always usable by its own net
                inner = raster(poly.buffer(-0.05)) | raster(Point(poly.centroid).buffer(G * 0.8))
                pad_cells[pad_key(pad)] = {(0, i, j) for i, j in zip(*np.nonzero(inner))}
                grid.owner[0][inner] = net_ids[net]
    result = []
    for net in order:
        pads = nets[net]
        ids = [pad_key(p) for p in pads]
        tree = set(pad_cells[ids[0]])
        todo = ids[1:]
        while todo:
            ok = [grid.allowed(0, net), grid.allowed(1, net)]
            targets = set().union(*(pad_cells[t] for t in todo))
            path = astar(ok, tree, targets)
            if path is None:
                return None, net
            hit = next(t for t in todo if path[-1] in pad_cells[t])
            todo.remove(hit)
            tree |= set(path) | pad_cells[hit]
            polylines, vias = simplify(path)
            w = width(net)
            for layer, pts in polylines:
                line = LineString(pts)
                grid.block(layer, line.buffer(w / 2), net, w)
                result.append(('track', net, layer, pts, w))
            for vx, vy in vias:
                grid.block(None, Point(vx, vy).buffer(VIA_D / 2), net, VIA_D)
                result.append(('via', net, None, (vx, vy), VIA_D))
    return result, None


def apply(board, items):
    for kind, net, layer, data, w in items:
        n = board.FindNet(net)
        if kind == 'track':
            for a, b in zip(data, data[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(FromMM(a[0] + ORIGIN[0]), FromMM(a[1] + ORIGIN[1])))
                t.SetEnd(pcbnew.VECTOR2I(FromMM(b[0] + ORIGIN[0]), FromMM(b[1] + ORIGIN[1])))
                t.SetWidth(FromMM(w))
                t.SetLayer(pcbnew.F_Cu if layer == 0 else pcbnew.B_Cu)
                t.SetNet(n)
                board.Add(t)
        else:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(FromMM(data[0] + ORIGIN[0]), FromMM(data[1] + ORIGIN[1])))
            v.SetWidth(FromMM(VIA_D))
            v.SetDrill(FromMM(VIA_DRILL))
            v.SetNet(n)
            board.Add(v)


def main(path):
    board = pcbnew.LoadBoard(path)
    names = sorted({p.GetNetname() for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname()})
    signals = [n for n in names if n not in POWER]
    base = signals + ['VBAT', 'VDD', 'GND']
    rng = random.Random(1)
    order = base
    for attempt in range(60):
        items, failed = route_all(board, order)
        if items is not None:
            print(f'routed on attempt {attempt + 1}, order {order}')
            apply(board, items)
            pcbnew.SaveBoard(path, board)
            return
        print(f'attempt {attempt + 1}: failed on {failed}')
        order = [failed] + [n for n in order if n != failed]
        if attempt % 5 == 4:
            rng.shuffle(order)
    sys.exit('routing failed')


if __name__ == '__main__':
    main(sys.argv[1])
