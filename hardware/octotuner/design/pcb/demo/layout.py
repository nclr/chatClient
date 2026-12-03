"""PROOF layout (not the real board): see design/pcb/README.md "Proof".

  rtl_demo_T1   cell 1's RTL2832U U1102 with 29 surrounding parts, at the real cell-1 position
  rtl_demo_T8   the same block rotated 180 degrees with the cell-8 reference / net maps (ruling B4:
                T8 is the bottom-row cell at x 40-80)
  usb_demo      leaf hub A (U302) and the USB90 pair USB_T1_P/N from the hub to the cell-1 port
  rf_demo       a 40 mm RF75 line (RF_T1) between its two real end parts, with a via fence
  twist_demo    the hub-to-hub P/N twist of ruling B3 (Block.twist) on a free piece of the HUBA pair

Board: a 68 x 96 mm window of the real floorplan (same coordinates, same L3 plane table).
"""
from octopcb import blocks, floorplan
from octopcb.ctx import Block

OUTLINE = (36.0, 0.0, 104.0, 96.0)
BLOCKS = ['rtl_demo', 'usb_demo', 'rf_demo', 'twist_demo']
ZOOMS = {                                   # render boxes (board mm)
    'u1102': (53.0, 15.5, 66.0, 28.5),      # 0.4 mm pitch escapes of U1102 (cell 1)
    'cell1': (40.0, 12.0, 80.0, 34.0),
    'cell8': (40.0, 71.0, 80.0, 93.0),
    'usb': (56.0, 0.0, 96.0, 20.0),
    'twist': (77.0, 7.5, 87.0, 12.5),
    'rf': (44.0, 46.0, 96.0, 59.0),
}


def _instances():
    out = []
    for name in BLOCKS:
        if blocks.find(name) is None:
            continue
        mod = blocks.load(name)
        for inst in blocks.instances(mod):
            out.append((mod, inst))
    return out


def refs():
    r = []
    for mod, inst in _instances():
        r += blocks.board_refs(mod, inst)
    return r


def allow_unconnected():
    out = []
    for mod, inst in _instances():
        nm = inst.get('netmap')
        for n in getattr(mod, 'ALLOW_UNCONNECTED', []):
            out.append(nm(n) if callable(nm) else n)
    return sorted(set(out))


def build(board, route=True):
    floorplan.outline(board, *OUTLINE)
    floorplan.planes(board, box=OUTLINE)
    res = {}
    for mod, inst in _instances():
        blk, r = blocks.run(board, mod, inst, **({} if route else {'route': False}))
        res[blk.name] = r
    integrate(board)
    return res


def integrate(board):
    """Integrator-style link (ARCHITECTURE 7.3): the two VMID plane pieces (top-row and bottom-row
    cells) are separate on L3 (the spine between them is GND); on the real board the integrator
    joins them to the power zone.  Here: two power vias and a 0.5 mm track on L4 across the spine."""
    blk = Block(board, 'integrate', region=[(OUTLINE[0], OUTLINE[1]), (OUTLINE[2], OUTLINE[1]),
                                            (OUTLINE[2], OUTLINE[3]), (OUTLINE[0], OUTLINE[3])])
    a, b = (98.0, 40.0), (98.0, 65.0)
    blk.via('VMID', a, power=True)
    blk.via('VMID', b, power=True)
    blk.track('VMID', [a, b], 0.5, layer='B.Cu')
    return blk
