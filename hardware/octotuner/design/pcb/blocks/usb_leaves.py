"""USB leaves block: the two leaf hubs U302 (leaf A, strip A, tuners T1-T4) and U303 (leaf B, strip B,
tuners T5-T8) with all their parts, the hub-to-hub pairs HUBA / HUBB from the root's ports, the eight
USB90 pairs and the eight PWR_EN lines to the cell ports (docs/ARCHITECTURE.md 7.1, rulings U1-U5, S2,
S11-S14, S17, M2, B1, B3, B4, B5).

Zones (ARCHITECTURE 7.1): strip A x 40-200 / y 0-13, strip B x 40-200 / y 92-105, corridor x 200-204 /
y 44-105, plus the notch x 200-204 / y 0-11 that the root block leaves north of its HUBA port.

Frame: one instance at the board origin, unrotated: LOCAL = BOARD coordinates (mm, y down).

REGION.  The block owns two disjoint areas (strip A + notch; corridor + strip B).  A block region is one
polygon, so the two areas are joined by a frame that runs OUTSIDE the board outline (y < 0, x > 241.5,
y > 105) where no copper can exist: the region check then tests exactly the three zones, and the
standalone board (bounding box + 3 mm, clipped to the board) spans x 37-240.

Modules (same directory, prefix usb_leaves_): usb_leaves_geo.py (pair geometry), usb_leaves_a.py (leaf A),
usb_leaves_b.py (leaf B).  Report: docs/layout/usb_leaves.md.

Environment USB_LEAVES_ONLY=A or =B builds one leaf only (debugging; parts, ports and drawing of the other
leaf are left out).  The deliverable is always built without it.
"""
import importlib.util
from pathlib import Path

import os

from octopcb import floorplan


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f'{name}.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


la = _load('usb_leaves_a')
lb = _load('usb_leaves_b')

NAME = 'usb_leaves'

# C-shaped region: strip A + notch, frame outside the board, corridor + strip B (see the docstring)
REGION = [(40.0, -2.0), (243.0, -2.0), (243.0, 107.0), (40.0, 107.0), (40.0, 92.0), (200.0, 92.0),
          (200.0, 44.0), (204.0, 44.0), (204.0, 105.0), (241.5, 105.0), (241.5, 0.0), (204.0, 0.0),
          (204.0, 11.0), (200.0, 11.0), (200.0, 13.0), (40.0, 13.0)]


def _cell_ports():
    out = []
    for k in range(1, 9):
        for name in ('USB_N', 'USB_P', 'PWR_EN'):
            p = floorplan.cell_port(k, name)
            d = 'S' if k <= 4 else 'N'                     # the way the track leaves THIS block
            out.append(dict(name=f'T{k}_{name}', net=p['net'], x=p['x'], y=p['y'], layer='F.Cu', dir=d))
    return out


# USB_LEAVES_ONLY=A / B builds one leaf (iteration aid; the deliverable is built without it)
_ONLY = os.environ.get('USB_LEAVES_ONLY', '')
_A, _B = _ONLY != 'B', _ONLY != 'A'
PORTS = (la.PORTS if _A else []) + (lb.PORTS if _B else []) + _cell_ports()
ALLOW_UNCONNECTED = la.ALLOW_UNCONNECTED + lb.ALLOW_UNCONNECTED


def parts():
    return (la.PARTS if _A else []) + (lb.PARTS if _B else [])


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


def build(blk, route=True):
    rep = {}
    if _A:
        rep['leaf_a'] = la.build(blk, route=route)
    if _B:
        rep['leaf_b'] = lb.build(blk, route=route)
    return rep
