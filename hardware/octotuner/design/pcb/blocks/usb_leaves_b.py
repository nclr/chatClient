"""Leaf B: U303 in USB strip B (x 40-200, y 92-105) with its 40 parts, HUBB from the root port down the
corridor (x 200-204) and along the board edge, the four pairs USB_T5..T8 and PWR_EN_5..8 to the cell ports
(part of blocks/usb_leaves.py).

U303 sits at rotation 270 at (139.25, 98.15): that is U302 of leaf A rotated 180 degrees about (139.25, 52.5).
Everything that hangs on the hub's pins the same way in both leaves (crystal and PLLFILT / RBIAS / VDDA33 row,
the pin 26-29 pocket, the PRTPWR / OCS / CRFILT / VDD33 columns, the rail backbone) is drawn by leaf A's
functions through a ROTATED sub-block (origin (278.5, 105), rotation 180: its local frame is leaf A's board
frame), so the two leaves are the same construction.  Leaf-B-specific (board frame unless "local"):
  * downstream fan: leaf B's ports 1..4 go to T5..T8 = x 180 / 140 / 100 / 60 (ruling B4), the same x as
    leaf A, but the lanes are mirrored (two lanes west: T7 nearer the cells, T8 nearer the hub; T6 straight;
    T5 east) and the PWR_EN ports lie 3 mm WEST of each pair.  PWR_EN_6 (x 137) sits between T7's lane and
    the cell edge: T7's lane stays >= 0.5 mm from a via placed on the PWR_EN_6 port itself, then steps up
    to y 92.8 (ruling V8: 0.91 mm from T8 over x 100.6-136);
  * HUBB arrives from the corridor along the board edge (lane y 103.28, outer line 1.04 mm from the L2 plane
    edge, ruling V2) and enters the east-facing upstream pins after one turn north (no wrap round the hub);
    the B3 twist sits on the edge lane east of the HUBB leg (y 103.03, spread 0.49), with a GND via 0.6-1.0
    mm from each of its vias on an L3 GND island (ruling V4) and the L1 GND strip stitched at <= 3 mm;
  * pins 19-25 (south side, towards the board edge; local "north"): the mounting hole H406 (120, 100.5) =
    local (158.5, 4.5) takes the place of leaf A's strap row, and no part may sit in the 3 mm edge band
    (ruling V1).  The six slow lines therefore run along the edge band past the hole, three on L1 straight
    from the lands and three on L4 from their via-row vias, to a strap row WEST of the hole (local x
    163.6-172.0, board 114.9-106.5): R364 R365 R356 pull-ups (rail by an L1 bus from the bead's rail via),
    R358 R359 pull-downs, R398 / R388 / C388 (PRTPWR4 -> PWR_EN_8);
  * LEAFB_EN: from the pocket via on L4 east past the twist (outside its 0.5 mm L4 GND ring), through C322
    and along y 101.05 to the corridor (x 203) and up it to the root's port (203.45, 44.0);
  * LED, its rail (L4 branch from the backbone) and test pads in the free area east of the crystal.
"""
import importlib.util
from pathlib import Path

from octopcb import floorplan, geom
from octopcb.ctx import Block


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f'{name}.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


g = _load('usb_leaves_geo')
la = _load('usb_leaves_a')

ORIGIN = (278.5, 105.0)            # rotated frame: local (x, y) -> board (278.5 - x, 105 - y)
HUB = 'U303'
GND = 'GND'
RAIL = '/USB/LeafB/+3V3_HUB2'
HUBB_P, HUBB_N = '/USB/HUBB_P', '/USB/HUBB_N'
LEAF_EN = '/USB/LEAFB_EN'
ROOT_P = (200.69, 44.0)            # root block PORTS (blocks/usb.py), heading south
ROOT_N = (200.21, 44.0)
X_COR = 202.0                      # HUBB down the corridor on this centre line (>= 1.5 mm from the L3 split x 200)


def tb(p):
    return (round(ORIGIN[0] - p[0], 6), round(ORIGIN[1] - p[1], 6))


# HUBB (board frame): leaf A's lane / twist / leg / entry heights, rotated
Y_LB = round(ORIGIN[1] - la.Y_L, 4)            # 103.28: along the board edge (outer line 1.04 mm from the L2 edge)
Y_TWB = round(ORIGIN[1] - la.Y_TW, 4)          # 103.03: at the twist
X_TWB = 149.9                                   # twist start (east end), travelling west; ends at 146.44
X_STEPB = X_TWB + 0.5                           # the lane steps from Y_LB to Y_TWB between X_STEPB and X_STEPB - 0.25
X_V = round(ORIGIN[0] - la.X_S, 4)             # 146.0: HUBB leg (north) east of the hub = leaf A's S leg rotated
Y_EB = round(ORIGIN[1] - la.Y_ENTRY, 4)        # 98.9: entry at the pins
Y_EW = round(ORIGIN[1] - la.Y_ENTRY_W, 4)      # 99.14: entry east of the escape zone
X_JOGB = round(ORIGIN[0] - la.X_JOG, 4)        # 142.75
Y_STITCHB = round(ORIGIN[1] - la.Y_STITCH, 4)  # 104.27: L1 GND strip stitching vias
# downstream lanes (pair centre lines)
# phase 3d integration (V15): Y_T5 0.1 mm further south (was 93.7) for cell 5's LDO ground channel
Y_T8, Y_T7, Y_T5 = 94.47, 93.11, 93.8
Y_T7W, X_T7S = 92.8, 136.2                      # T7 steps up to Y_T7W west of X_T7S (ruling V8)
# PWR_EN runs on L4 under the lanes.  Phase 3d integration (V16): PWR_EN_5..7 moved south (were 93.0 / 92.45 /
# 92.6) so that the 1.0 mm +5V5_PRE link (layout.py, L4, y 91.8) passes north of them with 0.25 mm
Y_EN = {5: 93.2, 6: 92.75, 7: 92.75, 8: 93.3}

# south band (local frame = leaf A's board frame): six trunks along the edge band past the hole keep-out
# (158.5, 4.5) r 4.5, to the strap row west of it (board), local x 163.6-172.0 at y 4.5
BAND_FCU = {22: 0.58, 21: 0.85, 19: 1.12}      # L1 trunks straight from the lands (local y)
BAND_L4 = {25: 0.58, 24: 0.85, 20: 1.12}       # L4 trunks from the via-row vias
STRAP_YB, END_B, Y_RAILB = 4.5, 3.25, 6.4
STRAP_REF = {19: 'R344', 21: 'R345', 22: 'R336', 24: 'R338', 25: 'R339', 20: 'R394'}
B_LOCAL = {'R344': (163.6, STRAP_YB, 90), 'R394': (164.8, STRAP_YB, 270), 'R384': (166.0, STRAP_YB, 270),
           'C384': (167.2, STRAP_YB, 90), 'R345': (168.4, STRAP_YB, 90), 'R338': (169.6, STRAP_YB, 270),
           'R336': (170.8, STRAP_YB, 90), 'R339': (172.0, STRAP_YB, 270),
           'C321': (115.5, 4.9, 0),                   # LEAFB_EN filter on its L4 run (board (163.0, 100.1))
           'C330': (149.65, 9.45, 0),                # 10 uF bulk (leaf A's spot lies in the hole keep-out)
           'R381': (la.PLACE['R381'][0], la.PLACE['R381'][1] - 0.1, la.PLACE['R381'][2])}   # 0.1 mm south: room for PWR_EN_5's via
EN8_VIA = (166.6, 5.75)                         # local: PWR_EN_8 down to L4 (between R388 / C388 and the bus)
# rail island on L3 (local): leaf A's, cut back 4.2 mm from the hole
B_ISLAND = [(137.8, 1.0), (154.3, 1.0), (154.3, 6.3), (150.8, 6.3), (150.8, 10.75), (135.4, 10.75),
            (135.4, 3.96), (137.8, 3.96)]
# LEAFB_EN and SUSP_IND on L4 (local): out of the pocket under the via rows, past the twist's L4 ring
EN_PATH = [(137.33, 3.25), (134.3, 3.25), (134.0, 3.55), (132.3, 3.55), (131.9, 3.95)]
Y_ENB = 3.95
EN_TAP = (115.02, Y_ENB)                        # local: via to C322.1
SUSP_PATH = [(136.5, 3.75), (135.6, 3.75), (135.42, 3.93), (133.3, 3.93), (132.88, 4.35), (125.4, 4.35)]
Y_LEDRAIL = 7.45                                # local: L4 rail branch to the LED group
S5 = (127.79, 96.4)                             # PWR_EN_5 start via between R385.2 and C350's GND pad
START = {7: (125.5, 95.7), 6: (126.2, 95.7), 8: tb(EN8_VIA)}

# leaf A reference -> leaf B reference
REFMAP = {'U302': 'U303', 'Y302': 'Y303', 'FB331': 'FB351', 'D331': 'D351', 'C321': 'C322', 'TP381': 'TP385',
          'TP384': 'TP388'}
for _n in range(330, 346):
    REFMAP[f'C{_n}'] = f'C{_n + 20}'
    REFMAP[f'R{_n}'] = f'R{_n + 20}'
for _n in (1, 2, 3, 4):
    for _p in ('C38', 'R38', 'R39'):
        REFMAP[f'{_p}{_n}'] = f'{_p}{_n + 4}'


def netmap(n):
    if n.startswith('/USB/LeafA/'):
        rest = n[len('/USB/LeafA/'):]
        rest = {'+3V3_HUB1': '+3V3_HUB2', 'X1_IN': 'X2_IN', 'X1_OUT': 'X2_OUT'}.get(rest, rest)
        return '/USB/LeafB/' + rest
    if n == '/USB/LEAFA_EN':
        return LEAF_EN
    if n.startswith('/USB/HUBA_'):
        return '/USB/HUBB_' + n[-1]
    if n.startswith('USB_T') and n[5] in '1234':
        return f'USB_T{int(n[5]) + 4}{n[6:]}'
    if n.startswith('PWR_EN_') and n[7:] in ('1', '2', '3', '4'):
        return f'PWR_EN_{int(n[7:]) + 4}'
    return n


# parts placed through the rotated frame (leaf A's table) and parts placed in the board frame
ROT_PARTS = ['C340', 'C339', 'C336', 'R331', 'C338', 'C335', 'R393', 'C333', 'R391', 'C332', 'R383',
             'R343', 'R392', 'C337', 'R342', 'R382', 'C383', 'C382', 'FB331', 'C334']
BOARD_PLACE = {
    'C351': (131.5, 96.0, 180),                     # pin 5 (between the pairs): via + L4 (T8's lane lies under col. 1)
    'R357': (153.5, 98.5, 0), 'R361': (155.5, 98.5, 180), 'D351': (158.0, 98.5, 0),
    'TP385': (175.5, 96.6, 0), 'TP388': (57.0, 95.6, 0),
}
PARTS = (['U303', 'Y303'] + [REFMAP[r] for r in ROT_PARTS] + list(BOARD_PLACE) + [REFMAP[r] for r in B_LOCAL])
LEAF_EN_PORT = (203.45, 44.0)      # = the root block's LEAFB_EN port (F.Cu since integration): arrives heading north
# integrator change (docs/layout/BOARD.md): LEAFB_EN leaves L4 for L1 at x = 203.45 (east of HUBB, >= 0.84 mm
# from it) between these y values, so that the integrator's L4 links can cross the corridor: the port stub
# y 44.0-46.2 (VMID_A tie, y 42.0-45.5) and y 83.75-92.35 (VMID_B tie y 84.3-87.7, +5V5_PRE at y 91.45)
LEAF_EN_HOP_X = 203.45
LEAF_EN_HOP_TOP = 46.2
LEAF_EN_HOP_LOW = (83.75, 92.35)
# ruling V17 (Phase 3d): LEAFB_EN >= 1.5 mm from VIN_RP / VIN_FUSED copper (power block, x >= 204.3).  The L4
# run moves 0.4 mm west (1.6 mm from the VIN_FUSED pour); the top hop's via moves as far west as HUBB_P's
# 0.5 mm rule lets it (x 203.12: 0.50 mm from HUBB_P, 0.97 mm from the VIN_RP pour, was 0.63)
X_EN_COR = 202.6                   # LEAFB_EN on L4 up the corridor
LEAF_EN_TOP_X = 203.12             # top hop: L1 from the port, 45 degrees west, down to the via at this x
PORTS = [
    dict(name='HUBB_P', net=HUBB_P, x=ROOT_P[0], y=ROOT_P[1], layer='F.Cu', dir='N'),
    dict(name='HUBB_N', net=HUBB_N, x=ROOT_N[0], y=ROOT_N[1], layer='F.Cu', dir='N'),
    dict(name='LEAFB_EN', net=LEAF_EN, x=LEAF_EN_PORT[0], y=LEAF_EN_PORT[1], layer='F.Cu', dir='N'),
    dict(name='LEAFB_3V3', net='+3V3', x=278.5 - la.BEAD_VIA[0], y=105.0 - la.BEAD_VIA[1], layer='In2.Cu', dir='-'),
]
ALLOW_UNCONNECTED = []


def rotated_block(blk):
    region = geom.rect(78.5, 0.0, 238.5, 13.0)       # strip B in the rotated frame
    return Block(blk.board, 'usb_leaves_b', origin=ORIGIN, rot=180, refmap=REFMAP, netmap=netmap, region=region)


# ---------------------------------------------------------------------------- placement
def place(blk, br):
    br.place('U302', *la.HUB_AT, 90, ref_text='silk')
    br.ep_vias('U302')
    la.ref_at(br, 'U302', *la.HUB_REF)
    br.place('Y302', *la.XTAL_AT, 0, ref_text='silk')
    la.ref_at(br, 'Y302', *la.XTAL_REF)
    for ref in ROT_PARTS:
        x, y, r = la.PLACE[ref]
        br.place(ref, x, y, r)
    for ref, (x, y, r) in B_LOCAL.items():
        br.place(ref, x, y, r)
    for ref, (x, y, r) in BOARD_PLACE.items():
        mode = 'silk' if ref.startswith('D') else ('hide' if ref.startswith('TP') else 'fab')
        blk.place(ref, x, y, r, ref_text=mode)
    la.ref_at(blk, 'D351', 158.0, 100.2, 0)          # below the LED (its rail vias lie above it)
    la.tp_labels(blk, {'TP385': 'EN5', 'TP388': 'EN8'})


# ---------------------------------------------------------------------------- downstream pairs
def _pair_north(blk, net_p, net_n, centre, neck=None):
    """Pair heading north first (P on the left = west), optionally necked (0.20 / 0.15) up to y_end, widened
    at y_full."""
    if neck is None:
        lp, ln = g.lines(centre, 'L')
        return g.draw(blk, net_p, lp), g.draw(blk, net_n, ln)
    y_end, y_full = neck
    x0, y0 = centre[0]
    pp = [(x0 - g.NECK_HALF, y0), (x0 - g.NECK_HALF, y_end), (x0 - g.HALF, y_full)]
    pn = [(x0 + g.NECK_HALF, y0), (x0 + g.NECK_HALF, y_end), (x0 + g.HALF, y_full)]
    lp, ln = g.lines([(x0, y_full)] + list(centre[1:]), 'L')
    a = g.draw(blk, net_p, pp[:2], g.NECK_W) + g.draw(blk, net_p, pp[1:], g.NECK_W)
    b = g.draw(blk, net_n, pn[:2], g.NECK_W) + g.draw(blk, net_n, pn[1:], g.NECK_W)
    return a + g.draw(blk, net_p, lp), b + g.draw(blk, net_n, ln)


def draw_downstream(blk):
    pin = lambda n: blk.pad(HUB, n)
    ye = pin(1).y - pin(1).h / 2                        # land outer end (north)
    c = 0.6
    xc = {k: (floorplan.cell_port(k, 'USB_P')['x'] + floorplan.cell_port(k, 'USB_N')['x']) / 2 for k in (5, 6, 7, 8)}
    rep = {}
    # T8: pins 9 (P) / 8 (N), 45 degrees north-west from the land ends onto the lane nearer the hub, drop at x 60
    x8 = (pin(8).x + pin(9).x) / 2
    cl = [(x8, pin(8).y), (x8, ye), (x8 - (ye - Y_T8), Y_T8), (xc[8] + c, Y_T8), (xc[8], Y_T8 - c), (xc[8], 92.0)]
    rep['T8'] = _pair_north(blk, 'USB_T8_P', 'USB_T8_N', cl)
    # T7: pins 7 / 6, necked past the pin-5 via, west on the lane nearer the cells (clear of the PWR_EN_6 port
    # via at x 137), then one step up to Y_T7W, drop at x 100
    x7 = (pin(6).x + pin(7).x) / 2
    cl = [(x7, pin(6).y), (x7, Y_T7 + c), (x7 - c, Y_T7), (X_T7S, Y_T7), (X_T7S - (Y_T7 - Y_T7W), Y_T7W),
          (xc[7] + c, Y_T7W), (xc[7], Y_T7W - c), (xc[7], 92.0)]
    rep['T7'] = _pair_north(blk, 'USB_T7_P', 'USB_T7_N', cl, neck=(ye - 0.6, ye - 0.665))
    # T6: pins 4 / 3 straight up onto the port (necked past the pin-5 via)
    x6 = (pin(3).x + pin(4).x) / 2
    rep['T6'] = _pair_north(blk, 'USB_T6_P', 'USB_T6_N', [(x6, pin(3).y), (x6, 92.0)], neck=(ye - 0.6, ye - 0.665))
    # T5: pins 2 / 1, jog 0.36 east, east on its lane, drop at x 180
    x5 = (pin(1).x + pin(2).x) / 2
    xj = x5 + 0.36
    cl = [(x5, pin(1).y), (x5, ye), (xj, ye - 0.36), (xj, Y_T5 + c), (xj + c, Y_T5), (xc[5] - c, Y_T5),
          (xc[5], Y_T5 - c), (xc[5], 92.0)]
    rep['T5'] = _pair_north(blk, 'USB_T5_P', 'USB_T5_N', cl)
    return {k: {'length_p': round(v[0], 4), 'length_n': round(v[1], 4), 'skew': round(abs(v[0] - v[1]), 4)}
            for k, v in rep.items()}


# ---------------------------------------------------------------------------- HUBB
def draw_hubb(blk):
    """Root port (heading south, P east = left) -> jog onto x 202 -> down the corridor -> west along the
    board edge -> step out to y 103.03 -> twist (P ends on the right) -> north on the leg east of the hub ->
    west into pins 31 / 30."""
    p31 = blk.pad(HUB, 31)
    c = 0.6
    xr = (ROOT_P[0] + ROOT_N[0]) / 2
    d = (-1.0, 0.0)
    start = (X_TWB, Y_TWB)
    geo, diff = la.twist_plain(start, d, la.SPREAD)
    xw = geo['end'][0]
    a = [(xr, ROOT_P[1]), (xr, ROOT_P[1] + 0.5), (X_COR, ROOT_P[1] + 0.5 + (X_COR - xr)), (X_COR, Y_LB - c),
         (X_COR - c, Y_LB), (X_STEPB, Y_LB), (X_STEPB - (Y_LB - Y_TWB), Y_TWB), start]
    a_p, a_n = g.lines(a, 'L')
    b = [(xw, Y_TWB), (X_V + la.C_L, Y_TWB), (X_V, Y_TWB - la.C_L), (X_V, Y_EW + la.C_E), (X_V - la.C_E, Y_EW),
         (X_JOGB + (Y_EW - Y_EB), Y_EW), (X_JOGB, Y_EB), (p31.x, Y_EB)]
    b_p, b_n = g.lines(b, 'R')
    rest = (g.plen(a_p) + g.plen(b_p)) - (g.plen(a_n) + g.plen(b_n))
    need = rest + diff
    if need > 0.01:                                      # bumps on N down the corridor (N west = right of travel)
        a_n = g.insert_bumps(a_n, 2, need, -1, at=0.5)
    elif need < -0.01:
        a_p = g.insert_bumps(a_p, 2, -need, +1, at=0.5)
    lp = g.draw(blk, HUBB_P, a_p) + g.draw(blk, HUBB_P, b_p)
    ln = g.draw(blk, HUBB_N, a_n) + g.draw(blk, HUBB_N, b_n)
    end, rep = blk.twist(HUBB_P, HUBB_N, start, d, p_left=True, spread=la.SPREAD, extra_p=lp - ln,
                         island=False, gnd_vias=False)
    if abs(end[0] - xw) > 1e-6:
        raise ValueError(f'HUBB twist ends at {end}, expected x {xw}: compensation did not cancel')
    # ruling V4: a GND via 0.6-1.0 mm from each twist via (X's first via on the edge side, the Y vias and X's
    # second via on the hub side, where LEAFB_EN passes 0.3 mm beyond them), five on the L3 GND island
    x1, x2 = geo['vias_x']
    y1, y2 = geo['vias_y']
    gv = [(x1[0], Y_STITCHB), (round((y1[0] + y2[0]) / 2, 3), round(y1[1] - 0.81, 3)),
          (x2[0], round(x2[1] - 0.84, 3)), (148.1, Y_STITCHB), (146.8, Y_STITCHB)]
    box = (round(xw - 0.3, 3), round(ORIGIN[1] - (la.Y_TW + la.SPREAD + 1.0), 3), round(X_TWB + 0.3, 3), 104.9)
    dists = la.twist_returns(blk, geo, gv, box, 'usb_leaves:L3 GND under twist HUBB')
    # L1 GND strip between the lane and the edge: stitching vias at <= 3 mm pitch (ruling V2)
    xs = [round(X_TWB + 1.1 + 3.0 * k, 3) for k in range(30) if X_TWB + 1.1 + 3.0 * k <= 201.0]
    for x in xs:
        blk.via(GND, x, Y_STITCHB)
    tot_p, tot_n = lp + rep['len_p'], ln + rep['len_n']
    return {'length_p': round(tot_p, 4), 'length_n': round(tot_n, 4), 'skew': round(abs(tot_p - tot_n), 4),
            'twist': rep, 'diff_in_twist': round(diff, 4), 'bumps_needed': round(need, 4),
            'twist_gnd_via_dist': dists, 'stitch_vias': len(xs) + 3}


# ---------------------------------------------------------------------------- south band (rotated frame)
def draw_south(br):
    """The six slow lines of pins 19-25 (local north side) to the strap row beyond the hole (local frame):
    22 / 21 / 19 on L1 straight up from their lands, 25 / 24 / 20 on L4 from their via-row vias, all along
    the edge band (local y 0.58-1.12, 0.32 mm from the hole's pad), each peeling off at its strap (the line
    nearest the parts first, so no two lines of a layer cross).  Pin 23 (VDD33) into the L3 rail island."""
    pin = lambda n: br.pad('U302', n)
    out = {}
    vias = {}
    for n in (25, 24, 23, 20):
        p = pin(n)
        v = (p.x, la.NORTH_ROW[n])
        if n == 23:
            br.neck(la.RAIL, [p.xy, v])
        else:
            br.track(p.net, [p.xy, v], 0.12)
        br.via(p.net, v)
        vias[n] = v
    xs_of = {n: B_LOCAL[r][0] for n, r in STRAP_REF.items()}
    for n, h in BAND_FCU.items():                       # L1: land -> edge band -> down onto the strap's net pad
        p, xs = pin(n), xs_of[n]
        q = [pd for pd in br.pads(STRAP_REF[n]) if pd.net == p.net][0]
        k = 1.0
        pts = [p.xy, (p.x, h + 0.2), (p.x + 0.2, h), (xs - k, h), (xs, h + k), q.xy]
        br.track(p.net, pts, 0.12)
        out[str(n)] = round(g.plen(pts), 3)
    for n, h in BAND_L4.items():                        # L4: via -> edge band -> end via -> L1 onto the pad
        p, xs = pin(n), xs_of[n]
        pts = la.trunk(vias[n], h, xs, END_B)
        br.track(p.net, pts, 0.12, layer='B.Cu')
        br.via(p.net, xs, END_B)
        q = [pd for pd in br.pads(STRAP_REF[n]) if pd.net == p.net][0]
        br.track(p.net, [(xs, END_B), q.xy], 0.20)
        out[str(n)] = round(g.plen(pts), 3)
    # the row's other pads (south): GND straps -> own GND via; pull-ups -> rail bus (L1) from the bead's rail via
    ups = []
    for n in (19, 20, 21, 22, 24, 25):
        o = [pd for pd in br.pads(STRAP_REF[n]) if pd.net != pin(n).net][0]
        if o.net == br.net(GND):
            v = (o.x, STRAP_YB + 1.25)
            br.track(GND, [o.xy, v], 0.30)
            br.via(GND, v)
        else:
            ups.append(o)
    ups.sort(key=lambda o: o.x)
    fb = br.pad('FB331', 2)
    ve = (fb.x + 0.5, fb.y - 1.0)                       # leaf A's rail via beside the bead (draw_rail)
    yb = Y_RAILB
    bus = [ve, (ve[0] + (8.3 - ve[1]), 8.3), (ups[0].x - (8.3 - yb), 8.3), (ups[0].x, yb), (ups[-1].x, yb)]
    br.track(la.RAIL, bus, 0.30)
    for o in ups:
        br.track(la.RAIL, [o.xy, (o.x, yb)], 0.30)
    # PRTPWR4: R398.1 -> R388.1; R388.2 -> C388.1 (PWR_EN_8) -> via -> L4 (draw_pwr_en); C388.2 -> GND via
    a1, b1 = br.pad('R394', 1), br.pad('R384', 1)
    br.track(a1.net, [a1.xy, b1.xy], 0.20)
    b2, c1, c2 = br.pad('R384', 2), br.pad('C384', 1), br.pad('C384', 2)
    br.track(b2.net, [b2.xy, c1.xy], 0.20)
    br.track(b2.net, [((b2.x + c1.x) / 2, b2.y), EN8_VIA], 0.20)
    br.via(b2.net, EN8_VIA)
    br.track(GND, [c2.xy, (c2.x, END_B)], 0.30)
    br.via(GND, c2.x, END_B)
    out['rail_bus'] = round(g.plen(bus), 3)
    return out


def draw_leaf_en(blk, br):
    """LEAFB_EN from its pocket via (rotated frame) on L4 under the via rows, between the pocket's vias and past
    the twist's L4 ring, along y 101.05 (C322 tapped on the way) to the corridor and up it under HUBB to the
    root block's LEAFB_EN port (L1 hops where the integrator's L4 links cross the corridor)."""
    a = [tb(p) for p in [la.EN_VIA] + EN_PATH]
    y = ORIGIN[1] - Y_ENB
    xc = X_EN_COR
    hx, (h1, h2) = LEAF_EN_HOP_X, LEAF_EN_HOP_LOW
    dx = hx - xc
    c = a + [(xc - 0.4, y), (xc, y - 0.4), (xc, h2 + dx), (hx, h2)]
    tx = LEAF_EN_TOP_X
    dt = tx - xc
    c2 = [(hx, h1), (xc, h1 - dx), (xc, LEAF_EN_HOP_TOP + dt), (tx, LEAF_EN_HOP_TOP)]
    px, py = LEAF_EN_PORT
    l1 = [[(hx, h2), (hx, h1)],
          [(tx, LEAF_EN_HOP_TOP), (tx, py + 0.4 + (px - tx)), (px, py + 0.4), LEAF_EN_PORT]]
    blk.track(LEAF_EN, c, 0.20, layer='B.Cu')
    blk.track(LEAF_EN, c2, 0.20, layer='B.Cu')
    for pts in l1:
        blk.track(LEAF_EN, pts, 0.20)
    for v in ((hx, h2), (hx, h1), (tx, LEAF_EN_HOP_TOP)):
        blk.via(LEAF_EN, v)
    # C322 (RESET_N / VBUS_DET filter): a via on the run, its GND pad to its own via
    q1, q2 = br.pad('C321', 1), br.pad('C321', 2)
    br.via(LEAF_EN, EN_TAP)
    br.track(LEAF_EN, [EN_TAP, (EN_TAP[0], q1.y), q1.xy] if abs(EN_TAP[0] - q1.x) > 1e-6 else [EN_TAP, q1.xy], 0.20)
    vg = (q2.x + 0.75, q2.y)
    br.track(GND, [q2.xy, vg], 0.30)
    br.via(GND, vg)
    return round(g.plen(c) + g.plen(c2) + sum(g.plen(q) for q in l1), 3)


# ---------------------------------------------------------------------------- pin 5 / pin 10 rail, SUSP_IND / LED
def draw_rail_b(blk, br):
    """Pin 5's via and pin 10's rail via (both drawn by leaf A's functions) -> C351 west of column 1 on L4
    (in leaf B the T8 lane runs under column 1, where leaf A has C331); bulk C350's plane via; the LED's two
    rail pads (R357.1, D351.2) by an L4 branch off the backbone (local y 7.45, south of the crystal's vias)."""
    v5 = tb(la.pin5_via(br))
    p10 = blk.pad(HUB, 10)
    v10 = (round(p10.x - p10.w / 2 - la.VIA_LAND, 4), p10.y)   # leaf A's rail via of pin 10, in the board frame
    q = blk.pad('C351', 1)
    vq = (round(q.x + 0.77, 4), q.y)
    blk.via(RAIL, vq)
    blk.track(RAIL, [vq, q.xy], 0.30)
    ym = 95.5
    pts = [v5, (v5[0] - (ym - v5[1]), ym), (v10[0] + (v10[1] - ym), ym), v10, (vq[0], v10[1])]
    if abs(vq[1] - v10[1]) > 1e-6:
        pts.append(vq)
    blk.track(RAIL, pts, 0.30, layer='B.Cu')
    # bulk C350: its rail pad down-east to a plane via on the L3 rail island (>= 0.6 mm from T8's lane)
    c = blk.pad('C350', 1)
    vc = (round(c.x + 0.725, 3), round(c.y + 1.05, 3))   # between C351.2, R362.1 and the PRTPWR1 L4 run
    blk.track(RAIL, [c.xy, (c.x, vc[1] - 0.725), vc], 0.30)
    blk.via(RAIL, vc)
    # LED rail: from the backbone's west side (local x RAIL_VIA) along local y 7.45 to vias under R357.1 / D351.2
    r1, d2 = br.pad('R337', 1), br.pad('D331', 2)
    x0 = la.RAIL_VIA[0]
    br.track(la.RAIL, [(x0, Y_LEDRAIL), (d2.x, Y_LEDRAIL)], 0.30, layer='B.Cu')
    for pd in (r1, d2):
        v = (pd.x, Y_LEDRAIL)
        br.via(la.RAIL, v)
        br.track(la.RAIL, [v, pd.xy], 0.30)
    return round(g.plen(pts), 3)


def draw_susp_b(blk, br):
    """SUSP_IND from pin 28's via (pocket, leaf A's construction) on L4 out of the pocket below LEAFB_EN, past
    the twist and east (board) to the LED group beyond the crystal."""
    net = '/USB/LeafB/SUSP_IND'
    r1, r2 = blk.pad('R357', 2), blk.pad('R361', 2)
    xm = round((r1.x + r2.x) / 2, 3)
    v1 = (xm, round(r1.y + 0.75, 3))
    lv1 = tb(v1)
    pts = [la.SUSP_VIA] + SUSP_PATH
    pts.append(lv1)
    br.track(net, pts, 0.15, layer='B.Cu')
    blk.via(net, v1)
    blk.track(net, [r1.xy, r2.xy], 0.20)
    blk.track(net, [v1, (xm, r1.y)], 0.20)
    d1, k1 = blk.pad('D351', 1), blk.pad('R361', 1)
    blk.track(d1.net, [k1.xy, d1.xy], 0.20)
    return round(g.plen(pts), 3)


# ---------------------------------------------------------------------------- PWR_EN runs
def draw_pwr_en(blk):
    """PWR_EN_5..8 on L4 under the lanes from start vias in the west block (the router joins them to the
    series resistors and stagger capacitors) or, for PWR_EN_8, from R388 / C388 in the strap row.  Each comes
    up through a via between its lane and the cell edge and enters the port on L1; PWR_EN_5's and PWR_EN_6's vias
    sit on their ports (T5's / T7's lane passes south of them; phase 3d: PWR_EN_5 for V15)."""
    out = {}
    for k in (5, 6, 7, 8):
        port = floorplan.cell_port(k, 'PWR_EN')
        net, y = port['net'], Y_EN[k]
        px = port['x']
        if k in (6, 7):
            blk.via(net, START[k])
        if k == 6:
            sv = START[k]
            v = (px, port['y'])
            pts = [sv, (sv[0], y + 0.3), (sv[0] + 0.3, y), (px - (y - v[1]), y), v]
        elif k == 5:
            v = (px, port['y'])                         # on the port (phase 3d, V15; was 92.45)
            s5 = S5
            blk.via(net, s5)
            blk.track(net, [blk.pad('R385', 2).xy, s5], 0.20)
            pts = [s5, (s5[0], y + 0.3), (s5[0] + 0.3, y), (px - (y - v[1]), y), v]
        elif k == 7:
            sv = START[k]
            v = (px, y)                                 # at the end of the lane (phase 3d, V16; was 92.6)
            pts = [sv, (sv[0], y + 0.3), (sv[0] - 0.3, y), v]
        else:
            sv = START[k]
            v = (px, 94.2)
            pts = [sv, (sv[0], y + 0.3), (sv[0] - 0.3, y), (px + 0.3, y), (px, y + 0.3), v]
        blk.track(net, pts, 0.20, layer='B.Cu')
        blk.via(net, v)
        if abs(v[1] - port['y']) > 1e-6:
            blk.track(net, [v, (px, port['y'])], 0.20)
        out[net] = round(g.plen(pts) + abs(v[1] - port['y']), 3)
        if k in (5, 8):
            tp = blk.pad('TP385' if k == 5 else 'TP388', 1)
            if k == 5:
                yb = (tp.x, y)
                vt = (tp.x, tp.y - 1.2)
                blk.track(net, [yb, vt], 0.20, layer='B.Cu')
                blk.via(net, vt)
                blk.track(net, [vt, tp.xy], 0.20)
            else:
                blk.track(net, [v, tp.xy], 0.20)
    return out


HAND_NETS = ['/USB/LeafB/X2_OUT', '/USB/LeafB/X2_IN', '/USB/LeafB/PLLFILT', '/USB/LeafB/RBIAS', LEAF_EN,
             '/USB/LeafB/SUSP_IND', '/USB/LeafB/OCS_N1', '/USB/LeafB/OCS_N2', '/USB/LeafB/OCS_N3',
             '/USB/LeafB/OCS_N4', '/USB/LeafB/NON_REM1', '/USB/LeafB/CFG_SEL0', '/USB/LeafB/CFG_SEL1',
             '/USB/LeafB/CRFILT', '/USB/LeafB/PRTPWR1', '/USB/LeafB/PRTPWR2', '/USB/LeafB/PRTPWR3',
             '/USB/LeafB/PRTPWR4', '/USB/LeafB/LED_K', 'PWR_EN_5', 'PWR_EN_8']
ROUTER_REGION = [(118.0, 94.9), (178.0, 94.9), (178.0, 101.8), (118.0, 101.8)]


def build(blk, route=True):
    br = rotated_block(blk)
    place(blk, br)
    rep = {'downstream': draw_downstream(blk)}
    rep['hubb'] = draw_hubb(blk)
    rep['analog'] = la.draw_analog(br)
    rep['pocket'] = la.draw_pocket(br)
    rep['east'] = la.draw_east(br, pin5=False)
    rep['rail'] = la.draw_rail(br, pin10=False, island=B_ISLAND)
    rep['rail_b'] = draw_rail_b(blk, br)
    rep['south'] = draw_south(br)
    rep['leaf_en'] = draw_leaf_en(blk, br)
    rep['susp_ind'] = draw_susp_b(blk, br)
    rep['pwr_en'] = draw_pwr_en(blk)
    if route:
        r = blk.router(region=ROUTER_REGION, layers=('F.Cu', 'B.Cu'), passes=2)
        rep['router'] = r.route(exclude=HAND_NETS, priority=[RAIL])
        rep['stub_vias_dropped'] = drop_stub_vias(blk)
    return rep


def drop_stub_vias(blk):
    """PWR_EN_6 / 7 start vias that the router reached on L4 only are stubs (KiCad 'via_dangling'): take
    them out again.  The router's L4 track and the L4 lane then meet end to end on the same point.  (The
    router cannot aim at a bare track end, so the via has to be there while it routes; the toolkit has no
    call to remove an item, so this edits the block's item lists in this file.)"""
    import pcbnew
    b = blk.board.b
    mm = pcbnew.ToMM
    gone = []
    for k in (6, 7):
        net = f'PWR_EN_{k}'
        x, y = START[k]

        def at(p):
            return abs(mm(p.x) - x) < 1e-3 and abs(mm(p.y) - y) < 1e-3
        layers = {t.GetLayer() for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == net
                  and (at(t.GetStart()) or at(t.GetEnd()))}
        if pcbnew.F_Cu in layers or layers != {pcbnew.B_Cu}:
            continue
        for i, (kind, it) in enumerate(blk.items):
            if kind == 'via' and it.GetNetname() == net and at(it.GetPosition()):
                del blk.items[i]
                blk.intent[:] = [e for e in blk.intent if e[1] is not it]
                b.Remove(it)
                gone.append(net)
                break
    return gone
