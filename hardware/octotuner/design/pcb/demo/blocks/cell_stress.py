"""ROUTER STRESS TEST (not a layout): all 86 parts of tuner cell 1 on a 40 x 33 mm cell, the
RTL2832U group as in rtl_demo, every other part shelf-packed in reading order without electrical
sense, then every non-critical net handed to the router.  It answers two questions for the cell
author: how long does the router take on a whole cell, and is its output DRC-clean when the
placement is poor.  Run:  python3 -m octopcb.build standalone cell_stress
"""
from octopcb import floorplan, geom, rules
from octopcb.netlist import Netlist

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('rtl_demo_for_stress', Path(__file__).with_name('rtl_demo.py'))
rtl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rtl)

NAME = 'cell_stress'
REGION = floorplan.CELL_REGION
PORTS = floorplan.CELL_PORTS
# critical nets are not the router's business: left open here on purpose
ALLOW_UNCONNECTED = ['RF_T1', 'RF_A_T1', 'RF_B_T1', 'TUN_RFIN_T1']


def parts():
    return Netlist(rules.NETLIST).refs_on_sheet('/T1/')


def instances():
    origin, rot = floorplan.cell_transform(1)
    return [dict(name=NAME, origin=origin, rot=rot)]


def build(blk, route=True):
    rtl_parts = set(rtl.parts())
    rtl.build(blk, route=False, ring=False)
    # the other parts: rows from y = 20.5 downwards, largest first
    rest = [r for r in parts() if r not in rtl_parts]

    def size(r):
        bb = blk.board.fp(r).GetBoundingBox(False)
        return bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
    rest.sort(key=lambda r: (-size(r)[1], r))
    x, y, rowh = 1.6, 18.6, 0.0
    for r in rest:
        w, h = size(r)
        w, h = round(w + 0.7, 1), round(h + 0.7, 1)       # some room for vias and escapes
        if x + w > 38.4:
            x, y, rowh = 1.6, y + rowh, 0.0
        blk.place(r, round(x + w / 2, 1), round(y + h / 2, 1), 0)
        x += w
        rowh = max(rowh, h)
    for r in ('U1101', 'U1104'):
        blk.ep_vias(r)
    blk.ring(REGION, width=1.0, gaps=floorplan.CELL_RING_GAPS, via_pitch=2.5)
    rr = None
    if route:
        rr = blk.router(layers=('F.Cu', 'B.Cu'), neck_max=4.0, verbose=True).route()
    return {'router': rr}
