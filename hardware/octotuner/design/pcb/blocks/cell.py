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

Rulings of ARCHITECTURE section 11 applied here (docs/layout/cell.md has the numbers):
  B1  RTL2832U pin 42 (+1V2_USB) escapes inside ESCAPE_U1102 straight into C1140, which now stands at
      the pin beside the USB pair (the pair leaves pads 40 / 41 as a 0.20 / 0.15 mm neck up to y 4.05);
      pins 43..46 fan to a new 0402 row (pin 47's cap C1136 stands at the pin since phase 3d, ruling V13);
      the boxed-in supply caps are fed by vias on their pin routes.
  Phase 3d (docs/layout/cell.md section 10): V3 via webs, V7 ring via at x 15.0, V9 LDO body ring,
  V10 test pad TP1101 at C1144, V13 C1105 / C1136 / C1133 at their pins, V15 two GND vias at U1104's pad.
  B4  nothing to do in the block: instances() is floorplan.cell_instances() (T5 at x 160-200, T8 at
      x 40-80); standalone/cell/replicate.py checks the 32 ports against floorplan.cell_port.
  B8  crystal guard of seven hand-placed GND vias within 1.3 mm of the crystal outline (guards()).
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
    # TP1101 (ruling V10): the library's ${REFERENCE} user text on F.Fab would stand over the T9 ring
    # (KiCad 9 does not keep a hidden flag on footprint user texts, so it is removed); the fab reference
    # at the pad centre names the pad, the silk label "3V3" (cell_route) its rail
    fp = blk.board.fp(blk.ref('TP1101'))
    for g in [g for g in fp.GraphicalItems() if g.GetClass() == 'PCB_TEXT' and g.GetText() == '${REFERENCE}']:
        fp.Remove(g)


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
    """Rule areas.  L4: no tracks of any net (vias allowed, the GND pour stays) under the crystal and its
    two 0 R links ("nothing switching under it on any layer") and under the RF input network.  L1: no
    copper of any net under the crystal body (its own nets stop at the outer parts of its pads)."""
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
    """Ground vias.  Crystal guard (ARCHITECTURE 7.2 and ruling B8: at least six GND vias within 3 mm of
    the crystal outline), placed by hand relative to the crystal pads, every one within 1.3 mm of the
    body outline:
      below    three vias on a 0.30 mm GND track at 1.35 mm under the pad row, joined to the crystal's
               GND pad 2 (lid) by a straight track: the lid has its own two vias;
      left     two vias between the crystal and C1114 (moved 0.20 mm left for them): one between the
               Y_P4 and XTAL_Y links, one that also takes C1114's GND pad;
      above    the GND vias of C1125 (top left) and C1131 (top right) drawn in cell_route.
    The RF input fence: GND vias on both sides of the RF input line, 1.0 mm from its centre."""
    p1, p2 = blk.pad('Y1101', 1), blk.pad('Y1101', 2)
    yb = round(p2.y + 1.35, 4)
    below = [(round(p2.x - 1.30, 4), yb), (round(p2.x - 0.55, 4), yb), (round(p2.x + 0.45, 4), yb)]
    blk.track('GND', [below[0], below[-1]], 0.30)
    blk.track('GND', [(p2.x, round(p2.y + p2.h / 2 - 0.05, 4)), (p2.x, yb)], 0.30)   # from below the L1 body keep-out
    xl = round(p1.x - 1.10, 4)
    c1114 = blk.pad('C1114', 2)
    yi = round((blk.pad('C1114', 1).y + cr.Y_P4_VIA[1]) / 2 - 0.01, 2)   # between the XTAL_Y and Y_P4 links
    left = [(xl, yi), (xl, c1114.y)]
    blk.track('GND', [c1114.xy, left[1]], 0.30)
    for v in below + left:
        blk.via('GND', v)
    p24 = blk.pad('U1101', 24)
    rf = [(cg.RF_X, 33.0), (cg.RF_X, cg.L1_Y - 0.425), (p24.x, round(p24.y + p24.length / 2 - 0.55, 4))]
    f = blk.fence(rf, pitch=1.2, offset=1.0)
    return {'crystal_guard': below + left, 'rf_fence': [len(f[0]), len(f[1])]}


# nets drawn completely by hand (cell_route / cell_geo): the router leaves them alone
ROUTER_EXCLUDE = []
ROUTER_PRIORITY = ['T_SDA_T1', 'EE_SCL_T1']
