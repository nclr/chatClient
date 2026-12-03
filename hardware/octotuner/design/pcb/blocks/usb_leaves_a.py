"""Leaf A: U302 in USB strip A (x 40-200, y 0-13) with its 40 parts, HUBA from the root port, the four
pairs USB_T1..T4 and PWR_EN_1..4 to the cell ports (part of blocks/usb_leaves.py; LOCAL = BOARD mm).

Placement (all derived from HUB_AT and the cell ports):
  * U302 at rotation 90: the downstream edge (pins 1-9) faces the cells (south), port 1 at its west end,
    so T1..T4 leave west to east in order (spec 03 6.1, ruling U5).  The hub sits east of the middle
    mounting hole (120, 4.5) (ruling B5), at x = 139.25 so that port 3 (pins 6/7) drops straight onto the
    T3 port (139.76 / 140.24, 13): T1 and T2 run west on two lanes, T4 east on one lane.
  * Phase 3d (rulings V1 / V2): no part lies within 3.0 mm of the board edge y = 0 (the hub's courtyard
    starts at y 3.36, so NOTHING sits north of the hub), and HUBA runs 1.0 mm or more from the edge of the
    L2 plane (lane y 1.72; the twist at y 1.97 with a 0.49 mm spread) with stitched L1 GND (vias at
    y 0.73, <= 3 mm pitch) between it and the edge.
  * At rotation 90 the upstream pins (30/31) and the crystal pins (32/33) face WEST, away from the root.
    HUBA therefore runs west along the board edge over the hub's north side, makes the one B3 twist west of
    the north lands (travelling west, its L4 pieces over an L3 GND island, a GND via 0.6-1.0 mm from each
    of its four vias, ruling V4), turns down west of the hub (S leg, x 132.5) and enters pins 31 / 30
    heading east.
  * West of the hub, below the HUBA entry: XO / XI straight west to the crystal Y302 (west of the S leg),
    the PLLFILT / RBIAS / VDDA33(36) parts in a row between hub and crystal.  The pocket inside the HUBA
    turn (north-west corner) holds C335 (pin 29, its rail pad 0.49 mm from the pin) and C334 (pin 23's
    capacitor; nothing can sit at the north pins any more), their rail via in the hub's corner and the
    SUSP_IND via (pin 28).
  * North pins: via rows at y 2.85 / 3.25 between the lands and the HUBA lane.  25 / 24 / 22 / 21 / 19 run
    as L4 trunks under the north lands to the strap row east of the column block (y 4.5); 20 (PRTPWR4) as
    an L4 trunk north of the via rows to the end of that row (R394 strap, R384 / C384 PWR_EN_4); 26 / 27
    (LEAFA_EN) on L4 along the board edge to the root port, with C321 dropped off at the end of the row.
    East pins 10-18 fan out to two columns of parts east of the hub; bead, bulk, LED and test pads further
    east.  An L3 island of the hub rail (+3V3_HUB1) lies under the whole group; the bead's +3V3 side drops
    to the board's L3 +3V3 plane at BEAD_VIA.
"""
import importlib.util
from pathlib import Path

from octopcb import floorplan, geom
from octopcb import twist as twmod


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f'{name}.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


g = _load('usb_leaves_geo')

HUB = 'U302'
HUB_AT = (139.25, 6.85)            # rot 90; pin 6/7 pair centre x = 140.0 = T3 port centre (phase 3d: +0.35 in y)
XTAL_AT = (129.7, 7.35)            # Y302 rot 0: XO pad 3 top-right, XI pad 1 bottom-left, channel at y 7.35

GND = 'GND'
V3 = '+3V3'
RAIL = '/USB/LeafA/+3V3_HUB1'
HUBA_P, HUBA_N = '/USB/HUBA_P', '/USB/HUBA_N'
LEAF_EN = '/USB/LEAFA_EN'
ROOT_P = (201.76, 11.0)            # root block PORTS (blocks/usb.py), heading north
ROOT_N = (202.24, 11.0)

# lanes (pair centre lines)
Y_T1, Y_T2 = 10.86, 12.56          # west lanes next to the hub (T1 upper, T2 lower; 0.94 mm apart, V8)
# the same west of the crystal group (past the hole at x 120); 0.9 mm apart (V8).  Phase 3d integration (V15):
# 0.6 mm further north (was 10.0 / 11.66), so that a >= 0.5 mm L1 GND channel opens between T2's lane and the
# PWR_EN_2 port via and cell 2's LDO ground island joins the strip pour
Y_T1W, Y_T2W = 9.4, 11.06
STEP_X1 = 127.0                    # T1 steps up here
STEP_X2 = 126.0                    # T2 steps up here (the two diagonals 0.91 mm apart)
Y_T4 = 11.3                        # east lane of T4
# HUBA (ruling V2: outer line >= 1.0 mm from the L2 plane edge at y 0.30 -> centre >= 1.68; in the twist the
# lines spread to +-0.49, centre >= 1.93)
Y_L = 1.72                         # lane along the north edge over the north lands
Y_TW = 1.97                        # twist centre line (west of the north lands)
SPREAD = 0.49                      # twist spread (octopcb.twist minimum: half pitch + 0.25)
X_STEP = 137.28                    # the lane steps from Y_L to Y_TW between X_STEP and X_STEP - 0.25 (0.5 mm from EN_VIA)
X_TW = 137.0                       # twist start (east end), travelling west
X_S = 132.5                        # HUBA S leg west of the hub
C_L = 0.25                         # 45 degree chamfer of the lane -> leg corner
C_E = 0.35                         # chamfer of the leg -> entry corner
Y_ENTRY = 6.1                      # centre of pins 30 / 31
Y_ENTRY_W = 5.86                   # the entry west of the escape zone (XO keeps 0.51 mm below; C335 0.22 mm above)
X_JOG = 135.75                     # the entry jogs up to Y_ENTRY ending here
Y_STITCH = 0.73                    # L1 GND strip stitching vias between HUBA and the edge (V2)
PARTS_ALL = ['U302', 'Y302', 'FB331', 'D331', 'C321', 'C330', 'C331', 'C332', 'C333', 'C334', 'C335', 'C336',
         'C337', 'C338', 'C339', 'C340', 'R331', 'R336', 'R337', 'R338', 'R339', 'R341', 'R342', 'R343',
         'R344', 'R345', 'C382', 'C383', 'C384', 'R381', 'R382', 'R383', 'R384', 'R391', 'R392', 'R393',
         'R394', 'TP381', 'TP384']
PARTS = PARTS_ALL
PORTS = [
    dict(name='HUBA_P', net=HUBA_P, x=ROOT_P[0], y=ROOT_P[1], layer='F.Cu', dir='S'),
    dict(name='HUBA_N', net=HUBA_N, x=ROOT_N[0], y=ROOT_N[1], layer='F.Cu', dir='S'),
    # LEAFA_EN arrives on L4 at the root block's LEAFA_EN port (it IS that point, heading east)
    dict(name='LEAFA_EN', net=LEAF_EN, x=200.0, y=12.0, layer='B.Cu', dir='E'),
    # bead input: power via (0.60 / 0.30) for the integrator's L3 +3V3 plane
    dict(name='LEAFA_3V3', net=V3, x=151.55, y=8.15, layer='In2.Cu', dir='-'),
]
ALLOW_UNCONNECTED = []
BEAD_VIA = (151.55, 8.15)          # +3V3 power via at the bead input FB331.1 (= port LEAFA_3V3)
VIA_LAND = 0.355                   # via centre beyond a land's end: 0.225 + 0.13 (ruling V3: >= 0.10 mm mask web)


def pin5_via(blk):
    """Pin 5 (VDDA33) sits between the necked T2 / T3 pairs: its via 0.13 mm beyond the land's outer end
    (ruling V3), joined by a 0.18 mm stub (ruling B1 bounds the waived copper per net)."""
    p5 = blk.pad(HUB, 5)
    return (p5.x, round(p5.y + p5.h / 2 + VIA_LAND, 4))


def anchor(blk, pad):
    """0.04 mm piece of track on a pad centre: the router then treats the pad as connected and adds no
    escape stub of its own (its _has_copper test looks at the pad centre only; the root block does the same)."""
    blk.track(pad.net, [(pad.x - 0.02 * abs(pad.ux), pad.y - 0.02 * abs(pad.uy)),
                        (pad.x + 0.02 * abs(pad.ux), pad.y + 0.02 * abs(pad.uy))], 0.20)


# ---------------------------------------------------------------------------- placement
# rotations of a 2-pad 0402 / 0603: 0 = pad 1 west, 180 = pad 1 east, 90 = pad 1 south, 270 = pad 1 north
EAST_C1, EAST_C2, EAST_C3, EAST_C4 = 144.0, 147.0, 150.2, 152.6    # columns of the east block (part centres)
Y0 = HUB_AT[1]                     # rows below are written relative to the hub centre height
# slow straps / pull-ups of the north pins: L4 trunks to a row of vertical 0402s east of the column block,
# net pad north towards its trunk end via (y END_Y), other pad south (GND via / pull-up rail)
STRAP_Y = 4.5
END_Y = 3.25
STRAP_X = {19: 155.0, 21: 156.2, 22: 157.4, 24: 158.6, 25: 159.8, 20: 161.0}
STRAP_REF = {19: 'R344', 21: 'R345', 22: 'R336', 24: 'R338', 25: 'R339', 20: 'R394'}
PLACE = {
    # west: crystal group (moves with the hub) and the PLLFILT / RBIAS / VDDA33(36) row (pad 1 up, GND pads on
    # a bus; stays at y 9.55, 0.52 mm from the T1 lane)
    'C340': (130.8, Y0 - 2.25, 90), 'C339': (128.6, 9.7, 0),
    'C336': (135.0, 9.55, 270), 'R331': (134.05, 9.55, 270), 'C338': (133.1, 9.55, 270),
    # pocket inside the HUBA turn: C335 (pin 29, rail pad east) and C334 (pin 23) above it
    'C335': (134.8, Y0 - 1.9, 180), 'C334': (134.8, Y0 - 3.0, 180),
    # east side, column 1 at the pins (pad 1 west): straps and decoupling straight out of pins 18 / 15 / 12 / 10
    'R383': (EAST_C1, Y0 - 2.0, 0), 'C333': (EAST_C1, Y0 - 0.5, 0), 'R391': (EAST_C1, Y0 + 1.0, 0),
    'C332': (EAST_C1, Y0 + 2.0, 0),
    'C331': (EAST_C1, Y0 + 3.1, 0),                   # pin 5 (between the pairs): via + L4 to here
    'R393': (EAST_C1, Y0 - 3.0, 0),                   # strap of PRTPWR3 right above the series R383
    # column 2: pins 17 / 16 / 14 / 13 through the gaps of column 1
    'R343': (EAST_C2, Y0 - 1.9, 180), 'R392': (EAST_C2, Y0 - 0.9, 0), 'C337': (EAST_C2, Y0 + 0.1, 0),
    'R342': (EAST_C2, Y0 + 1.1, 180),
    # column 3: series 100 k of PRTPWR2 / PRTPWR1 (L4 links from the straps); column 4: stagger capacitors
    'R382': (EAST_C3, Y0 - 0.9, 0), 'R381': (EAST_C3, Y0 + 1.1, 0),
    'C383': (EAST_C4, Y0 - 1.9, 0), 'C382': (EAST_C4, Y0 - 0.9, 0),
    # rail: bead (+3V3 west, via to the L3 plane; 0.15 mm east for the via's mask web, V3) and bulk
    'FB331': (152.75, 7.6, 0), 'C330': (155.3, 7.6, 0),
    # strap row (vertical, net pad north towards its trunk end via)
    'R344': (STRAP_X[19], STRAP_Y, 90), 'R345': (STRAP_X[21], STRAP_Y, 90), 'R336': (STRAP_X[22], STRAP_Y, 90),
    'R338': (STRAP_X[24], STRAP_Y, 270), 'R339': (STRAP_X[25], STRAP_Y, 270),
    # PRTPWR4: strap R394, series R384 and stagger capacitor C384 (PWR_EN_4) at the end of the row; C321 (LEAFA_EN)
    'R394': (STRAP_X[20], STRAP_Y, 270), 'R384': (162.2, STRAP_Y, 270), 'C384': (163.4, STRAP_Y, 90),
    'C321': (164.6, STRAP_Y, 270),
    # status LED (lit = configured, not suspended): rail -> D331 -> LED_K -> R341 -> SUSP_IND; R337 pull-up
    'R337': (147.0, 9.4, 0), 'R341': (149.0, 9.4, 180), 'D331': (151.5, 9.4, 0),
    'TP381': (158.0, 9.5, 0), 'TP384': (183.0, 10.0, 0),
}


XTAL_REF = (126.75, 7.35, 90)       # Y302 silk reference west of the crystal (clear of C340 / C339)
LED_REF = (151.5, 11.0, 0)           # D331 silk reference below the LED (clear of R381)
HUB_REF = (139.25, 11.95, 0)         # U302 silk reference below the hub, over the T2 / T3 necks (no land there)
TP_LABEL = {'TP381': 'EN1', 'TP384': 'EN4'}   # silk labels east of the pads (net PWR_EN_k)


def ref_at(blk, ref, x, y, rot=0):
    """Move the silkscreen reference of ``ref`` to local (x, y), local text angle ``rot``."""
    import pcbnew
    f = blk.board.fp(blk.ref(ref)).Reference()
    bx, by = blk.tf.pt(x, y)
    f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
    f.SetTextAngleDegrees(blk.tf.angle(rot) % 180)
    f.SetKeepUpright(True)


def tp_labels(blk, labels):
    for ref, txt in labels.items():
        p = blk.pad(ref, 1)
        blk.text(txt, p.x + 1.0, p.y, 'F.SilkS', size=1.0, justify='left')


def place(blk):
    blk.place(HUB, *HUB_AT, 90, ref_text='silk')
    blk.ep_vias(HUB)
    blk.place('Y302', *XTAL_AT, 0, ref_text='silk')
    ref_at(blk, 'Y302', *XTAL_REF)
    for ref, (x, y, r) in PLACE.items():
        mode = 'silk' if ref.startswith(('D', 'TP')) else 'fab'
        blk.place(ref, x, y, r, ref_text=mode if not ref.startswith('TP') else 'hide')
    ref_at(blk, 'D331', *LED_REF)
    ref_at(blk, HUB, *HUB_REF)
    tp_labels(blk, TP_LABEL)


# ---------------------------------------------------------------------------- downstream pairs
def _pair(blk, net_p, net_n, centre, p_side, neck=None):
    """Pair from a centre line.  neck = (y_end, y_full): 0.20 / 0.15 neck from the start down to y_end,
    one 45 degree widening to the 0.28 / 0.20 pair at y_full (vertical start only)."""
    if neck is None:
        lp, ln = g.lines(centre, p_side)
        return g.draw(blk, net_p, lp), g.draw(blk, net_n, ln)
    y_end, y_full = neck
    x0, y0 = centre[0]
    sgn_p = 1 if p_side == 'L' else -1                 # heading south: left = +x
    pp = [(x0 + sgn_p * g.NECK_HALF, y0), (x0 + sgn_p * g.NECK_HALF, y_end), (x0 + sgn_p * g.HALF, y_full)]
    pn = [(x0 - sgn_p * g.NECK_HALF, y0), (x0 - sgn_p * g.NECK_HALF, y_end), (x0 - sgn_p * g.HALF, y_full)]
    rest = [(x0, y_full)] + list(centre[1:])
    lp, ln = g.lines(rest, p_side)
    a = g.draw(blk, net_p, pp[:2], g.NECK_W) + g.draw(blk, net_p, pp[1:], g.NECK_W)
    b = g.draw(blk, net_n, pn[:2], g.NECK_W) + g.draw(blk, net_n, pn[1:], g.NECK_W)
    return a + g.draw(blk, net_p, lp), b + g.draw(blk, net_n, ln)


def draw_downstream(blk):
    pin = lambda n: blk.pad(HUB, n)
    ye = pin(1).y + pin(1).h / 2                       # land outer end (south)
    c = 0.6                                            # 45 degree chamfer of a lane corner
    rep = {}
    # T1: pins 1/2, 45 degrees south-west onto Y_T1, west, step up to Y_T1W west of the crystal group, drop at T1
    t1 = floorplan.cell_port(1, 'USB_N')['x'] + 0.24
    x1 = (pin(1).x + pin(2).x) / 2
    cl = [(x1, pin(1).y), (x1, ye), (x1 - (Y_T1 - ye), Y_T1), (STEP_X1, Y_T1),
          (STEP_X1 - (Y_T1 - Y_T1W), Y_T1W), (t1 + c, Y_T1W), (t1, Y_T1W + c), (t1, 13.0)]
    rep['T1'] = _pair(blk, 'USB_T1_P', 'USB_T1_N', cl, 'L')
    # T2: pins 3/4, necked past the pin-5 via, down to Y_T2, west, step, drop at T2
    t2 = floorplan.cell_port(2, 'USB_N')['x'] + 0.24
    x2 = (pin(3).x + pin(4).x) / 2
    cl = [(x2, pin(3).y), (x2, Y_T2 - c), (x2 - c, Y_T2), (STEP_X2, Y_T2), (STEP_X2 - (Y_T2 - Y_T2W), Y_T2W),
          (t2 + c, Y_T2W), (t2, Y_T2W + c), (t2, 13.0)]
    rep['T2'] = _pair(blk, 'USB_T2_P', 'USB_T2_N', cl, 'L', neck=(ye + 0.6, ye + 0.665))
    # T3: pins 6/7 straight down onto the port (necked past the pin-5 via)
    x3 = (pin(6).x + pin(7).x) / 2
    cl = [(x3, pin(6).y), (x3, 13.0)]
    rep['T3'] = _pair(blk, 'USB_T3_P', 'USB_T3_N', cl, 'L', neck=(ye + 0.6, ye + 0.665))
    # T4: pins 8/9, jog 0.36 east, down, east on Y_T4, drop at T4
    t4 = floorplan.cell_port(4, 'USB_N')['x'] + 0.24
    x4 = (pin(8).x + pin(9).x) / 2
    xj = x4 + 0.36
    cl = [(x4, pin(8).y), (x4, ye), (xj, ye + 0.36), (xj, Y_T4 - c), (xj + c, Y_T4), (t4 - c, Y_T4),
          (t4, Y_T4 + c), (t4, 13.0)]
    rep['T4'] = _pair(blk, 'USB_T4_P', 'USB_T4_N', cl, 'L')
    return {k: {'length_p': round(v[0], 4), 'length_n': round(v[1], 4), 'skew': round(abs(v[0] - v[1]), 4)}
            for k, v in rep.items()}


# ---------------------------------------------------------------------------- HUBA
def twist_diff(start, d, spread=0.55):
    """Length of line X minus line Y inside a twist of octopcb.twist.geometry WITHOUT compensation bumps
    (both measured up to the point where both lines are back at the pair pitch, sx)."""
    t = twmod.geometry(start, d, spread=spread, extra_x=0.0)
    along = lambda p: (p[0] - start[0]) * d[0] + (p[1] - start[1]) * d[1]
    sx = along(t['x_l1_out'][1])
    lx = g.plen(t['x_l1_in']) + g.plen(t['x_l4']) + g.plen(t['x_l1_out'][:2])
    ly = g.plen(t['y_l1_in']) + g.plen(t['y_l4']) + g.plen(t['y_l1_out'][:3]) + (sx - along(t['y_l1_out'][2]))
    return lx - ly


def twist_plain(start, d, spread):
    """(geometry of the bump-free twist, X minus Y inside it)."""
    diff = twist_diff(start, d, spread)
    return twmod.geometry(start, d, spread=spread, extra_x=-diff), diff


def twist_returns(blk, geo, gnd_vias, island_box, name):
    """Ruling V4 for a hand-placed twist: the GND vias (each 0.60 - 1.00 mm from a signal via, >= 4 on the
    island) and the L3 GND island (priority 12) under the twist.  Returns the distances (signal via ->
    nearest GND via) for the report."""
    for v in gnd_vias:
        blk.via(GND, v)
    blk.zone(GND, 'In2.Cu', geom.rect(*island_box), priority=12, name=name)
    out = []
    for v in geo['vias_x'] + geo['vias_y']:
        out.append(round(min(geom.dist(v, q) for q in gnd_vias), 3))
    return out


def draw_huba(blk):
    """Root port (heading north, P west = left) -> notch -> west along the edge lane over the north lands ->
    step out to y 1.97 -> the one B3 twist travelling west (P ends on the right = north) -> south on the S
    leg -> east into pins 31 (P, south) / 30 (N, north).  Every twist via is within 6 mm of U302.30/31."""
    p31 = blk.pad(HUB, 31)
    c = 0.6
    xc = (ROOT_P[0] + ROOT_N[0]) / 2
    d = (-1.0, 0.0)                                      # travel in the twist: west (left = south)
    start = (X_TW, Y_TW)
    geo, diff = twist_plain(start, d, SPREAD)            # X (= P) minus Y inside a bump-free twist
    xe = geo['end'][0]
    # part 1: root port -> twist start, P on the LEFT (west in the notch, south on the lane)
    a = [(xc, ROOT_P[1]), (xc, Y_L + c), (xc - c, Y_L), (X_STEP, Y_L), (X_STEP - (Y_TW - Y_L), Y_TW), start]
    a_p, a_n = g.lines(a, 'L')
    # part 2: twist end -> pins, P on the RIGHT
    b = [(xe, Y_TW), (X_S + C_L, Y_TW), (X_S, Y_TW + C_L), (X_S, Y_ENTRY_W - C_E), (X_S + C_E, Y_ENTRY_W),
         (X_JOG - (Y_ENTRY - Y_ENTRY_W), Y_ENTRY_W), (X_JOG, Y_ENTRY), (p31.x, Y_ENTRY)]
    b_p, b_n = g.lines(b, 'R')
    # compensation: rest P - rest N must equal -diff so that the twist needs no bump
    rest = (g.plen(a_p) + g.plen(b_p)) - (g.plen(a_n) + g.plen(b_n))
    need = rest + diff                                   # N must grow by this much
    if need > 0.01:                                      # bumps on N in the notch (heading north, N east)
        a_n = g.insert_bumps(a_n, 0, need, -1, at=0.35)
    elif need < -0.01:
        a_p = g.insert_bumps(a_p, 0, -need, +1, at=0.35)
    lp = g.draw(blk, HUBA_P, a_p) + g.draw(blk, HUBA_P, b_p)
    ln = g.draw(blk, HUBA_N, a_n) + g.draw(blk, HUBA_N, b_n)
    end, rep = blk.twist(HUBA_P, HUBA_N, start, d, p_left=True, spread=SPREAD, extra_p=lp - ln, island=False,
                         gnd_vias=False)
    if abs(end[0] - xe) > 1e-6:
        raise ValueError(f'HUBA twist ends at {end}, expected x {xe}: compensation did not cancel')
    # ruling V4: a GND via 0.6-1.0 mm from each twist via (X's first via south of it, both Y vias and X's
    # second via north of them in the stitching row), five on the L3 GND island under the twist
    x1, x2 = geo['vias_x']
    y1, y2 = geo['vias_y']
    gv = [(x1[0], round(x1[1] + 0.84, 3)), (round((y1[0] + y2[0]) / 2, 3), Y_STITCH), (round(x2[0] - 0.1, 3), Y_STITCH),
          (round((y2[0] + x2[0]) / 2 - 0.1, 3), Y_STITCH), (134.5, 2.95)]
    box = (round(xe - 0.3, 3), 0.1, round(X_TW + 0.3, 3), round(Y_TW + SPREAD + 1.0, 3))
    dists = twist_returns(blk, geo, gv, box, 'usb_leaves:L3 GND under twist HUBA')
    # L1 GND strip between the lane and the edge: stitching vias at <= 3 mm pitch (ruling V2)
    xs = [round(X_TW + 1.9 + 3.0 * k, 3) for k in range(30) if X_TW + 1.9 + 3.0 * k <= 200.95] + [200.9]
    for x in xs:
        blk.via(GND, x, Y_STITCH)
    tot_p, tot_n = lp + rep['len_p'], ln + rep['len_n']
    return {'length_p': round(tot_p, 4), 'length_n': round(tot_n, 4), 'skew': round(abs(tot_p - tot_n), 4),
            'twist': rep, 'diff_in_twist': round(diff, 4), 'bumps_needed': round(need, 4),
            'twist_gnd_via_dist': dists, 'stitch_vias': len(xs) + 3, 'stitch_x': [gv[2][0], gv[3][0], gv[1][0]] + xs}


# ---------------------------------------------------------------------------- crystal and analog pins
def draw_analog(blk):
    """XO / XI straight west to the crystal (XI through the channel between the crystal's pad rows into
    pad 1), PLLFILT / RBIAS / VDDA33(36) west and down into their row; GND pads on a bus with two vias."""
    pin = lambda n: blk.pad(HUB, n)
    y3, y1, y2, y4 = (blk.pad('Y302', n) for n in (3, 1, 2, 4))
    xo, xi = '/USB/LeafA/X1_OUT', '/USB/LeafA/X1_IN'
    blk.track(xo, [pin(32).xy, (y3.x + 0.2, pin(32).y)], 0.20)
    c340 = blk.pad('C340', 1)
    blk.track(xo, [c340.xy, (c340.x, y3.y)], 0.20)
    xk = y1.x + 0.4                                     # XI turns down into pad 1 here
    blk.track(xi, [pin(33).xy, (xk + 0.3, pin(33).y), (xk, pin(33).y + 0.3), (xk, y1.y)], 0.15)
    c339 = blk.pad('C339', 1)
    blk.track(xi, [c339.xy, (c339.x, y1.y)], 0.20)
    for n, ref, w in ((34, 'C338', 0.20), (35, 'R331', 0.15), (36, 'C336', 0.20)):
        p, q = pin(n), blk.pad(ref, 1)
        if q.y - p.y >= 0.3:
            pts = [p.xy, (q.x + 0.3, p.y), (q.x, p.y + 0.3), q.xy]
        else:                                           # the pin's line runs straight into the pad
            pts = [p.xy, (q.x, p.y)]
        if n == 36:
            blk.neck(p.net, pts)
        else:
            blk.track(p.net, pts, w)
    # GND: bus under the row, vias at both ends; crystal GND pads and load capacitors to their own vias
    g2 = [blk.pad(r, 2) for r in ('C338', 'R331', 'C336')]
    yb = g2[0].y
    blk.track(GND, [(g2[0].x - 0.75, yb), (g2[-1].x + 0.75, yb)], 0.30)
    blk.via(GND, g2[0].x - 0.75, yb)
    blk.via(GND, g2[-1].x + 0.75, yb)
    c40, c39 = blk.pad('C340', 2), blk.pad('C339', 2)
    for pad, v in ((y2, (y2.x + 0.2, y2.y + 1.05)), (y4, (y4.x - 1.1, y4.y)),     # Y302.4: 0.175 mm web (V3)
                   (c40, (c40.x, c40.y - 0.68)), (c39, (c39.x + 0.75, c39.y))):
        blk.track(GND, [pad.xy, v], 0.30)
        blk.via(GND, v)
    return {}


# ---------------------------------------------------------------------------- pocket (north-west corner)
EN_VIA = (137.75, Y0 - 4.02)       # LEAFA_EN via above pin 26 (via row A)
SUSP_VIA = (136.7, Y0 - 2.9)       # SUSP_IND via in the hub's north-west corner (pin 28 straight up)
RAIL_VIA = (135.90, Y0 - 2.55)     # rail via of C334 / C335 (L4 backbone, L3 rail island)
POCKET_GND = (133.6, Y0 - 2.45)    # GND via of C334 / C335


def draw_pocket(blk):
    """Pin 29 (VDDA33) west into C335's rail pad (0.49 mm away); C334 above it; both rail pads to the rail
    via in the hub's corner, both GND pads to one GND via west of them.  Pin 28 (SUSP_IND) up to its via in
    the corner.  Pins 26 / 27 (RESET_N, VBUS_DET = LEAFA_EN) bridged inside their lands and up to the
    LEAFA_EN via (via row B)."""
    pin = lambda n: blk.pad(HUB, n)
    p29, p28, p27, p26 = pin(29), pin(28), pin(27), pin(26)
    xe = p29.x - p29.w / 2
    c = blk.pad('C335', 1)
    blk.neck(RAIL, [(xe + 0.01, p29.y), (c.x + 0.25, c.y + 0.1)])   # shortest neck 0.2 mm from HUBA_N (B1 budget)
    anchor(blk, p29)
    for ref, dy in (('C335', -0.15), ('C334', 0.0)):   # C335's track leaves from the pad's north half (B1)
        q = blk.pad(ref, 1)
        blk.track(RAIL, [(q.x, q.y + dy), RAIL_VIA], 0.30)
        blk.track(GND, [blk.pad(ref, 2).xy, POCKET_GND], 0.25)
    blk.via(RAIL, RAIL_VIA)
    blk.via(GND, POCKET_GND)
    blk.track(p28.net, [p28.xy, SUSP_VIA], 0.15)
    blk.via(p28.net, SUSP_VIA)
    yb = p26.y - p26.h / 2 + 0.15                        # bridge 26 -> 27 inside the lands
    blk.track(LEAF_EN, [p27.xy, (p27.x, yb), (p26.x, yb)], 0.20)
    blk.track(LEAF_EN, [p26.xy, EN_VIA], 0.20)
    blk.via(LEAF_EN, EN_VIA)
    return {'leafa_en_via': list(EN_VIA), 'susp_via': list(SUSP_VIA), 'rail_via': list(RAIL_VIA)}


# ---------------------------------------------------------------------------- north pins
# via rows between the north lands and the HUBA lane: row A 0.505 mm from the lane, row B 0.13 mm from the lands
# (V3); 0.465 mm apart so that pin 23's rail via (Power, 0.20 mm) keeps 0.23 mm from its neighbours
ROW_A, ROW_B = Y0 - 4.02, Y0 - 3.555
NORTH_ROW = {25: ROW_B, 24: ROW_A, 23: ROW_B, 22: ROW_A, 21: ROW_B, 20: ROW_A, 19: ROW_B}
TRUNK = {19: 3.70, 21: 3.97, 22: 4.24, 24: 4.51, 25: 4.78}   # L4 heights south of the via rows (under the lands)
TRUNK_20 = 2.30                                      # PRTPWR4 on L4 north of the via rows (under the lane)
Y_EN_L4 = 1.25                                       # LEAFA_EN on L4 between the stitching vias and the trunks
GND_STITCH = [(146.0, 2.95), (149.6, 2.95), (152.5, 2.95)]   # L1 pour north of the columns to L2


def north_vias(blk):
    """Pins 25 .. 19 up to their vias (rows A / B, staggered: 0.64 mm between neighbours); pin 23 (VDD33)
    into the L3 rail island.  Returns {pin: via}."""
    pin = lambda n: blk.pad(HUB, n)
    out = {}
    for n, y in NORTH_ROW.items():
        p = pin(n)
        v = (p.x, y)
        if n == 23:
            blk.neck(RAIL, [p.xy, v])
        else:
            blk.track(p.net, [p.xy, v], 0.12)        # 0.215 mm from pin 23's via
        blk.via(p.net, v)
        out[n] = v
    return out


def trunk(v, h, xs, end_y):
    """L4 trunk from via v down (or up) to height h, along it to the strap at x xs, 45 degrees to (xs, end_y)."""
    k = abs(end_y - h)
    s = 0.2 if h > v[1] else -0.2
    return [v, (v[0], h - s), (v[0] + 0.2, h), (xs - k, h), (xs, end_y)]


def draw_north(blk, stitch=True):
    """The five slow north lines as L4 trunks (0.12 / 0.15 mm) under the north lands to the strap row (the
    westmost via has the deepest trunk and the shallowest trunk ends first, so no trunk crosses another);
    PRTPWR4 north of the via rows to the end of the row.  The strap row's other pads: GND straps to their own
    GND vias, the three pull-ups joined to a rail via in the L3 rail island."""
    pin = lambda n: blk.pad(HUB, n)
    vias = north_vias(blk)
    out = {}
    for n in (19, 21, 22, 24, 25, 20):
        p, xs = pin(n), STRAP_X[n]
        pts = trunk(vias[n], TRUNK_20 if n == 20 else TRUNK[n], xs, END_Y)
        blk.track(p.net, pts, 0.12, layer='B.Cu')
        blk.via(p.net, xs, END_Y)
        sq = [pd for pd in blk.pads(STRAP_REF[n]) if pd.net == p.net][0]
        blk.track(p.net, [(xs, END_Y), sq.xy], 0.20)
        out[str(n)] = round(g.plen(pts), 3)
    for v in (GND_STITCH if stitch else []):
        blk.via(GND, v)
    # other pads of the row (south): GND straps -> own GND via; pull-ups -> joined -> rail via
    ups = []
    for n in (19, 21, 22, 24, 25, 20):
        o = [pd for pd in blk.pads(STRAP_REF[n]) if pd.net != pin(n).net][0]
        if o.net == blk.net(GND):
            v = (o.x, STRAP_Y + 1.25)
            blk.track(GND, [o.xy, v], 0.30)
            blk.via(GND, v)
        else:
            ups.append(o)
    blk.track(RAIL, [ups[0].xy, ups[-1].xy], 0.30)
    vr = (ups[1].x, STRAP_Y + 1.25)
    blk.track(RAIL, [ups[1].xy, vr], 0.30)
    blk.via(RAIL, vr)
    # PRTPWR4: R394.1 -> R384.1; R384.2 -> C384.1 (PWR_EN_4); C384.2 -> GND via north
    a1, b1 = blk.pad('R394', 1), blk.pad('R384', 1)
    blk.track(a1.net, [a1.xy, b1.xy], 0.20)
    b2, c1, c2 = blk.pad('R384', 2), blk.pad('C384', 1), blk.pad('C384', 2)
    blk.track(b2.net, [b2.xy, c1.xy], 0.20)
    blk.track(GND, [c2.xy, (c2.x, END_Y)], 0.30)
    blk.via(GND, c2.x, END_Y)
    return out


def draw_leaf_en(blk):
    """LEAFA_EN from its via above pin 26 on L4 north to y 1.25 (under the HUBA lane, two planes between),
    east along the board edge and down to the root block's LEAFA_EN port (200, 12), which it meets heading
    east; a branch at the end of the strap row drops to C321 (RESET_N / VBUS_DET filter)."""
    port = (200.0, 12.0)
    v = EN_VIA
    y = Y_EN_L4
    xd = 198.9
    pts = [v, (v[0], y + 0.3), (v[0] + 0.3, y), (xd - 0.5, y), (xd, y + 0.5), (xd, port[1] - 0.5),
           (xd + 0.5, port[1]), port]
    blk.track(LEAF_EN, pts, 0.20, layer='B.Cu')
    q1, q2 = blk.pad('C321', 1), blk.pad('C321', 2)
    vc = (q1.x, END_Y)
    blk.track(LEAF_EN, [(q1.x, y), vc], 0.20, layer='B.Cu')
    blk.via(LEAF_EN, vc)
    blk.track(LEAF_EN, [vc, q1.xy], 0.20)
    vg = (q2.x, STRAP_Y + 1.25)
    blk.track(GND, [q2.xy, vg], 0.30)
    blk.via(GND, vg)
    return round(g.plen(pts), 3)


def draw_rail(blk, pin10=True, island=None):
    """+3V3_HUB1 backbone on L4 (the rail pins sit between pairs, under the HUBA entry or behind the lanes
    of their neighbours, so most are reached through a via at the pin's capacitor):
      west: the pocket's rail via (C334 / C335, pin 29) -> down the west side -> pin 36's via -> pin 5's via;
      pin 5's via -> C331 (draw_east) <- C332 (pin 10) via;
      C333 (pin 15) via -> east under the columns -> the bead FB331 (main rail; the router joins the rest)."""
    out = []
    p36 = blk.pad(HUB, 36)
    vb = (round(p36.x - p36.w / 2 - 0.37, 3), p36.y)     # on pin 36's line, 0.145 mm from its land (V3)
    v5 = pin5_via(blk)
    blk.via(RAIL, vb)
    va = RAIL_VIA
    k = va[0] - vb[0]
    pts = [va, (va[0], vb[1] - k), vb]
    blk.track(RAIL, pts, 0.30, layer='B.Cu')
    ym = v5[1] - 0.3
    pts2 = [vb, (vb[0] + (ym - vb[1]), ym), (v5[0] - 0.3, ym), v5]
    blk.track(RAIL, pts2, 0.30, layer='B.Cu')
    out += [g.plen(pts), g.plen(pts2)]
    xe = blk.pad(HUB, 10).x + blk.pad(HUB, 10).w / 2 + VIA_LAND
    p10, p15 = blk.pad(HUB, 10), blk.pad(HUB, 15)
    q31 = blk.pad('C331', 1)
    v31 = (q31.x - 0.75, q31.y)
    vc = (xe, p10.y)
    blk.via(RAIL, vc)
    pts3 = [vc, (vc[0], v31[1] - 0.5), v31] if pin10 else []
    if pin10:
        blk.track(RAIL, pts3, 0.30, layer='B.Cu')
    vd = (xe, p15.y)
    blk.via(RAIL, vd)
    fb = blk.pad('FB331', 2)
    ve = (fb.x + 0.5, fb.y - 1.0)
    blk.via(RAIL, ve)
    yr = vd[1] + 0.9                                    # under the columns, clear of the PRTPWR links and C333's GND via
    pts4 = [vd, (vd[0] + 0.9, yr), (ve[0] - (yr - ve[1]), yr), ve]
    blk.track(RAIL, pts4, 0.30, layer='B.Cu')
    blk.track(RAIL, [ve, (fb.x + 0.5, fb.y - 0.5), (fb.x, fb.y)], 0.30)
    # C333's GND pad is boxed in by the lanes of pins 16 / 14: its own via between them
    q = blk.pad('C333', 2)
    vg = (q.x + q.w / 2 + 0.5, q.y + 0.1)
    blk.via(GND, vg)
    blk.track(GND, [q.xy, (vg[0] - 0.1, q.y), vg], 0.25)
    out += [g.plen(pts3) if pts3 else 0.0, g.plen(pts4)]
    # L3 island of the hub rail under the hub group (every rail via of the group lands in it), >= 0.5 mm from
    # the twist's GND island; the bead's +3V3 input via lies east of it, in the integrator's +3V3 plane
    blk.zone(RAIL, 'In2.Cu', island or RAIL_ISLAND, priority=12, name=f'usb_leaves:L3 rail island {blk.net(RAIL)}')
    fb1 = blk.pad('FB331', 1)
    vp = bead_via(blk)
    blk.track(V3, [fb1.xy, (vp[0], fb1.y), vp] if abs(fb1.y - vp[1]) > 1e-6 else [fb1.xy, vp], 0.30)
    blk.via(V3, vp, power=True)
    return round(sum(out), 3)


# twist GND island: x 133.24-137.3, y <= 3.46; the rail island keeps 0.5 mm from it (x >= 137.8 north of y 3.96)
RAIL_ISLAND = [(137.8, 1.0), (158.0, 1.0), (158.0, 6.3), (150.8, 6.3), (150.8, 10.75), (135.4, 10.75),
               (135.4, 3.96), (137.8, 3.96)]


def bead_via(blk):
    """+3V3 via of the bead input (the block's +3V3 port: the integrator's L3 plane reaches it)."""
    return BEAD_VIA


def draw_susp(blk):
    """SUSP_IND (pin 28, via in the hub's corner) on L4 west over the pocket, down the west side (west of the
    rail backbone), east under the downstream fan, up beside R337 / R341 at the LED (slow strap / LED line)."""
    net = '/USB/LeafA/SUSP_IND'
    v0 = SUSP_VIA
    r1, r2 = blk.pad('R337', 2), blk.pad('R341', 2)
    xm = round((r1.x + r2.x) / 2, 3)
    v1 = (xm, r1.y + 0.65)                         # 0.64 mm from T4's lane
    yt, xd, yl = 3.75, 133.1, 10.95
    pts = [v0, (v0[0] - (v0[1] - yt), yt), (xd + 0.25, yt), (xd, yt + 0.25), (xd, yl - 0.25), (xd + 0.25, yl),
           (xm - (yl - v1[1]), yl), v1]
    blk.track(net, pts, 0.15, layer='B.Cu')
    blk.via(net, v1)
    blk.track(net, [r1.xy, r2.xy], 0.20)
    blk.track(net, [v1, (xm, r1.y)], 0.20)
    return round(g.plen(pts), 3)


# ---------------------------------------------------------------------------- east pins -> columns 1 / 2
def draw_east(blk, pin5=True):
    """Pins 18 / 15 / 12 / 10 straight into column 1; pins 17 / 16 / 14 / 13 through the gaps of column 1
    (small 45 degree jogs) into column 2; pin 11 (TEST) inwards to the exposed pad; pin 5 (VDDA33, boxed in
    between the T2 and T3 pairs) to a via, L4 to C331."""
    pin = lambda n: blk.pad(HUB, n)
    xe = pin(10).x + pin(10).w / 2                      # land outer end (east)
    for n, ref in ((18, 'R393'), (15, 'C333'), (12, 'R391'), (10, 'C332')):
        p, q = pin(n), blk.pad(ref, 1)
        if p.net == blk.net(RAIL):
            blk.neck(RAIL, [p.xy, (xe + 0.3, p.y)])
            blk.track(RAIL, [(xe + 0.3, p.y), (q.x, p.y)], 0.30)
        else:
            blk.track(p.net, [p.xy, (q.x, p.y)], 0.20)
    lanes = {17: (0.05, 'R343', 2), 16: (-0.1, 'R392', 1), 14: (0.1, 'C337', 1), 13: (-0.05, 'R342', 2)}
    for n, (dy, ref, pn) in lanes.items():
        p, q = pin(n), blk.pad(ref, pn)
        yl = p.y + dy
        d = yl - p.y
        x0 = xe + 0.15
        x1 = EAST_C1 + 0.76 + 0.25                       # beyond column 1's east pads
        dq = q.y - yl
        pts = [p.xy, (x0, p.y), (x0 + abs(d), yl), (x1, yl), (x1 + abs(dq), q.y), q.xy]
        blk.track(p.net, pts, 0.15)
    p11 = pin(11)
    blk.track(GND, [p11.xy, (p11.x - 0.9, p11.y)], 0.20)
    # PRTPWR strap (column 1 / 2, at the pin) -> series 100 k (column 3): a via on the pin track, L4, a via at R38x.1
    a, b = blk.pad('R393', 1), blk.pad('R383', 1)
    blk.track(a.net, [a.xy, b.xy], 0.20)
    # PWR_EN_3: R383.2 up-east and along y Y0 - 2.55 (south of R393's GND pad, north of column 2) to C383
    if pin5:
        r2, c1 = blk.pad('R383', 2), blk.pad('C383', 1)
        ye = Y0 - 2.55
        blk.track(r2.net, [r2.xy, (r2.x + (r2.y - ye), ye), (c1.x - (c1.y - ye), ye), c1.xy], 0.20)
    for n, strap, ser, vx in ((12, 'R391', 'R381', xe + 0.4), (16, 'R392', 'R382', None)):
        p, a, b = pin(n), blk.pad(strap, 1), blk.pad(ser, 1)
        va = (vx, p.y) if vx is not None else (a.x - 0.77, a.y)
        vb = (b.x - b.w / 2 - 0.4, b.y)
        blk.via(p.net, va)
        blk.via(p.net, vb)
        blk.track(p.net, [vb, b.xy], 0.20)
        dy = vb[1] - va[1]
        blk.track(p.net, [va, (vb[0] - abs(dy), va[1]), vb] if abs(dy) > 1e-6 else [va, vb], 0.20, layer='B.Cu')
    # pin 5 -> via between the necked T2 / T3 pairs (0.13 mm beyond the land, V3) -> L4 -> C331
    p5 = pin(5)
    v5 = pin5_via(blk)
    blk.via(RAIL, v5)
    anchor(blk, p5)
    ye5 = p5.y + p5.h / 2
    blk.neck(RAIL, [(p5.x, ye5 - 0.01), (p5.x, v5[1] - 0.195)])  # ends 0.03 mm inside the via's copper (B1)
    if not pin5:
        return {}
    q = blk.pad('C331', 1)
    v31 = (q.x - 0.75, q.y)
    blk.via(RAIL, v31)
    blk.track(RAIL, [v31, q.xy], 0.30)
    blk.track(RAIL, [v5, (v5[0] + 0.4, v31[1]), v31], 0.30, layer='B.Cu')
    return {}


# ---------------------------------------------------------------------------- PWR_EN runs
Y_EN = {1: 11.4, 2: 11.85, 3: 12.6}      # L4 heights of the PWR_EN_1..3 runs under the strip
# up-vias: on the cell ports (phase 3d integration, V15; were 12.6 / 12.77 / 12.6 just north of them), so that
# the L1 ground between the lane above and the via is >= 0.5 mm wide and the cell LDO's GND island opens
Y_ENV = {1: 13.0, 2: 13.0, 3: 13.0}
START = {1: (153.6, 9.6), 2: (154.3, 9.6), 3: (155.0, 9.6)}   # start vias (router joins the east block)
Y_EN4 = 8.0                              # PWR_EN_4's L1 run east to TP384 (phase 3d integration, V15)


def draw_pwr_en(blk):
    """PWR_EN_1 / _2 west on L4 under the T1 / T2 lanes (and past the hole), PWR_EN_3 on L4 under the T4 lane;
    each comes up through a via on its cell port (phase 3d: was just north of it).  PWR_EN_4 leaves
    C384 (end of the strap row) on L1 east to TP384, then a via, 2 mm of L4 and a via on the port (phase 3d).
    Rows: the run that turns west lowest starts furthest east, so the L4 runs never cross."""
    out = {}
    for k in (1, 2, 3):
        port = floorplan.cell_port(k, 'PWR_EN')
        net = port['net']
        sv = START[k]
        y = Y_EN[k]
        v = (port['x'], Y_ENV[k])
        if k == 1:                       # PWR_EN_2: the router joins the lane's start on L4 (no via)
            blk.via(net, sv)
        if k == 3:                       # PWR_EN_3 starts 3.1 mm further north, beside C383 (via there)
            s3 = (sv[0] - 0.2, sv[1] - 3.1)
            blk.via(net, s3)
            pts = [s3, (s3[0], sv[1] - 0.2), sv, (sv[0], y - 0.4), (sv[0] - 0.4, y), (v[0] + (v[1] - y), y), v]
        else:
            pts = [sv, (sv[0], y - 0.4), (sv[0] - 0.4, y), (v[0] + (v[1] - y), y), v]
        blk.track(net, pts, 0.20, layer='B.Cu')
        blk.via(net, v)
        if abs(v[1] - port['y']) > 1e-6:
            blk.track(net, [v, (port['x'], port['y'])], 0.20)
        out[net] = round(g.plen(pts) + (port['y'] - v[1]), 3)
    port = floorplan.cell_port(4, 'PWR_EN')
    net, tp, c1 = port['net'], blk.pad('TP384', 1), blk.pad('C384', 1)
    y6 = 6.0
    # phase 3d integration (V15): east at Y_EN4 and 45 degrees down into TP384 (was east at TP384's y 10.0), then
    # through a via 1.0 mm south of the pad and 2 mm of L4 to a via on the port (was L1 from TP384 to the port), so
    # that no PWR_EN_4 copper divides the L1 ground north of the port: cell 4's LDO island joins the strip pour on
    # both sides of the cell's PWR_EN line, as in cells 1-3
    vd = (port['x'], round(tp.y + 1.0, 3))
    pts = [c1.xy, (c1.x, y6), (c1.x + (Y_EN4 - y6), Y_EN4), (tp.x - (tp.y - Y_EN4), Y_EN4), tp.xy, vd]
    blk.track(net, pts, 0.20)
    blk.via(net, vd)
    blk.track(net, [vd, (port['x'], port['y'])], 0.20, layer='B.Cu')
    blk.via(net, (port['x'], port['y']))
    out[net] = round(g.plen(pts) + (port['y'] - vd[1]), 3)
    return out


HAND_NETS = ['/USB/LeafA/X1_OUT', '/USB/LeafA/X1_IN', '/USB/LeafA/PLLFILT', '/USB/LeafA/RBIAS', LEAF_EN,
             '/USB/LeafA/SUSP_IND', '/USB/LeafA/OCS_N1', '/USB/LeafA/OCS_N2', '/USB/LeafA/OCS_N3', '/USB/LeafA/OCS_N4',
             '/USB/LeafA/NON_REM1', '/USB/LeafA/CFG_SEL0', '/USB/LeafA/CFG_SEL1', '/USB/LeafA/CRFILT',
             '/USB/LeafA/PRTPWR1', '/USB/LeafA/PRTPWR2', '/USB/LeafA/PRTPWR3', '/USB/LeafA/PRTPWR4', 'PWR_EN_4']


def route(blk):
    r = blk.router(region=geom.rect(127.0, 2.65, 167.5, 10.6), layers=('F.Cu', 'B.Cu'), passes=2)
    return r.route(exclude=HAND_NETS, priority=[RAIL])


def build(blk, route=True):
    place(blk)
    rep = {'downstream': draw_downstream(blk)}
    rep['huba'] = draw_huba(blk)
    rep['analog'] = draw_analog(blk)
    rep['pocket'] = draw_pocket(blk)
    rep['north'] = draw_north(blk)
    rep['east'] = draw_east(blk)
    rep['pwr_en'] = draw_pwr_en(blk)
    rep['susp_ind'] = draw_susp(blk)
    rep['rail'] = draw_rail(blk)
    rep['leaf_en'] = draw_leaf_en(blk)
    if route:
        rep['router'] = globals()['route'](blk)
    return rep
