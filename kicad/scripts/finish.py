"""Add GND pours on both layers, fill zones, write DRC report."""
import sys

import pcbnew
from pcbnew import FromMM

from design import BOARD_W, BOARD_H, ORIGIN

path, report = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(path)
gnd = board.FindNet('GND')
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetLocalClearance(FromMM(0.3))
    z.SetMinThickness(FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIsFilled(False)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(0, 0), (BOARD_W, 0), (BOARD_W, BOARD_H), (0, BOARD_H)]:
        ol.Append(FromMM(ORIGIN[0] + x), FromMM(ORIGIN[1] + y))
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(path, board)
board = pcbnew.LoadBoard(path)
pcbnew.WriteDRCReport(board, report, pcbnew.EDA_UNITS_MILLIMETRES, True)
