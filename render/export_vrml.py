"""Export the PCB with KiCad 3D models to VRML for Blender: python3 export_vrml.py
Needs KiCad 7 (pcbnew Python module) and the kicad-packages3d models."""
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get('KICAD7_3DMODEL_DIR', '/usr/share/kicad/3dmodels')
os.environ['KICAD6_3DMODEL_DIR'] = os.environ['KICAD7_3DMODEL_DIR'] = MODELS

board = pcbnew.LoadBoard(os.path.join(HERE, '..', 'kicad', 'svetlyachok.kicad_pcb'))
center = board.GetBoardEdgesBoundingBox().GetCenter()
os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
ok = pcbnew.EXPORTER_VRML(board).ExportVRML_File(
    board.GetProject(), '', os.path.join(HERE, 'build', 'board.wrl'), 1.0, True, True, 'shapes',
    pcbnew.ToMM(center.x), pcbnew.ToMM(center.y))
if not ok:
    raise SystemExit('VRML export failed')
