"""Leaf B: U303 in USB strip B (x 40-200, y 92-105) with its 40 parts, HUBB from the root port down the
corridor (x 200-204) and along the board edge, the four pairs USB_T5..T8 and PWR_EN_5..8 to the cell ports
(part of blocks/usb_leaves.py).

U303 sits at rotation 270 at (139.25, 98.5): that is U302 of leaf A rotated 180 degrees about (139.25, 52.5).
Everything that hangs on the hub's pins the same way in both leaves (crystal and PLLFILT / RBIAS / VDDA33 row,
the pin 26-29 pocket, the PRTPWR / OCS / CRFILT / VDD33 columns, the rail backbone) is drawn by leaf A's
functions through a ROTATED sub-block (origin (278.5, 105), rotation 180: its local frame is leaf A's board
frame), so the two leaves are the same construction.  Leaf-B-specific (board frame):
  * downstream fan: leaf B's ports 1..4 go to T5..T8 = x 180 / 140 / 100 / 60 (ruling B4), the same x as
    leaf A, but the lanes are mirrored (two lanes west: T7 nearer the cells, T8 nearer the hub; T6 straight;
    T5 east) and the PWR_EN ports lie 3 mm WEST of each pair.  PWR_EN_6 (x 137) sits between T7's lane and
    the cell edge: T7's lane stays >= 0.5 mm from a via placed on the PWR_EN_6 port itself;
  * HUBB arrives from the corridor along the board edge and enters the east-facing upstream pins after one
    turn north (no wrap round the hub); the B3 twist sits on the edge lane east of the HUBB leg;
  * pins 19-25 (south side, towards the board edge) escape through two via rows and two L4 trunk bundles
    to a row of their straps south-west of the hub (west of the hub the middle mounting hole (120, 100.5)
    limits the room);
  * LED and test pads in the free area east of the crystal.
"""
import importlib.util
from pathlib import Path

from octopcb import floorplan, geom
from octopcb import twist as twmod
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
Y_LB = 104.0                       # HUBB along the board edge
Y_TWB = 103.75                     # ... at the twist (via edge clearance)
X_TWB = 150.75                     # twist start (east end), travelling west (vias <= 10 mm from U303.30/31)
X_V = 146.0                        # HUBB leg (north) east of the hub = leaf A's S leg rotated
Y_EB, Y_EW = 99.25, 99.55          # entry at the pins / east of the escape zone (leaf A's entry rotated)
# downstream lanes (pair centre lines)
Y_T8, Y_T7, Y_T5 = 94.47, 93.11, 93.7
# PWR_EN runs on L4 under the lanes
Y_EN = {5: 93.0, 6: 92.45, 7: 92.6, 8: 93.3}
START = {7: (125.5, 95.6), 6: (126.2, 95.6), 5: (126.9, 95.6), 8: (124.1, 102.35)}
# south pins 19-25: via rows (distance south of the pin centres), L4 trunk heights, strap row
ROW_A, ROW_B = 0.775, 1.325
TRUNK_U = {19: 101.58, 21: 101.30, 23: 100.89, 25: 100.48}    # north of the via rows (towards the hub)
TRUNK_L = {20: 103.1, 22: 103.4, 24: 103.7}                    # south of the via rows (towards the edge)
SW_Y, SW_VIA_Y = 102.9, 101.85
SW_X = {19: 133.0, 21: 131.95, 23: 130.9, 25: 129.85, 20: 128.7, 22: 126.6, 24: 125.55}
SW_REF = {19: 'R364', 21: 'R365', 23: 'C354', 25: 'R359', 20: 'R398', 22: 'R356', 24: 'R358'}
SW_ROT = {19: 90, 21: 90, 23: 270, 25: 270, 20: 270, 22: 90, 24: 270}   # net pad on top (north)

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
ROT_PARTS = ['C340', 'C339', 'C336', 'R331', 'C338', 'C335', 'C321', 'R393', 'C333', 'R391', 'C332', 'R383',
             'R343', 'R392', 'C337', 'R342', 'R382', 'R381', 'C383', 'C382', 'FB331']
BOARD_PLACE = {
    'C351': (131.5, 96.4, 180),                     # pin 5 (between the pairs): via + L4 (T8's lane lies under col. 1)
    'C350': (128.35, 100.6, 0),                     # 10 uF bulk beside the bead (leaf A's spot is in the hole keep-out)
    'C388': (124.55, 103.6, 270),                   # PWR_EN_8 470 nF
    'R357': (153.5, 100.6, 0), 'R361': (155.5, 100.6, 180), 'D351': (158.0, 100.6, 0),
    'TP385': (175.5, 96.6, 0), 'TP388': (57.0, 95.6, 0),
}
PARTS = (['U303', 'Y303'] + [REFMAP[r] for r in ROT_PARTS] + list(BOARD_PLACE) + list(SW_REF.values()) + ['R388'])
PORTS = [
    dict(name='HUBB_P', net=HUBB_P, x=ROOT_P[0], y=ROOT_P[1], layer='F.Cu', dir='N'),
    dict(name='HUBB_N', net=HUBB_N, x=ROOT_N[0], y=ROOT_N[1], layer='F.Cu', dir='N'),
]
ALLOW_UNCONNECTED = []


def tb(p):
    return (round(ORIGIN[0] - p[0], 6), round(ORIGIN[1] - p[1], 6))


def rotated_block(blk):
    region = geom.rect(78.5, 0.0, 238.5, 13.0)       # strip B in the rotated frame
    return Block(blk.board, 'usb_leaves_b', origin=ORIGIN, rot=180, refmap=REFMAP, netmap=netmap, region=region)


# ---------------------------------------------------------------------------- placement
def place(blk, br):
    br.place('U302', *la.HUB_AT, 90, ref_text='silk')
    br.ep_vias('U302')
    br.place('Y302', *la.XTAL_AT, 0, ref_text='silk')
    for ref in ROT_PARTS:
        x, y, r = la.PLACE[ref]
        br.place(ref, x, y, r)
    for ref, (x, y, r) in BOARD_PLACE.items():
        mode = 'silk' if ref.startswith('D') else ('hide' if ref.startswith('TP') else 'fab')
        blk.place(ref, x, y, r, ref_text=mode)
    for n, ref in SW_REF.items():
        blk.place(ref, SW_X[n], SW_Y, SW_ROT[n])
    blk.place('R388', SW_X[20] - 1.05, SW_Y, 270)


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
    port = lambda k: floorplan.cell_port(k, 'USB_P')['x'] + 0.24 if k != 8 else floorplan.cell_port(k, 'USB_P')['x'] + 0.24
    xc = {k: (floorplan.cell_port(k, 'USB_P')['x'] + floorplan.cell_port(k, 'USB_N')['x']) / 2 for k in (5, 6, 7, 8)}
    rep = {}
    # T8: pins 9 (P) / 8 (N), no jog, west on the lane nearer the hub, drop at x 60
    x8 = (pin(8).x + pin(9).x) / 2
    cl = [(x8, pin(8).y), (x8, Y_T8 + c), (x8 - c, Y_T8), (xc[8] + c, Y_T8), (xc[8], Y_T8 - c), (xc[8], 92.0)]
    rep['T8'] = _pair_north(blk, 'USB_T8_P', 'USB_T8_N', cl)
    # T7: pins 7 / 6, necked past the pin-5 via, west on the lane nearer the cells, drop at x 100
    x7 = (pin(6).x + pin(7).x) / 2
    cl = [(x7, pin(6).y), (x7, Y_T7 + c), (x7 - c, Y_T7), (xc[7] + c, Y_T7), (xc[7], Y_T7 - c), (xc[7], 92.0)]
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
    board edge -> twist (P ends on the right) -> north on the leg east of the hub -> west into pins 31 / 30."""
    p31 = blk.pad(HUB, 31)
    c = 0.6
    xr = (ROOT_P[0] + ROOT_N[0]) / 2
    a = [(xr, ROOT_P[1]), (xr, ROOT_P[1] + 0.5), (X_COR, ROOT_P[1] + 0.5 + (X_COR - xr)), (X_COR, Y_LB - c),
         (X_COR - c, Y_LB), (X_TWB + 1.0, Y_LB), (X_TWB + 1.0 - (Y_LB - Y_TWB), Y_TWB), (X_TWB, Y_TWB)]
    a_p, a_n = g.lines(a, 'L')
    diff = la.twist_diff((X_TWB, Y_TWB), (-1.0, 0.0))
    xw = X_TWB - 3.7
    b = [(xw, Y_TWB), (X_V + c, Y_TWB), (X_V, Y_TWB - c), (X_V, Y_EW + c), (X_V - c, Y_EW), (143.05, Y_EW),
         (142.75, Y_EB), (p31.x, Y_EB)]
    b_p, b_n = g.lines(b, 'R')
    rest = (g.plen(a_p) + g.plen(b_p)) - (g.plen(a_n) + g.plen(b_n))
    need = rest + diff
    if need > 0.01:                                      # bumps on N down the corridor (N west = right of travel)
        a_n = g.insert_bumps(a_n, 2, need, -1, at=0.5)
    elif need < -0.01:
        a_p = g.insert_bumps(a_p, 2, -need, +1, at=0.5)
    lp = g.draw(blk, HUBB_P, a_p) + g.draw(blk, HUBB_P, b_p)
    ln = g.draw(blk, HUBB_N, a_n) + g.draw(blk, HUBB_N, b_n)
    end, rep = blk.twist(HUBB_P, HUBB_N, (X_TWB, Y_TWB), (-1.0, 0.0), p_left=True, extra_p=lp - ln,
                         island=False, gnd_vias=False)
    if abs(end[0] - xw) > 1e-6:
        raise ValueError(f'HUBB twist ends at {end}, expected x {xw}: compensation did not cancel')
    blk.zone(GND, 'In2.Cu', geom.rect(xw - 0.3, Y_TWB - 1.55, X_TWB + 0.6, 105.0), priority=12,
             name='usb_leaves:L3 GND under twist HUBB')
    blk.via(GND, xw + 0.6, 102.75)                     # north of the lane (the board edge is south of it)
    blk.via(GND, X_TWB - 0.4, 102.75)
    tot_p, tot_n = lp + rep['len_p'], ln + rep['len_n']
    return {'length_p': round(tot_p, 4), 'length_n': round(tot_n, 4), 'skew': round(abs(tot_p - tot_n), 4),
            'twist': rep, 'diff_in_twist': round(diff, 4)}


# ---------------------------------------------------------------------------- south pins -> via rows -> L4 trunks
def draw_south(blk):
    """Pins 19-25 face the board edge: straight down to two staggered via rows, L4 west in two bundles
    (four nets between the rows and the exposed-pad vias, three between the rows and the edge), each trunk up
    through a via north of its strap in the south-west row.  The trunk nearest its via row ends first."""
    out = {}
    for n in (19, 20, 21, 22, 23, 24, 25):
        p = blk.pad(HUB, n)
        dy = ROW_A if n in TRUNK_U else ROW_B
        v = (p.x, round(p.y + dy, 4))
        rail = p.net == blk.net(RAIL)
        if rail:
            blk.neck(RAIL, [p.xy, v])
        else:
            blk.track(p.net, [p.xy, v], 0.14)
        blk.via(p.net, v)
        yt = TRUNK_U[n] if n in TRUNK_U else TRUNK_L[n]
        xs = SW_X[n]
        k = abs(SW_VIA_Y - yt)
        w = 0.30 if rail else 0.12
        pts = [v, (v[0], yt), (xs + k, yt), (xs, SW_VIA_Y)]
        blk.track(p.net, pts, w, layer='B.Cu')
        blk.via(p.net, xs, SW_VIA_Y)
        q = [pd for pd in blk.pads(SW_REF[n]) if pd.net == p.net][0]
        blk.track(p.net, [(xs, SW_VIA_Y), q.xy], 0.30 if rail else 0.20)
        out[str(n)] = round(g.plen(pts), 3)
    a1, b1 = blk.pad('R398', 1), blk.pad('R388', 1)    # PRTPWR4 strap and series side by side, top pads joined
    blk.track(a1.net, [a1.xy, b1.xy], 0.20)
    return out


# ---------------------------------------------------------------------------- pin 5 / pin 10 rail, SUSP_IND / LED
def draw_rail_b(blk):
    """Pin 5's via and pin 10's rail via (both drawn by leaf A's functions) -> C351 west of column 1 on L4
    (in leaf B the T8 lane runs under column 1, where leaf A has C331)."""
    v5 = la.pin5_via(_BR)                               # local frame of the rotated block
    v5 = tb(v5)
    p10 = blk.pad(HUB, 10)
    v10 = (round(p10.x - p10.w / 2 - 0.3, 4), p10.y)    # leaf A's rail via of pin 10, in the board frame
    q = blk.pad('C351', 1)
    vq = (round(q.x + 0.77, 4), q.y)
    blk.via(RAIL, vq)
    blk.track(RAIL, [vq, q.xy], 0.30)
    ym = 95.5
    pts = [v5, (v5[0] - (ym - v5[1]), ym), (v10[0] + (v10[1] - ym), ym), v10, (vq[0], v10[1])]
    if abs(vq[1] - v10[1]) > 1e-6:
        pts.append(vq)
    blk.track(RAIL, pts, 0.30, layer='B.Cu')
    return round(g.plen(pts), 3)


def draw_susp_b(blk):
    """SUSP_IND from pin 28's via (pocket, leaf A's construction) on L4 east to the LED group beyond the crystal."""
    net = '/USB/LeafB/SUSP_IND'
    v0 = tb((136.1, la.HUB_AT[1] - 2.0 - 0.85))         # leaf A's pin-28 via, rotated
    r1, r2 = blk.pad('R357', 2), blk.pad('R361', 2)
    xm = round((r1.x + r2.x) / 2, 3)
    v1 = (xm, round(r1.y + 0.75, 3))
    pts = [v0, (xm - (v1[1] - v0[1]) if v1[1] > v0[1] else xm, v0[1]), v1]
    blk.track(net, pts, 0.15, layer='B.Cu')
    blk.via(net, v1)
    blk.track(net, [r1.xy, r2.xy], 0.20)
    blk.track(net, [v1, (xm, r1.y)], 0.20)
    d1, k1 = blk.pad('D351', 1), blk.pad('R361', 1)
    blk.track(d1.net, [k1.xy, d1.xy], 0.20)
    return round(g.plen(pts), 3)


# ---------------------------------------------------------------------------- PWR_EN runs
def draw_pwr_en(blk):
    """PWR_EN_5..8 on L4 under the lanes from start vias in the west block (the router joins them to the
    series resistors and stagger capacitors).  Each comes up through a via between its lane and the cell edge
    and enters the port on L1; PWR_EN_6's via sits on its port (T7's lane passes 0.5 mm north of it)."""
    out = {}
    for k in (5, 6, 7, 8):
        port = floorplan.cell_port(k, 'PWR_EN')
        net, sv, y = port['net'], START[k], Y_EN[k]
        px = port['x']
        blk.via(net, sv)
        if k == 6:
            v = (px, port['y'])
            pts = [sv, (sv[0], y + 0.3), (sv[0] + 0.3, y), (px - (y - v[1]), y), v]
        elif k == 5:
            v = (px, 92.6)
            pts = [sv, (sv[0], y + 0.3), (sv[0] + 0.3, y), (px - (y - v[1]), y), v]
        elif k == 7:
            v = (px, 92.6)
            pts = [sv, (sv[0], y + 0.3), (sv[0] - 0.3, y), v]
        else:
            v = (px, 94.2)
            pts = [sv, (sv[0], y + 0.3), (sv[0] - 0.3, y), (px + 0.3, y), (px, y + 0.3), v]
        blk.track(net, pts, 0.20, layer='B.Cu')
        blk.via(net, v)
        if k != 6:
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
             '/USB/LeafB/PRTPWR4', '/USB/LeafB/LED_K']
ROUTER_REGION = [(118.0, 94.9), (178.0, 94.9), (178.0, 101.8), (140.6, 101.8), (140.6, 104.6), (118.0, 104.6)]
_BR = None


def build(blk, route=True):
    global _BR
    br = rotated_block(blk)
    _BR = br
    place(blk, br)
    rep = {'downstream': draw_downstream(blk)}
    rep['hubb'] = draw_hubb(blk)
    rep['analog'] = la.draw_analog(br)
    rep['pocket'] = la.draw_pocket(br)
    rep['east'] = la.draw_east(br, pin5=False)
    rep['rail'] = la.draw_rail(br, pin10=False)
    rep['rail_b'] = draw_rail_b(blk)
    rep['south'] = draw_south(blk)
    rep['susp_ind'] = draw_susp_b(blk)
    rep['pwr_en'] = draw_pwr_en(blk)
    if route:
        r = blk.router(region=ROUTER_REGION, layers=('F.Cu', 'B.Cu'), passes=2)
        rep['router'] = r.route(exclude=HAND_NETS, priority=[RAIL])
    return rep
