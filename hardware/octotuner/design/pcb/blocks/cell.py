"""Tuner cell (ARCHITECTURE 7.2): R860 U1101 + RTL2832U U1102 + LDO U1104 + 28.8 MHz crystal and
about 80 passives, laid out ONCE for cell 1 in the 40 x 33 mm cell frame and replicated by the
toolkit to the eight positions (top row as drawn, bottom row rotated 180 degrees, ruling S9).

Frame (cell-local, mm): x 0..40 to the right, y 0..33 DOWN; y = 0 is the USB edge (strip A for the
top row), y = 33 the spine edge.  Placement and the hand-drawn copper are written relative to two
anchors (the IC centres) and to pads, in the helper modules next to this file:
  cell_geo.py     placement table, RF input and USB pair
  cell_route.py   the other hand-drawn nets (escapes, crystal, clock, IF pair, switcher, LDO)

Placement in one sentence: the RF input network runs straight up from the RF port at x = 20 into
R860 pin 24; the R860 (rotated 180 degrees: tracking-filter and RF pins towards the spine, crystal,
clock and IF pins towards the RTL2832U) sits left of that line; the crystal is right above R860
pins 8/9; the RTL2832U sits at the USB edge with its USB pads 40/41 on x = 20; its 1.2 V switcher
is at its bottom-right corner; the LDO and the LED are at the USB edge right of the pair.
"""
import importlib.util
from pathlib import Path

from octopcb import floorplan, geom


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f'{name}.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cg = _load('cell_geo')
cr = _load('cell_route')

NAME = 'cell'
REGION = floorplan.CELL_REGION
PORTS = [dict(p) for p in floorplan.CELL_PORTS] + [
    # plane connection: the first of the two 0.6 / 0.3 mm vias from FB1107's input (VMID) to the L3
    # VMID plane under the cell (the second sits 0.8 mm below it); asserted in build()
    dict(name='VMID', net='VMID', x=29.50, y=4.65, layer='In2.Cu', dir='plane'),
]
RING_INSET = 0.50            # ring copper from 0.5 to 1.5 mm inside the cell edge (T9, see report)
RING_W = 1.00
RING_GAPS = [(18.5, 0.0, 24.0, RING_INSET + RING_W + 0.1),        # USB pair + PWR_EN (decree 7.2)
             (18.5, 33.0 - RING_INSET - RING_W - 0.1, 21.5, 33.0)]   # RF_IN (decree 7.2)
ALLOW_UNCONNECTED = []


def parts():
    from octopcb import rules
    from octopcb.netlist import Netlist
    return Netlist(rules.NETLIST).refs_on_sheet('/T1/')


def instances():
    return floorplan.cell_instances()


def place_all(blk):
    blk.place('U1102', *cg.U_RTL, 0, ref_text='silk')
    blk.place('U1101', *cg.U_TUN, 180, ref_text='silk')
    for ref, (x, y, rot) in cg.rf_positions().items():
        blk.place(ref, x, y, rot, ref_text='silk' if ref in cg.SILK_REF else 'fab')
    for ref, (x, y, rot) in cg.table().items():
        blk.place(ref, x, y, rot, ref_text='silk' if ref in cg.SILK_REF else 'fab')


# silkscreen reference positions (cell-local x, y, rotation) of the parts that keep a silk
# reference (ICs, crystal, BAV99, LED, the 3 x 3 mm inductor), chosen clear of pads and mask openings
REF_SILK = {
    'U1102': (12.75, 10.00, 90), 'U1101': (10.00, 27.60, 0), 'U1103': (29.70, 27.00, 90),
    'U1104': (31.60, 7.60, 0), 'Y1101': (22.20, 18.20, 0), 'D1101': (27.00, 30.00, 0),
    'D1102': (35.90, 6.15, 0), 'L1104': (25.50, 16.60, 0),
}


def place_refs(blk):
    from octopcb.pcb import V
    for ref, (x, y, rot) in REF_SILK.items():
        f = blk.board.fp(blk.ref(ref)).Reference()
        f.SetPosition(V(*blk.to_board((x, y))))
        f.SetTextAngleDegrees(blk.tf.angle(rot) % 180)
        f.SetKeepUpright(True)


def build(blk, route=True):
    place_all(blk)
    place_refs(blk)
    rep = {}
    for ref in ('U1101', 'U1102', 'U1104'):
        blk.ep_vias(ref)
    rep['ring'] = blk.ring(geom.rect(RING_INSET, RING_INSET, 40.0 - RING_INSET, 33.0 - RING_INSET),
                           width=RING_W, gaps=RING_GAPS, mask=0.4, via_pitch=2.5)
    rep['rf'] = cg.draw_rf(blk)
    rep['usb'] = cg.draw_usb(blk)
    rep['hand'] = cr.draw(blk)
    vm = rep['hand']['VMID_vias'][0]
    assert abs(vm[0] - PORTS[-1]['x']) < 1e-6 and abs(vm[1] - PORTS[-1]['y']) < 1e-6, vm
    keepouts(blk)
    rep['guard'] = guards(blk)
    if route:
        r = blk.router(layers=('F.Cu', 'B.Cu'), neck_max=3.0, passes=2, layer_cost={'B.Cu': 3.0}, max_expand=1500000, verbose=True)
        rep['router'] = r.route(exclude=ROUTER_EXCLUDE, priority=ROUTER_PRIORITY)
    return rep


def keepouts(blk):
    """L4 rule areas (no tracks, no vias of any net): under the crystal and its two 0 R links
    ("nothing switching under it on any layer") and under the RF input network."""
    y1, r1103, r1120 = blk.pad('Y1101', 1), blk.pad('R1103', 2), blk.pad('R1120', 1)
    x0, x1 = round(y1.x - 1.0, 2), round(r1120.x + 0.6, 2)
    blk.keepout('B.Cu', geom.rect(x0, round(blk.pad('Y1101', 4).y - 0.9, 2), x1, round(r1103.y + 0.4, 2)), vias=False, copper=False,
                name='cell:no L4 tracks under the crystal')
    # L1: nothing under the crystal body (its own nets stop at the outer parts of its pads)
    yc = blk.pad('Y1101', 1).y - 0.85
    xc = blk.pad('Y1101', 1).x + 1.10
    blk.keepout('F.Cu', geom.rect(round(xc - 1.6, 2), round(yc - 1.25, 2), round(xc + 1.6, 2), round(yc + 1.25, 2)),
                name='cell:nothing under the crystal body (L1)')
    blk.keepout('B.Cu', geom.rect(cg.RF_X - 1.5, cg.L1_Y - 1.2, cg.RF_X + 4.6, 33.0), vias=False, copper=False,
                name='cell:no L4 tracks under the RF input')


def guards(blk):
    """Ground vias: a guard around the crystal (pads + 0.9 mm) and a fence on both sides of the RF
    input line, 1.0 mm from its centre.  Candidates that would violate anything are skipped."""
    p1, p3 = blk.pad('Y1101', 1), blk.pad('Y1101', 3)
    x0, x1 = round(p1.x - 0.70 - 0.75, 2), round(p3.x + 0.70 + 0.75, 2)
    y0, y1 = round(p3.y - 0.60 - 0.75, 2), round(p1.y + 0.60 + 0.75, 2)
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    g = blk.fence(ring, pitch=1.0, offset=0.001, sides='left')
    p24 = blk.pad('U1101', 24)
    rf = [(cg.RF_X, 33.0), (cg.RF_X, cg.L1_Y - 0.425), (p24.x, round(p24.y + p24.length / 2 - 0.55, 4))]
    f = blk.fence(rf, pitch=1.2, offset=1.0)
    return {'crystal_guard': [len(g[0]), len(g[1])], 'rf_fence': [len(f[0]), len(f[1])]}


# nets drawn completely by hand (cell_route / cell_geo): the router leaves them alone
ROUTER_EXCLUDE = []
ROUTER_PRIORITY = ['T_SDA_T1', 'EE_SCL_T1']
