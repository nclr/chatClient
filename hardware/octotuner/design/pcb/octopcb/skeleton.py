"""The board skeleton as a layout module: outline, mounting holes, fiducials and the floorplan planes of
ARCHITECTURE section 7, no block modules.  Used for the real board while the blocks are being brought up
(the blocks are built standalone) and after a netlist change:

    python3 -m octopcb.build skeleton            # = all --layout octopcb/skeleton.py, on the real board

Every part except the holes and fiducials stays parked below the outline, so DRC reports the unconnected
items of the parked parts (the build exits 1 for that reason only); errors and parity must be 0.
"""
from octopcb import floorplan          # loaded as a layout file (build.load_layout), not as a package module


def build(board, route=True):
    floorplan.outline(board)
    floorplan.mounting_holes(board)
    floorplan.fiducials(board)
    floorplan.planes(board)
    return {'skeleton': True}
