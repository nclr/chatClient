"""Leaf A: U302 in USB strip A (x 40-200, y 0-13) with its 40 parts, HUBA from the root port, the four
pairs USB_T1..T4 and PWR_EN_1..4 to the cell ports (part of blocks/usb_leaves.py; LOCAL = BOARD mm).

Placement (all derived from HUB_AT and the cell ports):
  * U302 at rotation 90: the downstream edge (pins 1-9) faces the cells (south), port 1 at its west end,
    so T1..T4 leave west to east in order (spec 03 6.1, ruling U5).  The hub sits east of the middle
    mounting hole (120, 4.5) (ruling B5), at x = 139.25 so that port 3 (pins 6/7) drops straight onto the
    T3 port (139.76 / 140.24, 13): T1 and T2 run west on two lanes, T4 east on one lane.
  * At rotation 90 the upstream pins (30/31) and the crystal pins (32/33) face WEST, away from the root.
    HUBA therefore runs west along the board edge over the hub's north side, turns down west of it
    (S leg) and enters pins 31/30 heading east.  The one B3 twist sits on the edge lane just east of the
    hub (every via within 10 mm of U302.30/31).
  * West of the hub, below the HUBA entry: XO / XI straight west to the crystal Y302 (west of the S leg),
    the PLLFILT / RBIAS / VDDA33(36) parts in a row between hub and crystal.  The pocket inside the HUBA
    turn (north-west corner) holds C335 (pin 29), the SUSP_IND via (pin 28) and C321 (pins 26/27).
  * North pins 19-25 escape through two staggered via rows under the HUBA lane to L4; east pins 10-18
    fan out to a column of parts east of the hub; the remaining parts (straps, PWR_EN network, bead,
    bulk, LED, test pads) sit east of the hub.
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
HUB_AT = (139.25, 6.5)             # rot 90; pin 6/7 pair centre x = 140.0 = T3 port centre
XTAL_AT = (129.7, 7.0)             # Y302 rot 0: XO pad 3 top-right, XI pad 1 bottom-left, channel at y 7.0

GND = 'GND'
V3 = '+3V3'
RAIL = '/USB/LeafA/+3V3_HUB1'
HUBA_P, HUBA_N = '/USB/HUBA_P', '/USB/HUBA_N'
LEAF_EN = '/USB/LEAFA_EN'
ROOT_P = (201.76, 11.0)            # root block PORTS (blocks/usb.py), heading north
ROOT_N = (202.24, 11.0)

# lanes (pair centre lines)
Y_T1, Y_T2 = 11.2, 12.56           # west lanes next to the hub (T1 upper, T2 lower)
Y_T1W, Y_T2W = 10.0, 11.36         # the same west of the crystal group (past the hole at x 120)
STEP_X1 = 127.0                    # T1 steps up here (T2 0.6 mm further west)
Y_T4 = 11.3                        # east lane of T4
Y_L = 1.0                          # HUBA lane along the north edge
Y_TW = 1.25                        # HUBA lane at the twist (via edge clearance)
X_TW = 137.3                       # twist start (east end), travelling west, over the north-west pocket
X_S = 132.5                        # HUBA S leg west of the hub
Y_ENTRY = 5.75                     # centre of pins 30 / 31
Y_ENTRY_W = 5.45                   # the entry west of the escape zone (XO keeps 0.5 mm below)

PARTS_ALL = ['U302', 'Y302', 'FB331', 'D331', 'C321', 'C330', 'C331', 'C332', 'C333', 'C334', 'C335', 'C336',
         'C337', 'C338', 'C339', 'C340', 'R331', 'R336', 'R337', 'R338', 'R339', 'R341', 'R342', 'R343',
         'R344', 'R345', 'C382', 'C383', 'C384', 'R381', 'R382', 'R383', 'R384', 'R391', 'R392', 'R393',
         'R394', 'TP381', 'TP384']
PARTS = PARTS_ALL
PORTS = [
    dict(name='HUBA_P', net=HUBA_P, x=ROOT_P[0], y=ROOT_P[1], layer='F.Cu', dir='S'),
    dict(name='HUBA_N', net=HUBA_N, x=ROOT_N[0], y=ROOT_N[1], layer='F.Cu', dir='S'),
]
ALLOW_UNCONNECTED = []


def pin5_via(blk):
    """Pin 5 (VDDA33) sits between the necked T2 / T3 pairs: its via touches the land's outer end (0.02 mm
    overlap), so no track at all lies beside the pairs (ruling B1 bounds the waived copper per net)."""
    p5 = blk.pad(HUB, 5)
    return (p5.x, round(p5.y + p5.h / 2 + 0.225 - 0.02, 4))


def anchor(blk, pad):
    """0.04 mm piece of track on a pad centre: the router then treats the pad as connected and adds no
    escape stub of its own (its _has_copper test looks at the pad centre only; the root block does the same)."""
    blk.track(pad.net, [(pad.x - 0.02 * abs(pad.ux), pad.y - 0.02 * abs(pad.uy)),
                        (pad.x + 0.02 * abs(pad.ux), pad.y + 0.02 * abs(pad.uy))], 0.20)


# ---------------------------------------------------------------------------- placement
# rotations of a 2-pad 0402 / 0603: 0 = pad 1 west, 180 = pad 1 east, 90 = pad 1 south, 270 = pad 1 north
EAST_C1, EAST_C2, EAST_C3, EAST_C4 = 144.0, 147.0, 150.2, 152.6    # columns of the east block (part centres)
Y0 = HUB_AT[1]                     # rows below are written relative to the hub centre height
# strap row east of the column block: x per north pin, part centre height
STRAP_Y = 3.5
STRAP_X = {25: 154.6, 23: 155.8, 21: 157.0, 19: 158.2, 20: 159.6, 22: 161.8, 24: 163.0}
PLACE = {
    # west: crystal group and the PLLFILT / RBIAS / VDDA33(36) row (pad 1 up, GND pads on a bus)
    'C340': (130.8, Y0 - 2.25, 90), 'C339': (128.6, Y0 + 3.25, 270),
    'C336': (135.0, Y0 + 3.05, 270), 'R331': (134.05, Y0 + 3.05, 270), 'C338': (133.1, Y0 + 3.05, 270),
    # pocket inside the HUBA turn
    'C335': (135.1, Y0 - 2.9, 90), 'C321': (136.6, Y0 - 4.0, 180),
    # east side, column 1 at the pins (pad 1 west): straps and decoupling straight out of pins 18 / 15 / 12 / 10
    'R393': (EAST_C1, Y0 - 2.0, 0), 'C333': (EAST_C1, Y0 - 0.5, 0), 'R391': (EAST_C1, Y0 + 1.0, 0),
    'C332': (EAST_C1, Y0 + 2.0, 0),
    'C331': (EAST_C1, Y0 + 3.1, 0),                   # pin 5 (between the pairs): via + L4 to here
    'R383': (EAST_C1, Y0 - 3.0, 0),                   # series 100 k of PRTPWR3 right above its strap R393
    # column 2: pins 17 / 16 / 14 / 13 through the gaps of column 1
    'R343': (EAST_C2, Y0 - 1.9, 180), 'R392': (EAST_C2, Y0 - 0.9, 0), 'C337': (EAST_C2, Y0 + 0.1, 0),
    'R342': (EAST_C2, Y0 + 1.1, 180),
    # column 3: series 100 k of PRTPWR2 / PRTPWR1 (L4 links from the straps); column 4: stagger capacitors
    'R382': (EAST_C3, Y0 - 0.9, 0), 'R381': (EAST_C3, Y0 + 1.1, 0),
    'C383': (EAST_C4, Y0 - 1.9, 0), 'C382': (EAST_C4, Y0 - 0.9, 0),
    # rail: bead (+3V3 west, via to the L3 plane) and bulk
    'FB331': (EAST_C4, Y0 + 1.1, 0), 'C330': (155.3, Y0 + 1.1, 0),
    # straps of the north pins at the ends of the L4 trunks (vertical, net pad towards the trunk via)
    'R339': (STRAP_X[25], STRAP_Y, 90), 'C334': (STRAP_X[23], STRAP_Y, 90), 'R345': (STRAP_X[21], STRAP_Y, 270),
    'R344': (STRAP_X[19], STRAP_Y, 270),
    'R394': (STRAP_X[20], STRAP_Y, 270), 'R384': (STRAP_X[20] + 1.0, STRAP_Y, 270),
    'R336': (STRAP_X[22], STRAP_Y, 90), 'R338': (STRAP_X[24], STRAP_Y, 270),
    'C384': (STRAP_X[20] + 1.0, STRAP_Y + 2.6, 270),
    # status LED (lit = configured, not suspended): rail -> D331 -> LED_K -> R341 -> SUSP_IND; R337 pull-up
    'R337': (147.0, Y0 + 2.9, 0), 'R341': (149.0, Y0 + 2.9, 180), 'D331': (151.5, Y0 + 2.9, 0),
    'TP381': (158.0, Y0 + 3.0, 0), 'TP384': (165.4, STRAP_Y + 2.6, 0),
}


def place(blk):
    blk.place(HUB, *HUB_AT, 90, ref_text='silk')
    blk.ep_vias(HUB)
    blk.place('Y302', *XTAL_AT, 0, ref_text='silk')
    for ref, (x, y, r) in PLACE.items():
        mode = 'silk' if ref.startswith(('D', 'TP')) else 'fab'
        blk.place(ref, x, y, r, ref_text=mode if not ref.startswith('TP') else 'hide')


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
    # necked part (heading south: P on the left = east when p_side 'L')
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
    # T1: pins 1/2, jog 0.36 west, down, west on Y_T1, step up to Y_T1W west of the crystal group, drop at T1
    t1 = floorplan.cell_port(1, 'USB_N')['x'] + 0.24
    x1 = (pin(1).x + pin(2).x) / 2
    xj = x1 - 0.36
    cl = [(x1, pin(1).y), (x1, ye), (xj, ye + 0.36), (xj, Y_T1 - c), (xj - c, Y_T1), (STEP_X1, Y_T1),
          (STEP_X1 - (Y_T1 - Y_T1W), Y_T1W), (t1 + c, Y_T1W), (t1, Y_T1W + c), (t1, 13.0)]
    rep['T1'] = _pair(blk, 'USB_T1_P', 'USB_T1_N', cl, 'L')
    # T2: pins 3/4, necked past the pin-5 via, down to Y_T2, west, step, drop at T2
    t2 = floorplan.cell_port(2, 'USB_N')['x'] + 0.24
    x2 = (pin(3).x + pin(4).x) / 2
    sx2 = STEP_X1 - 0.6
    cl = [(x2, pin(3).y), (x2, Y_T2 - c), (x2 - c, Y_T2), (sx2, Y_T2), (sx2 - (Y_T2 - Y_T2W), Y_T2W),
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
def twist_diff(start, d):
    """Length of line X minus line Y inside a twist of octopcb.twist.geometry WITHOUT compensation bumps
    (both measured up to the point where both lines are back at the pair pitch, sx)."""
    t = twmod.geometry(start, d, extra_x=0.0)
    along = lambda p: (p[0] - start[0]) * d[0] + (p[1] - start[1]) * d[1]
    sx = along(t['x_l1_out'][1])
    lx = g.plen(t['x_l1_in']) + g.plen(t['x_l4']) + g.plen(t['x_l1_out'][:2])
    ly = g.plen(t['y_l1_in']) + g.plen(t['y_l4']) + g.plen(t['y_l1_out'][:3]) + (sx - along(t['y_l1_out'][2]))
    return lx - ly


def draw_huba(blk):
    """Root port (heading north, P west = left) -> notch -> west along the edge lane -> twist (P ends on the
    right) -> over the hub -> S leg west of the hub -> east into pins 31 (P, south) / 30 (N, north)."""
    p31, p30 = blk.pad(HUB, 31), blk.pad(HUB, 30)
    c = 0.6
    xc = (ROOT_P[0] + ROOT_N[0]) / 2
    # part 1: root port -> twist start, P on the LEFT
    a = [(xc, ROOT_P[1]), (xc, Y_L + c), (xc - c, Y_L), (X_TW + 1.0, Y_L), (X_TW + 1.0 - (Y_TW - Y_L), Y_TW),
         (X_TW, Y_TW)]
    a_p, a_n = g.lines(a, 'L')
    # part 2: twist end -> pins, P on the RIGHT
    diff = twist_diff((X_TW, Y_TW), (-1.0, 0.0))        # X (= P) minus Y inside a bump-free twist
    xw = X_TW - 3.7                                      # twist end without bumps (twist.geometry: s_end 3.7)
    b = [(xw, Y_TW), (X_S + c, Y_TW), (X_S, Y_TW + c),
         (X_S, Y_ENTRY_W - c), (X_S + c, Y_ENTRY_W), (135.45, Y_ENTRY_W), (135.75, Y_ENTRY), (p31.x, Y_ENTRY)]
    b_p, b_n = g.lines(b, 'R')
    # compensation: rest P - rest N must equal -diff so that the twist needs no bump (it then is 3.7 mm long)
    rest = (g.plen(a_p) + g.plen(b_p)) - (g.plen(a_n) + g.plen(b_n))
    need = rest + diff                                   # N must grow by this much
    if need > 0.01:                                      # bumps on N in the notch (heading north, N east)
        a_n = g.insert_bumps(a_n, 0, need, -1, at=0.35)
    elif need < -0.01:
        a_p = g.insert_bumps(a_p, 0, -need, +1, at=0.35)
    lp = g.draw(blk, HUBA_P, a_p) + g.draw(blk, HUBA_P, b_p)
    ln = g.draw(blk, HUBA_N, a_n) + g.draw(blk, HUBA_N, b_n)
    end, rep = blk.twist(HUBA_P, HUBA_N, (X_TW, Y_TW), (-1.0, 0.0), p_left=True, extra_p=lp - ln,
                         island=False, gnd_vias=False)
    if abs(end[0] - xw) > 1e-6:
        raise ValueError(f'HUBA twist ends at {end}, expected x {xw}: compensation did not cancel')
    # L3 GND island under the twist (clipped at the board edge) and two GND vias south of the lane
    blk.zone(GND, 'In2.Cu', geom.rect(xw - 0.3, 0.0, X_TW + 0.6, Y_TW + 1.55), priority=12,
             name='usb_leaves:L3 GND under twist HUBA')
    blk.via(GND, xw + 0.6, 2.35)                        # south of the lane (the board edge is north of it)
    tot_p, tot_n = lp + rep['len_p'], ln + rep['len_n']
    return {'length_p': round(tot_p, 4), 'length_n': round(tot_n, 4), 'skew': round(abs(tot_p - tot_n), 4),
            'twist': rep, 'diff_in_twist': round(diff, 4)}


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
        pts = [p.xy, (q.x + 0.3, p.y), (q.x, p.y + 0.3), q.xy]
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
    for pad, v in ((y2, (y2.x + 0.2, y2.y + 1.05)), (y4, (y4.x - 0.95, y4.y)),
                   (blk.pad('C340', 2), None), (blk.pad('C339', 2), None)):
        if v is None:
            v = (pad.x, pad.y - 0.75) if pad.ref == 'C340' else (pad.x - 0.85, pad.y)
        blk.track(GND, [pad.xy, v], 0.30)
        blk.via(GND, v)
    return {}


# ---------------------------------------------------------------------------- pocket (north-west corner)
def draw_pocket(blk):
    """Pin 29 (VDDA33) up-west into C335; pin 28 (SUSP_IND) straight to a via (L4 to the LED resistors);
    pins 26 / 27 (RESET_N, VBUS_DET = LEAFA_EN) joined and into C321, plus the LEAFA_EN port via."""
    pin = lambda n: blk.pad(HUB, n)
    p29, p28, p27, p26 = pin(29), pin(28), pin(27), pin(26)
    xe = p29.x - p29.w / 2
    c = blk.pad('C335', 1)
    blk.neck(RAIL, [(xe + 0.06, p29.y), (xe - 0.05, p29.y), (xe - 0.05 - (p29.y - c.y - 0.22), c.y + 0.22)])
    anchor(blk, p29)
    v28 = (136.1, p28.y - 0.85)
    blk.track(p28.net, [p28.xy, (v28[0], p28.y), v28], 0.20)
    blk.via(p28.net, v28)
    gv = (c.x, blk.pad('C335', 2).y - 0.72)
    blk.track(GND, [blk.pad('C335', 2).xy, gv], 0.30)
    blk.via(GND, gv)
    q1, q2 = blk.pad('C321', 1), blk.pad('C321', 2)
    ve = (p26.x, p26.y - 1.3)                            # LEAFA_EN via = the port (L4)
    blk.track(LEAF_EN, [p27.xy, (p27.x, q1.y)], 0.20)
    blk.track(LEAF_EN, [p26.xy, ve], 0.20)
    ye = p27.y - p27.h / 2 - 0.15
    blk.track(LEAF_EN, [(p27.x, ye), (p26.x, ye)], 0.20)
    blk.via(LEAF_EN, ve)
    blk.track(GND, [q2.xy, (c.x + 0.2, q2.y), (c.x, q2.y - 0.1)], 0.30)     # shares C335's GND via
    return {'leafa_en_via': list(ve)}


# ---------------------------------------------------------------------------- north pins -> via rows -> L4 trunks
ROW_A, ROW_B = 0.775, 1.325       # via rows, distance north of the pin centres
NORTH_ROWS = {19: ROW_A, 21: ROW_A, 23: ROW_A, 25: ROW_A, 20: ROW_B, 22: ROW_B, 24: ROW_B}
TRUNK_N = {24: 1.15, 22: 1.5, 20: 1.85}            # L4 north of the via rows (under the HUBA lane, L2 between)
TRUNK_S = {19: 3.42, 21: 3.70, 23: 4.11, 25: 4.52}  # L4 south of the via rows (between them and the EP vias)
END_N, END_S = 2.2, 4.75                            # trunk end vias above / below the strap row


def draw_north(blk):
    """Pins 19-25 (under the HUBA lane) go straight up to two staggered via rows and continue on L4 as two
    bundles of parallel trunks (three north of the rows, four south of them, the rail 0.20 mm wide) to a row
    of their parts east of the column block; each trunk comes up through a via next to its part's pad.
    The westmost trunk of each bundle leaves deepest and ends first, so no trunk crosses another."""
    out = {}
    for n, dy in NORTH_ROWS.items():
        p = blk.pad(HUB, n)
        v = (p.x, round(p.y - dy, 4))
        rail = p.net == blk.net(RAIL)
        if rail:
            blk.neck(RAIL, [p.xy, v])
        else:
            blk.track(p.net, [p.xy, v], 0.14)
        blk.via(p.net, v)
        xs = STRAP_X[n]
        w = 0.30 if rail else 0.12
        if n in TRUNK_N:
            yt, ye = TRUNK_N[n], END_N
        else:
            yt, ye = TRUNK_S[n], END_S
        k = abs(ye - yt)
        pts = [v, (v[0], yt), (xs - k, yt), (xs, ye)]
        blk.track(p.net, pts, w, layer='B.Cu')
        blk.via(p.net, xs, ye)
        out[str(n)] = round(g.plen(pts), 3)
    # vias to the pads of the strap row
    for n in NORTH_ROWS:
        ref = {19: 'R344', 21: 'R345', 23: 'C334', 25: 'R339', 20: 'R394', 22: 'R336', 24: 'R338'}[n]
        q = [pd for pd in blk.pads(ref) if pd.net == blk.pad(HUB, n).net][0]
        ye = END_N if n in TRUNK_N else END_S
        blk.track(q.net, [(STRAP_X[n], ye), q.xy], 0.20 if q.net == blk.net(RAIL) else 0.20)
    # PRTPWR4: strap R394 and series R384 side by side, their top pads joined; R384 -> C384 (PWR_EN_4)
    a1, b1 = blk.pad('R394', 1), blk.pad('R384', 1)
    blk.track(a1.net, [a1.xy, b1.xy], 0.20)
    b2, c1 = blk.pad('R384', 2), blk.pad('C384', 1)
    blk.track(b2.net, [b2.xy, c1.xy], 0.20)
    return out


def draw_rail(blk, pin10=True):
    """+3V3_HUB1 backbone on L4 (the rail pins sit between pairs, under the HUBA lane or behind the lanes of
    their neighbours, so most are reached through a via at the pin's capacitor):
      west: C335 (pin 29) and C336 (pin 36) -> down the west side -> pin 5's via;
      pin 5's via -> C331 (existing) <- C332 (pin 10) via;
      C333 (pin 15) via -> east under the columns -> the bead FB331 (main rail; the router joins the rest)."""
    out = []
    c335 = blk.pad('C335', 1)
    va = (round(c335.x - c335.w / 2 - 0.04, 3), c335.y + 0.22)           # touches C335's rail pad
    p36 = blk.pad(HUB, 36)
    vb = (135.7, p36.y)                                                   # on pin 36's track
    v5 = pin5_via(blk)
    for v in (va, vb):
        blk.via(RAIL, v)
    pts = [va, (va[0], vb[1] - 0.3), (va[0] + 0.3, vb[1]), vb]
    blk.track(RAIL, pts, 0.30, layer='B.Cu')
    ym = v5[1] - 0.3
    pts2 = [vb, (vb[0] + (ym - vb[1]), ym), (v5[0] - 0.3, ym), v5]
    blk.track(RAIL, pts2, 0.30, layer='B.Cu')
    out += [g.plen(pts), g.plen(pts2)]
    xe = blk.pad(HUB, 10).x + blk.pad(HUB, 10).w / 2 + 0.3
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
    return round(sum(out), 3)


def draw_susp(blk):
    """SUSP_IND (pin 28, via in the pocket) on L4 down the hub's west side (under its lands), east under the
    downstream fan, up beside R337 / R341 at the LED (slow strap / LED line)."""
    net = '/USB/LeafA/SUSP_IND'
    p28 = blk.pad(HUB, 28)
    v0 = (136.1, round(p28.y - 0.85, 4))
    r1, r2 = blk.pad('R337', 2), blk.pad('R341', 2)
    xm = round((r1.x + r2.x) / 2, 3)
    v1 = (xm, r1.y + 0.7)
    yl = 10.55
    xd = 133.95
    pts = [v0, (xd + 0.25, v0[1]), (xd, v0[1] + 0.25), (xd, yl - 0.25), (xd + 0.25, yl), (xm - (yl - v1[1]), yl), v1]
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
    for n, strap, ser, vx in ((12, 'R391', 'R381', xe + 0.4), (16, 'R392', 'R382', None)):
        p, a, b = pin(n), blk.pad(strap, 1), blk.pad(ser, 1)
        va = (vx, p.y) if vx is not None else (a.x - 0.77, a.y)
        vb = (b.x - b.w / 2 - 0.4, b.y)
        blk.via(p.net, va)
        blk.via(p.net, vb)
        blk.track(p.net, [vb, b.xy], 0.20)
        dy = vb[1] - va[1]
        blk.track(p.net, [va, (vb[0] - abs(dy), va[1]), vb] if abs(dy) > 1e-6 else [va, vb], 0.20, layer='B.Cu')
    # pin 5 -> via between the necked T2 / T3 pairs -> L4 -> C331 (rail via beside its pad 1)
    p5 = pin(5)
    v5 = pin5_via(blk)                                  # overlaps the land's outer end by 0.02 mm: no stub
    blk.via(RAIL, v5)
    anchor(blk, p5)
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
Y_EN4 = 10.2                             # PWR_EN_4 on L1 above the T4 lane
START = {1: (153.6, 9.6), 2: (154.3, 9.6), 3: (155.0, 9.6)}   # start vias (router joins the east block)


def draw_pwr_en(blk):
    """PWR_EN_1 / _2 west on L4 under the T1 / T2 lanes (and past the hole), PWR_EN_3 on L4 under the T4 lane;
    each comes up through a via just north of its cell port and enters the port on L1.  PWR_EN_4 stays on
    L1 above the T4 lane (its port lies east of T4's drop).  Rows: the run that turns west lowest starts
    furthest east, so the three L4 runs never cross."""
    out = {}
    for k in (1, 2, 3):
        port = floorplan.cell_port(k, 'PWR_EN')
        net = port['net']
        sv = START[k]
        y = Y_EN[k]
        v = (port['x'], 12.6)
        blk.via(net, sv)
        if k == 3:
            pts = [sv, (sv[0], y - 0.4), (sv[0] - 0.4, y), v]
        else:
            pts = [sv, (sv[0], y - 0.4), (sv[0] - 0.4, y), (v[0] + (v[1] - y), y), v]
        blk.track(net, pts, 0.20, layer='B.Cu')
        blk.via(net, v)
        blk.track(net, [v, (port['x'], port['y'])], 0.20)
        out[net] = round(g.plen(pts) + (port['y'] - v[1]), 3)
    port = floorplan.cell_port(4, 'PWR_EN')
    tp = blk.pad('TP384', 1)
    pts = [tp.xy, (tp.x, Y_EN4 - 0.6), (tp.x + 0.6, Y_EN4), (port['x'] - 0.6, Y_EN4), (port['x'], Y_EN4 + 0.6),
           (port['x'], port['y'])]
    blk.track(port['net'], pts, 0.20)
    out[port['net']] = round(g.plen(pts), 3)
    return out


HAND_NETS = ['/USB/LeafA/X1_OUT', '/USB/LeafA/X1_IN', '/USB/LeafA/PLLFILT', '/USB/LeafA/RBIAS', LEAF_EN,
             '/USB/LeafA/SUSP_IND', '/USB/LeafA/OCS_N1', '/USB/LeafA/OCS_N2', '/USB/LeafA/OCS_N3', '/USB/LeafA/OCS_N4',
             '/USB/LeafA/NON_REM1', '/USB/LeafA/CFG_SEL0', '/USB/LeafA/CFG_SEL1', '/USB/LeafA/CRFILT',
             '/USB/LeafA/PRTPWR1', '/USB/LeafA/PRTPWR2', '/USB/LeafA/PRTPWR3', '/USB/LeafA/PRTPWR4']


def route(blk):
    r = blk.router(region=geom.rect(127.0, 2.05, 167.5, 10.6), layers=('F.Cu', 'B.Cu'), passes=2)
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
    if route:
        rep['router'] = globals()['route'](blk)
    return rep
