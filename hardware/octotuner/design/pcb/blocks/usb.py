"""USB ROOT block (docs/ARCHITECTURE.md 7.1 zone 'USB root' x 200-240 / y 0-34 and the corridor stub
x 200-204 / y 34-44; rulings U1-U6, S11-S14, S17, S20, M2, L2-L5, B1, B2, B9).  The leaf hubs, strips A / B and
the corridor below y = 44 are blocks/usb_leaves.py; they continue from this block's PORTS.

Frame: the block is instantiated once at the board origin, unrotated: LOCAL = BOARD coordinates (mm,
y down).  Every position below derives from a handful of anchors (J301, U304, L301, U301, the crystal);
parts are placed relative to their pins.

Signal path (design/sheets/usb.py, docs/footprints/usb.md), all USB90 pairs on L1 only, no via:
  J301 USB-C (right edge) -> U304 USBLC6 (pass-through) -> L301 ACM2012 choke -> U301 root hub (ruling B2:
  with L301's windings as amended, D+ stays on the right of travel the whole way, so no twist is needed)
  U301 port 1 -> HUBA north along the zone's west edge -> port HUBA_P / HUBA_N (201.76 / 202.24, 11.0)
  U301 port 2 -> HUBB down the corridor stub -> port HUBB_P / HUBB_N (200.69 / 200.21, 44.0)
  (the one P/N twist per hub-to-hub link, ruling B3, is drawn near the leaf hub by blocks/usb_leaves.py)

Helper modules (same directory, prefix usb_): usb_geo.py (pair chirality, the P/N twist, hub pin
geometry, bumps), usb_check.py (measurements DRC does not make; docs/layout/usb.md quotes it).
"""
import importlib.util
from pathlib import Path

from octopcb import geom

_spec = importlib.util.spec_from_file_location('usb_geo', Path(__file__).with_name('usb_geo.py'))
ug = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ug)

NAME = 'usb'

# ---------------------------------------------------------------------------- region (ARCHITECTURE 7.1)
# Second round: this module is the USB ROOT only (the leaf hubs, strips A / B and the corridor below y = 44
# are blocks/usb_leaves.py).  Region: root zone x 200-240 / y 0-34 plus the corridor stub x 200-204 / y 34-44
# that carries the HUBB trunk, minus a notch x 200-204 / y 0-11 north of the HUBA port (where the leaf-A
# continuation of HUBA turns into strip A), plus a tab beyond x = 240 for the part of the J301 body that
# overhangs the board edge by design (docs/footprints/usb.md 5.2: mouth 0.49 mm beyond the edge, courtyard
# 0.79 mm).  Every port lies on this border.
J301_TAB = (15.5, 26.5)
NOTCH = (204.0, 11.0)         # x 200 .. NOTCH[0], y 0 .. NOTCH[1]: left to the leaf-A continuation of HUBA
STUB_Y = 44.0                 # the corridor stub ends here (HUBB port)
REGION = [(NOTCH[0], 0.0), (240.0, 0.0), (240.0, J301_TAB[0]), (241.0, J301_TAB[0]), (241.0, J301_TAB[1]),
          (240.0, J301_TAB[1]), (240.0, 34.0), (204.0, 34.0), (204.0, STUB_Y), (200.0, STUB_Y), (200.0, NOTCH[1]),
          (NOTCH[0], NOTCH[1])]

# ---------------------------------------------------------------------------- anchors
J301_AT = (236.81, 21.0)      # rot 90, mouth east: footprint 'PCB edge' line (local y +3.19) on x = 240
U304_AT = (229.3, 20.5)       # ESD array, rot 180 (D+ row north, D- row south, VCLAMP west, GND east)
L301_AT = (218.1, 20.5)       # choke, rot 180 (CONN pads east, UP pads west)
HUBB_X = 200.45               # HUBB runs down the corridor on this line (west edge of the corridor)
HUBA_X = 202.0                # HUBA runs north on this line
HUBA_PORT_Y = 11.0            # ... up to here (open end of this build)
HUBB_PORT_Y = 44.0            # ... down to here in the corridor (open end of this build)
WEST_COL = 202.45             # column of U301's west-side parts (pin 5 capacitor, port-disable straps)
U301_AT = (208.3, 26.5)       # root hub, rot 0 (UP pins north, DN1/DN2 west)

GND = 'GND'
V3 = '+3V3'
CONN_P, CONN_N = '/USB/USB_CONN_P', '/USB/USB_CONN_N'
UP_P, UP_N = '/USB/USB_UP_P', '/USB/USB_UP_N'
HUBA_P, HUBA_N = '/USB/HUBA_P', '/USB/HUBA_N'
HUBB_P, HUBB_N = '/USB/HUBB_P', '/USB/HUBB_N'

HUBA_X_P, HUBA_X_N = HUBA_X - 0.24, HUBA_X + 0.24     # heading north: D+ on the left (west)
HUBB_X_P, HUBB_X_N = HUBB_X + 0.24, HUBB_X - 0.24     # heading south: D+ on the left (east)
V3_PORT = (204.0, 40.0)       # +3V3 from the hub LDO (power block) -> L3 +3V3 plane of the usb zones
LEAFA_EN_PORT = (200.0, 12.0)     # L4, west border just south of the notch: towards leaf A in strip A
LEAFB_EN_PORT = (203.45, STUB_Y)  # L1 (integrator change, docs/layout/BOARD.md): south end of the corridor stub
LEAFB_EN_RUN_X = 202.3            # L4: LEAFB_EN runs south down the corridor stub here
LEAFB_EN_HOP = (203.45, 41.30)    # integrator: via L4 -> L1, so that the VMID_A tie crosses the corridor on L4
PORTS = [
    dict(name='+3V3', net=V3, x=V3_PORT[0], y=V3_PORT[1], layer='F.Cu', dir='E'),
    dict(name='+3V3_PLANE', net=V3, x=202.0, y=36.0, layer='In2.Cu', dir='C'),
    dict(name='GND', net=GND, x=210.0, y=10.0, layer='In1.Cu', dir='C'),
    # pair trunks to the leaf hubs: blocks/usb_leaves.py continues from these points (B3 twist near the leaf)
    dict(name='HUBA_P', net=HUBA_P, x=HUBA_X_P, y=HUBA_PORT_Y, layer='F.Cu', dir='N'),
    dict(name='HUBA_N', net=HUBA_N, x=HUBA_X_N, y=HUBA_PORT_Y, layer='F.Cu', dir='N'),
    dict(name='HUBB_P', net=HUBB_P, x=HUBB_X_P, y=HUBB_PORT_Y, layer='F.Cu', dir='S'),
    dict(name='HUBB_N', net=HUBB_N, x=HUBB_X_N, y=HUBB_PORT_Y, layer='F.Cu', dir='S'),
    # leaf enables (root PRTPWR1/2 -> R324 / R325 22 k): the integrator joins them on L4 to the leaf ports
    dict(name='LEAFA_EN', net='/USB/LEAFA_EN', x=LEAFA_EN_PORT[0], y=LEAFA_EN_PORT[1], layer='B.Cu', dir='W'),
    dict(name='LEAFB_EN', net='/USB/LEAFB_EN', x=LEAFB_EN_PORT[0], y=LEAFB_EN_PORT[1], layer='F.Cu', dir='S'),
]
ALLOW_UNCONNECTED = []


ROOT_PARTS = ['J301', 'R301', 'R302', 'D301', 'D302', 'U304', 'C306', 'L301', 'C301', 'R307', 'R303', 'R304',
              'C302', 'U305', 'C303', 'U306', 'C304', 'R305', 'C305', 'TP301', 'TP302', 'TP303', 'TP304', 'TP305',
              'U301', 'Y301', 'FB301', 'C310', 'C311', 'C312', 'C313', 'C314', 'C315', 'C316', 'C317', 'C318',
              'C319', 'C320', 'D310', 'D311', 'R311', 'R312', 'R313', 'R314', 'R315', 'R316', 'R317', 'R318',
              'R319', 'R320', 'R321', 'R322', 'R323', 'R324', 'R325', 'R326', 'R327']


def parts():
    return list(ROOT_PARTS)


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


# ---------------------------------------------------------------------------- upstream port
def place_root(blk):
    blk.place('J301', *J301_AT, 90, ref_text='silk')
    blk.place('U304', *U304_AT, 180, ref_text='silk')
    blk.place('L301', *L301_AT, 180, ref_text='silk')
    blk.place('U301', *U301_AT, 0, ref_text='silk')
    # C306 at U304 pin 5 (ESD_VCLAMP, west middle), between the two rows of the pass-through, its GND
    # end away from U304 (ruling S11: the clamp rail has this capacitor and nothing else); courtyards touch
    blk.place('C306', U304_AT[0] - 2.095 - 0.955, U304_AT[1], 180)   # pad 1 (VCLAMP) east, pad 2 (GND) west


def draw_upstream(blk):
    """J301 -> U304 -> L301 -> U301 pins 31 / 30, both pairs on L1 with no via (ruling B2; module docstring)."""
    rep = {}
    jp = {n: blk.pad('J301', n) for n in ('A6', 'A7', 'B6', 'B7', 'A5', 'B5')}
    h = ug.HALF_PITCH
    lp = ln = 0.0                                       # running lengths of P and N (L1 + L4 tracks)
    # ---- receptacle links, all on L1: D+ (B6 <-> A6) in front of the land row around A7's front end,
    # D- (A7 <-> B7) behind it around A6's rear end.  The pair leaves from B6 (D+) / A7 (D-).
    fx = jp['A6'].x + jp['A6'].w / 2                    # front end of the lands (towards the mouth)
    rx = jp['A6'].x - jp['A6'].w / 2                    # rear end
    lx_ = fx + 0.40
    lp += ug.draw_line(blk, CONN_P, [(fx - 0.10, jp['B6'].y), (lx_ - 0.10, jp['B6'].y), (lx_, jp['B6'].y + 0.10),
                                     (lx_, jp['A6'].y - 0.10), (lx_ - 0.10, jp['A6'].y), (fx - 0.10, jp['A6'].y)], 0.20)
    yc = (jp['B6'].y + jp['A7'].y) / 2
    bx = rx - 0.55                                      # D- link: down at bx, into B7 at its north edge
    yb7 = jp['B7'].y - 0.08
    ln += ug.draw_line(blk, CONN_N, [(bx, yc + h), (bx, yb7 - 0.15), (bx + 0.15, yb7), (rx + 0.08, yb7)], 0.20)
    # ---- pair from the rear of B6 / A7, spread to U304's rows (1.9 mm apart) with mirrored jogs that end
    # inside the pads, through U304 under its body (pads 3 -> 4 and 1 -> 6)
    u3, u1 = blk.pad('U304', 3), blk.pad('U304', 1)     # east side: D+ north (3), D- south (1)
    u4, u6 = blk.pad('U304', 4), blk.pad('U304', 6)     # west side: D+ north (4), D- south (6)
    s = u3.y - (yc - h)                                 # (negative) lateral travel of P to its row
    s = abs(s)
    ex = u3.x + u3.w / 2                                # outer end of U304's east pads
    x0 = ex - 0.08 + s                                  # spread starts here, ends 0.08 inside the pads
    lp += ug.draw_line(blk, CONN_P, [(rx + 0.15, yc - h), (x0, yc - h), (x0 - s, u3.y), (u4.x, u4.y)])
    ln += ug.draw_line(blk, CONN_N, [(rx + 0.15, yc + h), (x0, yc + h), (x0 - s, u1.y), (u6.x, u6.y)])
    # GND of U304 (pad 2, east middle): via under the package body; VCLAMP (pad 5) to C306, C306 to a via
    p2, p5 = blk.pad('U304', 2), blk.pad('U304', 5)
    blk.via(GND, U304_AT)
    blk.track(GND, [p2.xy, U304_AT], 0.30)
    c1_, c2_ = blk.pad('C306', 1), blk.pad('C306', 2)
    # the clamp track runs on to the west end of C306's pad 1: it lies between the two rows where the B1 zone
    # cuts them, so KiCad does not take the 1.9 mm apart rows for a coupled pair (they are not one)
    blk.track('/USB/ESD_VCLAMP', [p5.xy, (round(c1_.x - c1_.w / 2 + 0.10, 3), c1_.y)], 0.30)
    gv = (round(c2_.x - c2_.w / 2 - 0.15 - 0.225 - 0.03, 2), yc)
    blk.via(GND, gv)
    blk.track(GND, [c2_.xy, gv], 0.30)
    # ---- rows on past C306 and its via, converge (mirrored jogs) to the pair: D+ north, D- south
    xw = gv[0] - 0.30                                   # rows end here
    lp += ug.draw_line(blk, CONN_P, [(u4.x, u4.y), (xw, u4.y), (xw - s, yc - h)])
    ln += ug.draw_line(blk, CONN_N, [(u6.x, u6.y), (xw, u6.y), (xw - s, yc + h)])
    # ---- ruling B2: straight on into L301's 1/2 side, D+ (north = right of travel) into pad 2, D- into pad 1.
    # No twist, no via: D+ stays on the right of travel from J301 to U301 (design/standalone/usb/tools/b2_proof.py)
    c2, c1 = blk.pad('L301', 2), blk.pad('L301', 1)     # CONN side (east): P north (2), N south (1)
    a3, a4 = blk.pad('L301', 3), blk.pad('L301', 4)     # UP side (west): P north (3), N south (4)
    if (c2.net, c1.net, a3.net, a4.net) != tuple(blk.net(n) for n in (CONN_P, CONN_N, UP_P, UP_N)):
        raise ValueError('L301 pads 2 / 1 / 3 / 4 are not on CONN_P / CONN_N / UP_P / UP_N: not the B2 netlist')
    j = c1.y - (yc + h)                                 # jog into the 0.8 mm pitch choke pads
    ce = c1.x + c1.w / 2
    t_end = ce - 0.08 + j
    tail_p = [(xw - s, yc - h), (t_end, yc - h), (ce - 0.08, c2.y), c2.xy]
    tail_n = [(xw - s, yc + h), (t_end, yc + h), (ce - 0.08, c1.y), c1.xy]
    extra = (lp + ug.polylen(tail_p)) - (ln + ug.polylen(tail_n))
    lp += ug.draw_line(blk, CONN_P, tail_p if extra >= 0 else ug.bumped(tail_p[:2], -extra, -1) + tail_p[2:])
    ln += ug.draw_line(blk, CONN_N, ug.bumped(tail_n[:2], extra, +1) + tail_n[2:] if extra >= 0 else tail_n)
    rep['conn'] = {'length_p': round(lp, 4), 'length_n': round(ln, 4), 'skew': round(abs(lp - ln), 4)}
    # ---- L301 3/4 side -> one left turn -> U301 pins 31 (D+) / 30 (D-): D+ stays on the right of travel
    we = a4.x - a4.w / 2
    p31, p30 = blk.pad('U301', 31), blk.pad('U301', 30)
    xc = (p31.x + p30.x) / 2
    yend = p31.y - p31.h / 2 - 0.15
    corner = [(we + 0.08 - j, yc), (xc + 0.60, yc), (xc, yc + 0.60), (xc, yend)]
    cp, cn = ug.pair_lines(corner, 'R')
    up_p = [a3.xy, (we + 0.08, a3.y)] + cp + [p31.xy]   # full-width entry into the 0.5 mm pitch lands
    up_n = [a4.xy, (we + 0.08, a4.y)] + cn + [p30.xy]
    extra = ug.polylen(up_p) - ug.polylen(up_n)         # the inner line of the left turn (P) is shorter
    k0 = 2                                              # the straight west run is segment 2 -> 3
    if extra >= 0:
        up_n = up_n[:k0] + ug.bumped(up_n[k0:k0 + 2], extra, +1) + up_n[k0 + 2:]   # N south: bulge south
    else:
        up_p = up_p[:k0] + ug.bumped(up_p[k0:k0 + 2], -extra, -1) + up_p[k0 + 2:]  # P north: bulge north
    lu = ug.draw_line(blk, UP_P, up_p)
    lv = ug.draw_line(blk, UP_N, up_n)
    rep['up'] = {'length_p': round(lu, 4), 'length_n': round(lv, 4), 'skew': round(abs(lu - lv), 4)}
    # ---- CC1 / CC2: out of the land corner away from the pair, to a via (the 0.5 mm neighbours of the
    # pair lands cannot run beside it on L1, rule 'USB90 to other nets')
    cc = {}
    a5, b5 = jp['A5'], jp['B5']
    y0 = a5.y + 0.12                                    # CC1: out of the land's south corner (0.5 from B7's link)
    v = (round(rx - 0.70, 2), round(y0 + 0.40, 2))
    r1 = blk.pad('R301', 1)                             # CC1 stays on L1: on to R301 pad 1 (no via)
    blk.track('/USB/CC1', [(rx + 0.05, y0), (rx - 0.30, y0), v], 0.15)
    blk.track('/USB/CC1', [a5.xy, (a5.x - 0.04, a5.y)], 0.15)   # anchor on the pad centre (no router stub)
    blk.track('/USB/CC1', [v, (round(r1.x + 0.15 + (r1.y - v[1]), 3), v[1]), (r1.x + 0.15, r1.y)], 0.20)
    cc['/USB/CC1'] = v
    v = (round(rx - 0.47, 2), b5.y)                     # CC2: straight to a via right behind its land
    blk.track('/USB/CC2', [(rx + 0.05, b5.y), v], 0.15)
    blk.via('/USB/CC2', v)
    cc['/USB/CC2'] = v
    # VBUS (B4/A9 north, A4/B9 south) and GND (B1/A12, A1/B12) lands: short tracks to vias behind them;
    # the two VBUS vias are joined on L4 under the pair (L2 between)
    vb = {}
    for name, net, dy, dx in (('B4', 'VBUS_UP', 0.0, 0.95), ('A4', 'VBUS_UP', 0.0, 0.95),
                              ('B1', GND, -0.15, 0.55), ('A1', GND, 0.15, 0.55)):
        q = blk.pad('J301', name)
        v = (round(rx - dx, 2), round(q.y + dy, 2))
        blk.track(net, [(rx + 0.10, q.y), (rx - 0.10, q.y), v], 0.30)
        blk.via(net, v, power=(net == 'VBUS_UP'))
        vb[name] = v
    xl = vb['B4'][0] - 0.60                             # L4 link 0.6 mm west of the vias (clear of the CC vias)
    blk.track('VBUS_UP', [vb['B4'], (xl, vb['B4'][1] + 0.60), (xl, vb['A4'][1] - 0.60), vb['A4']], 0.30,
              layer='B.Cu')
    rep['cc_vias'] = cc
    return rep


# ---------------------------------------------------------------------------- root hub support
# Positions relative to U301 (rot 0, centre U301_AT): land ends at +-3.2 mm from the centre.
# Second round (rulings B1 / B9):
#  * north-west: the crystal sits WEST of the X_OUT escape, so pin 32 runs straight up beside it into X_OUT
#    (top-right pad) and pin 33 runs under the crystal into X_IN (bottom-left pad); pins 34 / 35 run under the
#    crystal to a column of their parts west of it (C318 PLLFILT, R311 RBIAS), with the X_IN load capacitor
#    C319 on top of that column and the X_OUT load capacitor C320 above the X_OUT pad; C316 (VDDA33, pin 36)
#    sits right above pin 36 (Phase 3d, ruling V13);
#  * the HUBA trunk runs north along the west edge of the zone (HUBA_W), which makes room for that column;
#  * west: pin 5 (VDDA33) turns south-west at once, away from HUBB, and pins 6..9 fan out in parallel to the
#    port-disable straps (rows 1.05 mm apart).
# Phase 3d (ruling V13): C316 sits right above pin 36 between the U301 and Y301 courtyards; the crystal, C320
# and C319 moved 0.40 mm north to open that band, and pins 33-35 run straight up east of C316 before they turn
# west under the crystal.
XTAL_SHIFT = 0.40
XTAL_AT = (205.9, round(19.8 - XTAL_SHIFT, 3))   # Y301 rot 0: X_IN (1) bottom-left, X_OUT (3) top-right
XO_X = 208.05                 # X_OUT escape: vertical at this x, 0.52 mm from the USB_UP_P track
NW_COL = 202.8                # column of C319 / C318 / R311 (rot 180: pad 1 east)
NW_ROWS = {'C319': round(19.6 - XTAL_SHIFT, 3), 'C318': 21.25, 'R311': 22.3}
C316_AT = (205.70, 22.45)     # VDDA33 (pin 36), rot 180: pad 1 (rail) right above the pin, courtyard 0.05 mm
                              # north of U301's
RBIAS_DROP_X = 204.5          # RBIAS drops from its row under the crystal to R311 here (west of C316)
C316_GND_VIA = (204.55, 22.9)
WEST_COL = 202.15             # column of the port-disable straps R312..R315 (pad 2 east)
C311_X = 202.65               # pin 5 capacitor, east of the column: its GND pad gets a via towards HUBB
C311_Y = 26.75
STRAP_ROWS = (27.8, 28.85, 29.9, 30.95)


def place_root_support(blk):
    cx, cy = U301_AT
    P = lambda dx, dy: (round(cx + dx, 3), round(cy + dy, 3))
    # north-west: crystal, load capacitors, PLLFILT / RBIAS / VDDA33 column
    blk.place('Y301', *XTAL_AT, 0, ref_text='silk')
    blk.place('C320', XTAL_AT[0] + 1.1, round(17.05 - XTAL_SHIFT, 3), 90)   # X_OUT load, pad 1 (X_OUT) down
    for ref, y in NW_ROWS.items():
        blk.place(ref, NW_COL, y, 180)                  # pad 1 (signal) east, pad 2 (GND) west
    blk.place('C316', *C316_AT, 180)                    # VDDA33 (pin 36), pad 1 east over the pin
    # north-east pocket under the upstream pair: pin 29 decoupling and the pin 28 (SUSP_IND) strap
    blk.place('C315', *P(2.9, -4.05), 0)                # VDDA33 (pin 29), pad 1 west
    blk.place('R317', *P(5.0, -3.3), 0)                 # SUSP_IND 47k to GND (strap NON_REM0 = 0)
    # east side: pin 23 decoupling at the pin; straps of pins 22 / 24 / 25 in a second column
    blk.place('C314', *P(4.5, 0.15), 0)                 # VDD33 (pin 23), pad 1 west
    blk.place('R318', *P(6.9, -0.6), 0)                 # CFG_SEL0 10k to GND (pin 24)
    blk.place('R319', *P(6.9, -1.7), 0)                 # HS_IND 47k to GND (pin 25)
    blk.place('R316', *P(6.9, 1.3), 0)                  # NON_REM1 47k to the rail (pin 22)
    # south side: fan to a row of parts 1.1 mm apart (pin order kept)
    row = [('C312', 10, 270), ('R322', 12, 270), ('R326', 13, 90), ('C317', 14, 270), ('C313', 15, 270),
           ('R323', 16, 270), ('R327', 17, 90)]
    x0 = cx - 3.3
    for i, (ref, pin, rot) in enumerate(row):
        blk.place(ref, round(x0 + 1.1 * i, 3), round(cy + 5.95, 3), rot)
    blk.place('R324', *P(-4.4, 5.95), 270)              # LEAFA_PWR -> 22k -> LEAFA_EN, pad 1 up
    blk.place('R325', *P(4.4, 5.95), 270)               # LEAFB_PWR -> 22k -> LEAFB_EN, pad 1 up
    # west side: pin 5 decoupling and the four port-disable straps (pins 6..9), one column
    blk.place('C311', C311_X, C311_Y, 180)              # VDDA33 (pin 5), pad 1 east
    for ref, y in zip(('R312', 'R313', 'R314', 'R315'), STRAP_ROWS):
        blk.place(ref, WEST_COL, y, 0)                  # pad 2 (PRT_DIS) east
    # rail: bead from +3V3 and the bulk capacitor
    blk.place('FB301', *P(9.0, 2.6), 0)                 # pad 1 +3V3 west, pad 2 rail east
    blk.place('C310', *P(9.0, 4.4), 0)                  # 10 uF, pad 1 rail
    place_root_misc(blk)


LED_X = 236.5
LED_Y = (28.6, 31.4)          # D311 (HOST), D310 (HS)
LED_R_Y = (27.05, 30.0)       # R321, R320 (between J301 / the LEDs, courtyards 0.1 mm apart)
TP_ORDER = ('TP303', 'TP302', 'TP304', 'TP305', 'TP301')
TP_LABEL = {'TP301': 'VBUS', 'TP302': 'VOK', 'TP303': 'RST', 'TP304': 'ENA', 'TP305': 'ENB'}


def place_root_misc(blk):
    """Receptacle neighbours (CC, VBUS), the VBUS sense / reset chain, LEDs and test pads."""
    jx = J301_AT[0] - 3.70 - 0.54                       # rear end of the J301 lands
    # CC pull-downs and TVS at the CC vias (behind the land row)
    g = lambda v: round(round(v / 0.05) * 0.05, 2)      # 0.05 mm placement grid
    blk.place('R302', g(jx - 2.9), 17.25, 180)          # CC2 5k1, pad 1 (CC2) east
    blk.place('D302', g(jx - 4.75), 17.25, 180)         # CC2 TVS
    blk.place('R301', g(jx - 2.9), 23.55, 180)          # CC1 5k1
    blk.place('D301', g(jx - 4.75), 23.55, 180)         # CC1 TVS
    # VBUS: input capacitor, bleed, divider, test pad (south of U304)
    blk.place('C301', 229.0, 25.6, 0)                   # 1 uF 50 V 0603, pad 1 VBUS west
    blk.place('R307', 229.0, 27.2, 0)                   # 22k bleed across C301
    blk.place('R303', 226.2, 25.6, 0)                   # 68k VBUS -> VBUS_SENSE
    blk.place('R304', 224.1, 25.6, 90)                  # 100k VBUS_SENSE -> GND
    blk.place('C302', 223.0, 25.6, 90)                  # 100n VBUS_SENSE filter
    blk.place('U305', 220.5, 25.75, 0, ref_text='silk') # Schmitt buffer: 2 = A (west), 4 = Y, 5 = VCC (east)
    blk.place('C303', 220.5, 23.6, 0)                   # 100n at U305 pin 5
    blk.place('U306', 221.3, 30.3, 180, ref_text='silk')   # supervisor: 3 = VDD west, 1/2 east
    blk.place('C304', 221.3, 32.85, 0)                  # 100n at U306
    blk.place('R305', 223.6, 27.6, 0)                   # VBUS_OK -> 10k -> HUB_RST_N
    blk.place('C305', 225.6, 27.6, 0)                   # HUB_RST_N 100n (row above the test pads kept free
                                                        # for their labels)
    # LEDs at the board edge south of J301 (HOST: configured, HS: upstream High-Speed), each with its 1 k
    # series resistor right above its anode (ruling B9: short LED lines).  HOST is the upper one so that the
    # two L4 trunks from the hub straps (SUSP_IND north of HS_IND at the hub) do not cross.
    blk.place('D311', LED_X, LED_Y[0], 0, ref_text='hide')
    blk.place('D310', LED_X, LED_Y[1], 0, ref_text='hide')
    blk.place('R321', LED_X + 0.5, LED_R_Y[0], 0)       # SUSP_IND -> 1k -> D311 (pad 2 over the anode)
    blk.place('R320', LED_X + 0.5, LED_R_Y[1], 0)       # HS_IND -> 1k -> D310
    # test pads (ruling S17), in a row along the zone's south edge, 2 mm from taller parts
    # order west -> east: HUB_RST_N next to the supervisor, VBUS_UP at the receptacle end (its 4-letter
    # label needs the free column under J301)
    for i, ref in enumerate(TP_ORDER):
        blk.place(ref, round(224.3 + 2.35 * i, 2), 32.6, 0, ref_text='hide')


def draw_root_escapes(blk):
    """Hand-drawn escapes of U301 (rulings B1 / B9).  The pins beside a USB90 pin (5, 29, 32: README 6.2
    'boxed in') leave their land from a point just inside its outer end and turn away from the pair at once,
    so the copper inside ESCAPE_U301 that is closer than 0.50 mm to the pair stays short ("build stats" bounds
    it to 1.5 mm per net; pins 5 and 29 are both on +3V3_HUB0).  North-west: X_OUT (32) straight up beside
    the crystal, X_IN (33), PLLFILT (34), RBIAS (35) and VDDA33 (36) in a parallel 45 degree fan under the
    crystal.  West: pin 5 south-west, pins 6..9 in a parallel fan to the straps.  South row: 45 degree fan."""
    pin = lambda n: blk.pad('U301', n)
    rail = '/USB/Root/+3V3_HUB0'

    def anchor(net, p):
        """0.04 mm of 0.20 mm track on the pad centre, inside the land: tells the router that the pin is
        connected (it adds an escape stub to a fine-pitch pad whose centre no track covers), without
        drawing copper along the land beside the pair (the escape itself starts at the land's outer end)."""
        blk.neck(net, [p.xy, p.out(0.04)])
    e = pin(32).y - pin(32).h / 2                       # outer end of the north lands
    ins = 0.06                                          # escapes start this far inside the land's outer end
    # ---- 29 -> C315 pad 1 (NE).  The 45 degree diagonal starts 0.06 west of the pin centre: 0.20 mm from
    # pin 28's land corner (Power clearance)
    p29 = pin(29)
    anchor(rail, p29)
    c = blk.pad('C315', 1)
    x29 = round(p29.x - 0.06, 3)
    d = c.y - e                                         # (negative) rise to the capacitor row
    blk.neck(rail, [(p29.x, e + ins), (x29, e), (x29 - d, c.y), c.xy])
    # ---- pin 28 leaves its land sideways (east), under pin 29's diagonal, towards R317
    p28 = pin(28)
    r = blk.pad('R317', 1)
    ys = e + 0.15
    blk.track('/USB/Root/SUSP_IND', [p28.xy, (p28.x, ys), (r.x - 0.60, ys), (r.x - 0.60 + (ys - r.y), r.y), r.xy],
              0.20)
    # ---- 32 (X_OUT): straight up at XO_X beside the crystal, into the X_OUT pad (top-right) from the east
    p32 = pin(32)
    yo = blk.pad('Y301', 3)
    yt = e - 0.10                                       # one 45 degree step to XO_X starts here
    xo = [(p32.x, e + ins), (p32.x, yt), (XO_X, yt - (p32.x - XO_X)), (XO_X, yo.y + 0.25), (XO_X - 0.25, yo.y),
          (yo.x + 0.30, yo.y)]
    blk.track('/USB/Root/X0_OUT', xo, 0.20)
    c320 = blk.pad('C320', 1)                           # load capacitor right above the X_OUT pad
    blk.track('/USB/Root/X0_OUT', [(c320.x, yo.y - yo.h / 2 + 0.10), c320.xy], 0.20)
    # ---- 33..35: straight up from the land ends east of C316, one 45 degree corner each, then west under
    # the crystal (outer pin = highest row, so nothing crosses); 36: straight up into C316 pad 1
    yx = blk.pad('Y301', 1)                             # X_IN (bottom-left)
    rows = {33: round(yx.y + yx.h / 2 + 0.30, 3)}       # X_IN 0.20 mm under the crystal's bottom pads
    rows[34] = round(rows[33] + 0.35, 3)                # PLLFILT
    rows[35] = round(rows[34] + 0.325, 3)               # RBIAS (0.15 mm wide), 0.24 mm above C316's pads
    cr = 0.25
    jog = {33: 0.12, 34: 0.0, 35: 0.0}                 # X_IN first steps 0.12 west (0.17 mm from X_OUT's leg)
    turn = {}
    for n in (33, 34, 35):
        p = pin(n)
        turn[n] = (round(p.x - jog[n] - cr, 3), rows[n])
    # X_IN: under the crystal's GND pad (bottom-right) into X_IN from below; load capacitor C319 west of it
    p33 = pin(33)
    x33 = round(p33.x - jog[33], 3)
    xin = [(p33.x, e + ins), (p33.x, e - 0.05), (x33, e - 0.05 - jog[33]), (x33, rows[33] + cr), turn[33],
           (yx.x + 0.55, rows[33]), (yx.x + 0.30, rows[33] - 0.25), (yx.x + 0.30, yx.y + 0.15)]
    blk.track('/USB/Root/X0_IN', xin, 0.20)
    c319 = blk.pad('C319', 1)                           # from the X_IN pad's upper-west part, 45 degrees up-west
    ce = c319.x + c319.w / 2 + 0.15                     # ... to 0.15 east of C319's pad, then into it
    rise = (yx.y - 0.30) - c319.y
    blk.track('/USB/Root/X0_IN', [(ce + rise, yx.y - 0.30), (ce, c319.y), c319.xy], 0.20)
    # PLLFILT: west, then up to C318
    p34, c318 = pin(34), blk.pad('C318', 1)
    k34 = rows[34] - c318.y
    xk = c318.x + c318.w / 2 + 0.15 + k34               # the rise ends 0.15 east of the pad (0.17 mm from X_IN)
    blk.track('/USB/Root/PLLFILT', [(p34.x, e + ins), (p34.x, rows[34] + cr), turn[34], (xk, rows[34]),
                                    (xk - k34, c318.y), c318.xy], 0.20)
    # RBIAS: west over C316, then 45 degrees down into R311 (0.15 mm)
    p35, r311 = pin(35), blk.pad('R311', 1)
    k35 = r311.y - rows[35]
    blk.track('/USB/Root/RBIAS', [(p35.x, e + ins), (p35.x, rows[35] + cr), turn[35], (RBIAS_DROP_X, rows[35]),
                                  (RBIAS_DROP_X - k35, r311.y), r311.xy], 0.15)
    # VDDA33 (pin 36): straight up into C316 pad 1 (ruling V13: 0.54 mm pad edge to pad edge); the rail comes
    # in from the west side of the land (0.20 mm neck, then 0.30 mm) from a plane via west of the corner,
    # 0.7 mm from HUBA_N (no B1 copper)
    p36, c316 = pin(36), blk.pad('C316', 1)
    blk.neck(rail, [p36.xy, (p36.x, c316.y)])
    yr = 23.5
    vr = (204.0, yr)
    blk.neck(rail, [(p36.x, yr), (p36.x - p36.w / 2 - 0.25, yr)])
    blk.track(rail, [(p36.x - p36.w / 2 - 0.25, yr), vr], 0.30)
    blk.via(rail, vr, power=True)
    g316 = blk.pad('C316', 2)                           # its GND pad: own via south-west of it
    blk.track(GND, [g316.xy, C316_GND_VIA], 0.25)
    blk.via(GND, C316_GND_VIA)
    # ---- 5 -> C311 pad 1: out of the land end, at once 45 degrees south-west (away from HUBB_P), west to C311
    p5 = pin(5)
    anchor(rail, p5)
    c = blk.pad('C311', 1)
    xw = p5.x - p5.w / 2                                # land outer end (west)
    k5 = c.y - p5.y
    blk.neck(rail, [(xw + ins + 0.02, p5.y), (xw - 0.10, p5.y), (xw - 0.10 - k5, c.y), c.xy])
    g = blk.pad('C311', 2)                              # its GND via, 0.40 mm from HUBB_P
    gv = (round(g.x - 0.70, 3), g.y)
    blk.track(GND, [g.xy, gv], 0.30)
    blk.via(GND, gv)
    # ---- 6..9 -> straps: parallel 45 degree fan from the land ends (0.354 mm pitch), then west to the pads
    for n, ref in zip((6, 7, 8, 9), ('R312', 'R313', 'R314', 'R315')):
        p = pin(n)
        q = blk.pad(ref, 2)
        k = q.y - p.y
        blk.track(p.net, [p.xy, (xw, p.y), (xw - k, q.y), q.xy], 0.20)
    # ---- 10, 12..17 -> south row: 45 degree fan, outer pins turn first (left group 10, 12, 13; right 15, 16, 17)
    ye = pin(10).y + pin(10).h / 2
    south = {10: ('C312', 1, 0.0), 12: ('R322', 1, 0.0), 13: ('R326', 2, 0.30), 14: ('C317', 1, 0.0),
             15: ('C313', 1, 0.60), 16: ('R323', 1, 0.30), 17: ('R327', 2, 0.0)}
    for n, (ref, pn, d0) in south.items():
        p, q = pin(n), blk.pad(ref, pn)
        lat = q.x - p.x
        pts = [p.xy, (p.x, ye + d0), (q.x, ye + d0 + abs(lat)), q.xy]
        if n in (10, 15):
            blk.neck(rail, pts)
        else:
            blk.track(p.net, pts, 0.20)
    return {'turns': {str(k): v for k, v in turn.items()}}


HUBA_W = 200.9                # HUBA runs north along the west edge of the zone here ...
HUBA_JOG_Y = 13.0             # ... up to here, then one 45 degree jog east onto HUBA_X and on to the port


HUBA_BUMP_Y = (14.0, 17.0)    # where HUBA's length-compensation bump goes (north of the NW part column)
HUBB_BUMP_Y = (36.5, 39.5)    # where HUBB's goes (in the corridor stub, nothing beside it)


def _bump_in(line, extra, span, side):
    """Insert 45 degree compensation bumps adding ``extra`` mm into the vertical segment of ``line`` that
    contains the y range ``span``; ``side`` +1 bulges east, -1 west."""
    y0, y1 = span
    for i, (a, b) in enumerate(zip(line, line[1:])):
        if abs(a[0] - b[0]) < 1e-9 and min(a[1], b[1]) <= min(y0, y1) and max(a[1], b[1]) >= max(y0, y1):
            ya, yb = (y0, y1) if b[1] > a[1] else (y1, y0)        # in the segment's direction
            return line[:i + 1] + ug.bumped([(a[0], ya), (a[0], yb)], extra, side) + line[i + 1:]
    raise ValueError(f'no vertical segment holds y {span}')


def _pair(blk, net_p, net_n, pad_p, pad_n, centre, bump_span, bump_side):
    """USB90 pair from two 0.5 mm pitch lands along a centre line (D+ on the left of travel, as these lands
    leave it), full-width entry into the lands (pair pitch 0.48 mm: each line runs straight into its land up
    to the land centre), mitred 45 degree corners, and ONE place for the length compensation (``bump_span``,
    on the shorter line, bulging to ``bump_side``).  Returns a report with both lengths and the skew."""
    lp_, ln_ = ug.pair_lines(centre, 'L')
    lp_ = [(pad_p.x, lp_[0][1])] + lp_
    ln_ = [(pad_n.x, ln_[0][1])] + ln_
    extra = ug.polylen(lp_) - ug.polylen(ln_)
    if extra > 0:
        ln_ = _bump_in(ln_, extra, bump_span, bump_side)
    elif extra < 0:
        lp_ = _bump_in(lp_, -extra, bump_span, bump_side)
    lp, ln = ug.draw_line(blk, net_p, lp_), ug.draw_line(blk, net_n, ln_)
    rep = {'kind': 'usb_pair', 'net_p': blk.net(net_p), 'net_n': blk.net(net_n), 'length_p': round(lp, 4),
           'length_n': round(ln, 4), 'skew': round(abs(lp - ln), 4), 'compensated': round(abs(extra), 4)}
    blk.reports.append(rep)
    return rep


def draw_hub_pairs(blk):
    """HUBA (pins 2/1) and HUBB (pins 4/3) out of U301's west side.  Second round: no jogs at the hub (pin 5
    turns away from HUBB instead), HUBA_P / HUBB_N 0.24 mm apart; HUBA turns north at once along the west
    edge (HUBA_W) and jogs onto HUBA_X just before its port, HUBB turns south down the corridor at HUBB_X.
    One 45 degree bump per pair makes P and N equal, in free space.  Both end at the published ports, where
    blocks/usb_leaves.py continues."""
    pa_p, pa_n = blk.pad('U301', 2), blk.pad('U301', 1)
    pb_p, pb_n = blk.pad('U301', 4), blk.pad('U301', 3)
    xe = pa_p.x - pa_p.w / 2                            # land outer end (west)
    ya = (pa_p.y + pa_n.y) / 2
    yb = (pb_p.y + pb_n.y) / 2
    jx = HUBA_X - HUBA_W
    ca = [(xe - 0.135, ya), (HUBA_W + 0.60, ya), (HUBA_W, ya - 0.60), (HUBA_W, HUBA_JOG_Y),
          (HUBA_X, HUBA_JOG_Y - jx), (HUBA_X, HUBA_PORT_Y)]
    cb = [(xe - 0.135, yb), (HUBB_X + 0.60, yb), (HUBB_X, yb + 0.60), (HUBB_X, HUBB_PORT_Y)]
    ra = _pair(blk, HUBA_P, HUBA_N, pa_p, pa_n, ca, HUBA_BUMP_Y, +1)     # N (east line) is the shorter
    rb = _pair(blk, HUBB_P, HUBB_N, pb_p, pb_n, cb, HUBB_BUMP_Y, +1)     # P (east line) is the shorter
    return {'huba': ra, 'hubb': rb}


# ---------------------------------------------------------------------------- silkscreen, ports
def set_ref(blk, ref, x, y, rot=0, size=1.0):
    """Move a part's silkscreen reference to a free spot (local mm), readable, JLC minimum size."""
    import pcbnew
    from octopcb.pcb import FROM_MM, V
    fp = blk.board.fp(blk.ref(ref))
    f = fp.Reference()
    f.SetLayer(pcbnew.F_SilkS)
    f.SetVisible(True)
    f.SetTextSize(pcbnew.VECTOR2I(FROM_MM(size), FROM_MM(size)))
    f.SetTextThickness(FROM_MM(0.15))
    f.SetPosition(V(*blk.to_board((x, y))))
    f.SetTextAngleDegrees(blk.tf.angle(rot) % 180)
    f.SetKeepUpright(True)


def silk_root(blk):
    set_ref(blk, 'J301', 237.4, 14.3)
    set_ref(blk, 'U304', 229.3, 15.6)
    set_ref(blk, 'L301', 218.1, 18.7)
    set_ref(blk, 'U301', 208.3, 30.75)                  # between the package and the south row
    set_ref(blk, 'Y301', 204.6, round(17.0 - XTAL_SHIFT, 3))   # north-west of the crystal, clear of C320
    set_ref(blk, 'U305', 220.5, 22.55)                 # above the part (C303 between)
    set_ref(blk, 'U306', 220.7, 27.8)                   # above the part (0.25 mm from U305's outline, V11)
    # LEDs: function labels east of the parts, reading upwards (polarity: the footprint's cathode bar)
    blk.text('HOST', 239.0, LED_Y[0] - 0.25, size=1.0, rot=90, justify='center')   # 0.8 mm apart
    blk.text('HS', 239.0, LED_Y[1] + 0.35, size=1.0, rot=90, justify='center')
    # test pads of ruling S17: net labels above the pads, reading upwards from the pad
    for i, ref in enumerate(TP_ORDER):
        blk.text(TP_LABEL[ref], 224.3 + 2.35 * i, 31.40, size=1.0, rot=90, justify='left')


LEAF_A_X = 200.6                    # LEAFA_EN runs north on L4 here (under the HUBA / HUBB trunks, L2 between)
LEAF_A_TP_Y = 29.9                  # L4: the TP304 branch of LEAFA_EN, under U301's south pins
LEAF_B_Y = 30.3                     # L4: LEAFB_EN from R325 west, between U301's south pins and the south row
LEAF_B_EDGE_Y = 33.55               # L4: LEAFB_EN from TP305 to R325 along the zone's south edge
LEAF_B_X = 203.25                   # L4: LEAFB_EN turns south here, between the strap column and R324
SUSP_Y, HS_Y = 22.45, 24.05         # L4 trunks of SUSP_IND / HS_IND from the hub straps to the LED resistors


def draw_trunks(blk):
    """Slow lines drawn by hand on L4 (ruling B9: no long router-drawn diagonals).  Topology: R324 (LEAFA_EN)
    sits west of R325 (LEAFB_EN) in the south row, TP304 west of TP305, but LEAFA_EN leaves north-west and
    LEAFB_EN south-west (corridor stub).  So:
      * LEAFB_EN: TP305 -> along the south edge (east of the south row, whose GND vias need the edge strip) ->
        R325 -> north, then west between U301's south pins and the south row -> south between the strap
        column and R324 -> down the corridor stub -> port LEAFB_EN (202.3, 44), dir S;
      * LEAFA_EN: R324 pad 2 -> L1 hop west over LEAFB_EN -> via -> north along the zone's west edge ->
        port LEAFA_EN (200, 12), dir W; TP304 joins it along a line north of LEAFB_EN;
      * SUSP_IND (R317) -> R321 and HS_IND (R319) -> R320, the LED series resistors at the LEDs;
      * the LED lines themselves: 1.45 / 1.3 mm on L1 from the resistor to the anode."""
    vias = {}

    def via(net, pt):
        blk.via(net, pt)
        vias.setdefault(net, []).append(pt)
    A, B = '/USB/LEAFA_EN', '/USB/LEAFB_EN'
    pa, pb = blk.port('LEAFA_EN'), blk.port('LEAFB_EN')         # (x, y)
    tpa, tpb = blk.pad('TP304', 1), blk.pad('TP305', 1)
    ra, rb = blk.pad('R324', 2), blk.pad('R325', 2)
    # LEAFA_EN
    a1 = (round(ra.x - 1.35, 3), round(ra.y, 2))         # west of LEAFB_EN's turn
    blk.track(A, [(ra.x - 0.15, a1[1]), a1], 0.20)
    via(A, a1)
    blk.track(A, [a1, (LEAF_A_X, a1[1] - (a1[0] - LEAF_A_X)), (LEAF_A_X, pa[1] + (LEAF_A_X - pa[0])), pa], 0.20,
              layer='B.Cu')
    va = (round(tpa.x - 0.90, 3), tpa.y)                # beside the test pad (not in it)
    blk.track(A, [tpa.xy, va], 0.25)
    via(A, va)
    blk.track(A, [va, (va[0] - (va[1] - LEAF_A_TP_Y), LEAF_A_TP_Y), (LEAF_A_X + 0.40, LEAF_A_TP_Y),
                  (LEAF_A_X, LEAF_A_TP_Y - 0.40)], 0.20, layer='B.Cu')
    # LEAFB_EN
    vb = (round(tpb.x - 0.90, 3), tpb.y)
    blk.track(B, [tpb.xy, vb], 0.25)
    via(B, vb)
    b1 = (round(rb.x + 0.70, 3), round(rb.y, 2))         # east of R325 pad 2
    blk.track(B, [(rb.x + 0.15, b1[1]), b1], 0.20)
    via(B, b1)
    d = LEAF_B_EDGE_Y - b1[1]
    blk.track(B, [vb, (vb[0] - (LEAF_B_EDGE_Y - vb[1]), LEAF_B_EDGE_Y), (b1[0] + d, LEAF_B_EDGE_Y), b1,
                  (b1[0], LEAF_B_Y + 0.35), (b1[0] - 0.35, LEAF_B_Y), (LEAF_B_X + 0.35, LEAF_B_Y),
                  (LEAF_B_X, LEAF_B_Y + 0.35), (LEAF_B_X, STUB_Y - 10.0),
                  (LEAFB_EN_RUN_X, STUB_Y - 10.0 + (LEAF_B_X - LEAFB_EN_RUN_X)),
                  (LEAFB_EN_RUN_X, LEAFB_EN_HOP[1] - 0.30), (LEAFB_EN_RUN_X + 0.30, LEAFB_EN_HOP[1]), LEAFB_EN_HOP],
              0.20, layer='B.Cu')
    # integrator change (docs/layout/BOARD.md): the last 2.7 mm on L1, east of HUBB, so that the VMID_A tie
    # (L4, y 42.0-45.5) can cross the corridor; the leaf B block continues on L1 from the port
    via(B, LEAFB_EN_HOP)
    blk.track(B, [LEAFB_EN_HOP, pb], 0.20)
    # strap / LED lines
    S, H = '/USB/Root/SUSP_IND', '/USB/Root/HS_IND'
    r317, r319 = blk.pad('R317', 1), blk.pad('R319', 1)
    r321, r320 = blk.pad('R321', 1), blk.pad('R320', 1)
    s1 = (round(r317.x + 0.51, 3), SUSP_Y)
    blk.track(S, [r317.xy, (r317.x, SUSP_Y + 0.51), s1], 0.20)
    h1 = (round(r319.x + 0.48, 3), HS_Y)
    blk.track(H, [r319.xy, (r319.x, HS_Y + 0.48), h1], 0.20)
    s2 = (round(r321.x - 0.67, 3), r321.y)
    h2 = (round(r320.x - 0.67, 3), r320.y)
    for net, a, b in ((S, s1, s2), (H, h1, h2)):
        via(net, a)
        via(net, b)
    blk.track(S, [s2, r321.xy], 0.20)
    blk.track(H, [h2, r320.xy], 0.20)
    xs = s2[0] - 2.75 - (s2[1] - SUSP_Y)                # SUSP diagonal ends 2.75 west of its LED via
    xh = h2[0] - 0.50 - (h2[1] - HS_Y)                  # HS diagonal ends 0.50 west of its LED via
    blk.track(S, [s1, (xs, SUSP_Y), (s2[0] - 2.75, s2[1]), s2], 0.20, layer='B.Cu')
    blk.track(H, [h1, (xh, HS_Y), (h2[0] - 0.50, h2[1]), h2], 0.20, layer='B.Cu')
    for led, res in (('D311', 'R321'), ('D310', 'R320')):
        a, r2 = blk.pad(led, 2), blk.pad(res, 2)
        blk.track(blk.pad(led, 2).net, [r2.xy, (r2.x, a.y - 0.10)], 0.20)
    return {k: [list(v) for v in vs] for k, vs in vias.items()}


def draw_v3_port(blk):
    """+3V3 entry for the integrator (task: 'one +3V3 port at the corridor/power border, about board
    (204, 40)'): two 0.60 / 0.30 vias into the L3 +3V3 plane of the corridor and a 0.50 mm L1 stub to the
    zone border.  The hubs and U305 / U306 take +3V3 from that plane through their own vias."""
    x, y = V3_PORT
    blk.via(V3, x - 0.70, y - 0.45, power=True)
    blk.via(V3, x - 0.70, y + 0.45, power=True)
    blk.track(V3, [(x - 0.70, y - 0.45), (x - 0.70, y + 0.45)], 0.50)
    blk.track(V3, [(x - 0.70, y), (x, y)], 0.50)


# nets drawn completely by hand (the router would only add escape stubs to their fine-pitch pins)
HAND_NETS = ['/USB/Root/X0_OUT', '/USB/Root/X0_IN', '/USB/Root/PLLFILT', '/USB/Root/RBIAS', '/USB/Root/SUSP_IND',
             '/USB/LEAFA_EN', '/USB/LEAFB_EN', '/USB/Root/LED_HOST_A', '/USB/Root/LED_HS_A']


def build(blk, route=True):
    rep = {}
    place_root(blk)
    place_root_support(blk)
    blk.ep_vias('U301')
    rep['upstream'] = draw_upstream(blk)
    rep['escapes'] = draw_root_escapes(blk)
    # HUBA / HUBB to their ports; the P/N twist of each hub-to-hub link (B3) is blocks/usb_leaves.py's
    rep['hub_pairs'] = draw_hub_pairs(blk)
    rep['trunks'] = draw_trunks(blk)
    draw_v3_port(blk)
    silk_root(blk)
    if route:
        rr = blk.router(region=geom.rect(200.2, 12.0, 239.6, 33.97), layers=('F.Cu', 'B.Cu'), passes=2)
        rep['router_root'] = rr.route(exclude=[HUBA_P, HUBA_N, HUBB_P, HUBB_N] + HAND_NETS)
    return rep
