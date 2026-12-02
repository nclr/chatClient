"""USB block (docs/ARCHITECTURE.md 7.1 zones 'USB strip A', 'USB strip B', 'USB root', 'USB corridor';
rulings U1-U6, S11-S14, S17, S20, M2, L2-L5).

Frame: the block is instantiated once at the board origin, unrotated: LOCAL = BOARD coordinates (mm,
y down).  Every position below derives from a handful of anchors (J301, the three hubs, the lane
heights of the strips); parts are placed relative to their pins.

Signal path (design/sheets/usb.py, docs/footprints/usb.md):
  J301 USB-C (right edge) -> U304 USBLC6 (pass-through) -> L301 ACM2012 choke -> twist -> U301 root hub
  U301 port 1 -> HUBA (twist) -> U302 leaf A (top-left of the root zone) -> USB_T1..T4 along strip A
  U301 port 2 -> HUBB (twist) down the corridor x 200-204 -> U303 leaf B (east end of strip B)
                 -> USB_T5..T8 along strip B (see the bank-order deviation in docs/layout/usb.md)

Helper modules (same directory, prefix usb_): usb_geo.py (pair chirality, the P/N twist, hub pin
geometry), usb_check.py (measurements DRC does not make, silk/fab renders).
"""
import importlib.util
import math
from pathlib import Path

from octopcb import geom

_spec = importlib.util.spec_from_file_location('usb_geo', Path(__file__).with_name('usb_geo.py'))
ug = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ug)

NAME = 'usb'

# ---------------------------------------------------------------------------- region (ARCHITECTURE 7.1)
# strip A x 40-200 / y 0-13, root x 200-240 / y 0-34, corridor x 200-204 / y 34-105, strip B x 40-200 /
# y 92-105, as ONE polygon; plus a tab beyond x = 240 for the part of the J301 body that overhangs the
# board edge by design (docs/footprints/usb.md 5.2: mouth 0.49 mm beyond the edge, courtyard 0.79 mm)
J301_TAB = (15.5, 26.5)
REGION = [(40.0, 0.0), (240.0, 0.0), (240.0, J301_TAB[0]), (241.0, J301_TAB[0]), (241.0, J301_TAB[1]),
          (240.0, J301_TAB[1]), (240.0, 34.0), (204.0, 34.0), (204.0, 105.0), (40.0, 105.0), (40.0, 92.0),
          (200.0, 92.0), (200.0, 13.0), (40.0, 13.0)]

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
PORTS = [
    dict(name='+3V3', net=V3, x=V3_PORT[0], y=V3_PORT[1], layer='F.Cu', dir='E'),
    dict(name='+3V3_PLANE', net=V3, x=202.0, y=60.0, layer='In2.Cu', dir='C'),
    dict(name='GND', net=GND, x=210.0, y=10.0, layer='In1.Cu', dir='C'),
    # open ends of this build (internal to the usb block; see docs/layout/usb.md 'not laid out')
    dict(name='HUBA_P', net=HUBA_P, x=HUBA_X_P, y=HUBA_PORT_Y, layer='F.Cu', dir='N'),
    dict(name='HUBA_N', net=HUBA_N, x=HUBA_X_N, y=HUBA_PORT_Y, layer='F.Cu', dir='N'),
    dict(name='HUBB_P', net=HUBB_P, x=HUBB_X_P, y=HUBB_PORT_Y, layer='F.Cu', dir='S'),
    dict(name='HUBB_N', net=HUBB_N, x=HUBB_X_N, y=HUBB_PORT_Y, layer='F.Cu', dir='S'),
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
    """J301 -> U304 -> twist -> L301 -> twist -> U301 pins 31 / 30 (see the module docstring)."""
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
    blk.track('/USB/ESD_VCLAMP', [p5.xy, c1_.xy], 0.30)
    gv = (round(c2_.x - c2_.w / 2 - 0.15 - 0.225 - 0.03, 2), yc)
    blk.via(GND, gv)
    blk.track(GND, [c2_.xy, gv], 0.30)
    # ---- rows on past C306 and its via, converge (mirrored jogs) to the pair
    xw = gv[0] - 0.30                                   # rows end here
    lp += ug.draw_line(blk, CONN_P, [(u4.x, u4.y), (xw, u4.y), (xw - s, yc - h), (xw - s - 0.10, yc - h)])
    ln += ug.draw_line(blk, CONN_N, [(u6.x, u6.y), (xw, u6.y), (xw - s, yc + h), (xw - s - 0.10, yc + h)])
    # ---- twist 1 on USB_CONN (D+ from the right to the left of travel, as L301 needs), then L301
    c1, c2 = blk.pad('L301', 1), blk.pad('L301', 2)     # CONN side (east): P south (1), N north (2)
    a4, a3 = blk.pad('L301', 4), blk.pad('L301', 3)     # UP side (west): P south (4), N north (3)
    j = c1.y - (yc + h)                                 # jog into the 0.8 mm pitch choke pads
    ce = c1.x + c1.w / 2
    t_end_needed = ce - 0.08 + j                        # where the pair must be after twist 1
    t1 = (xw - s - 0.10, yc)
    g1 = ug.twist_geometry(t1, (-1.0, 0.0), p_left=False)
    if g1['end'][0] < t_end_needed - 1e-6:
        raise ValueError(f'twist 1 ends at {g1["end"][0]:.3f}, L301 needs the pair at {t_end_needed:.3f}: move L301 west')
    # lengths of the CONN pair outside the twist: up to here, plus the run to the choke pads
    tail = g1['end'][0] - t_end_needed
    lp_tail = tail + j * math.sqrt(2) + 0.08 + (c1.x - (ce - 0.08)) * 0
    ln_tail = lp_tail
    end1, rep['twist_conn'] = ug.draw_twist(blk, CONN_P, CONN_N, t1, (-1.0, 0.0), p_left=False,
                                            extra_p=(lp + lp_tail) - (ln + ln_tail))
    ug.draw_line(blk, CONN_P, [(end1[0], yc + h), (t_end_needed, yc + h), (ce - 0.08, c1.y), (c1.x, c1.y)])
    ug.draw_line(blk, CONN_N, [(end1[0], yc - h), (t_end_needed, yc - h), (ce - 0.08, c2.y), (c2.x, c2.y)])
    # ---- L301 UP pads -> twist 2 (D+ from the left to the right) -> corner -> U301 pins 31 (P) / 30 (N)
    we = a4.x - a4.w / 2
    lp = ug.draw_line(blk, UP_P, [(a4.x, a4.y), (we + 0.08, a4.y), (we + 0.08 - j, yc + h), (we - 0.10, yc + h)])
    ln = ug.draw_line(blk, UP_N, [(a3.x, a3.y), (we + 0.08, a3.y), (we + 0.08 - j, yc - h), (we - 0.10, yc - h)])
    t2 = (we - 0.10, yc)
    p31, p30 = blk.pad('U301', 31), blk.pad('U301', 30)
    xc = (p31.x + p30.x) / 2
    yend = p31.y - p31.h / 2 - 0.15
    xs = xc + 0.60 + 0.30                               # corner starts here; the twist must end east of it
    corner = [(xs, yc), (xc + 0.60, yc), (xc, yc + 0.60), (xc, yend)]
    cp, cn = ug.pair_lines(corner, 'R')                 # after twist 2 D+ is on the right of travel
    cp = cp + [(p31.x, p31.y)]                          # full-width entry into the 0.5 mm pitch lands
    cn = cn + [(p30.x, p30.y)]
    lp += ug.polylen(cp)
    ln += ug.polylen(cn)
    g2 = ug.twist_geometry(t2, (-1.0, 0.0), p_left=True, extra_x=lp - ln)
    if g2['end'][0] < xs + 0.05:
        raise ValueError(f'twist 2 ends at {g2["end"][0]:.3f}: U301 must move west (corner starts at {xs:.3f})')
    end2, rep['twist_up'] = ug.draw_twist(blk, UP_P, UP_N, t2, (-1.0, 0.0), p_left=True, extra_p=lp - ln)
    # straight joins twist end -> corner (equal on both lines)
    blk.track(UP_P, [(end2[0], yc - h), cp[0]])
    blk.track(UP_N, [(end2[0], yc + h), cn[0]])
    blk.track(UP_P, cp)
    blk.track(UP_N, cn)
    # ---- CC1 / CC2: out of the land corner away from the pair, to a via (the 0.5 mm neighbours of the
    # pair lands cannot run beside it on L1, rule 'USB90 to other nets')
    cc = {}
    a5, b5 = jp['A5'], jp['B5']
    y0 = a5.y + 0.12                                    # CC1: out of the land's south corner (0.5 from B7's link)
    v = (round(rx - 0.70, 2), round(y0 + 0.40, 2))
    r1 = blk.pad('R301', 1)                             # CC1 stays on L1: on to R301 pad 1 (no via)
    blk.track('/USB/CC1', [(rx + 0.05, y0), (rx - 0.30, y0), v], 0.15)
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
def place_root_support(blk):
    cx, cy = U301_AT
    P = lambda dx, dy: (round(cx + dx, 3), round(cy + dy, 3))
    # north-west fan: pins 34 / 35 / 36 to a row of parts 1.1 mm apart, crystal above pins 32 / 33
    blk.place('C318', *P(-2.5, -6.5), 90)               # PLLFILT  (pin 34), pad 1 down
    blk.place('R311', *P(-3.6, -6.5), 90)               # RBIAS    (pin 35)
    blk.place('C316', *P(-4.7, -6.5), 90)               # VDDA33   (pin 36)
    blk.place('Y301', *P(-0.3, -9.3), 0, ref_text='silk')   # X_IN bottom-left, X_OUT top-right
    blk.place('C319', *P(-3.4, -8.5), 180)              # X0_IN load, pad 1 east
    blk.place('C320', *P(2.85, -10.15), 0)               # X0_OUT load, pad 1 west
    # north-east pocket under the upstream pair: pin 29 decoupling, pin 28 (SUSP_IND) strap + LED resistor
    blk.place('C315', *P(2.9, -4.05), 0)                # VDDA33 (pin 29), pad 1 west
    blk.place('R317', *P(5.0, -3.3), 0)                 # SUSP_IND 47k to GND (strap NON_REM0 = 0)
    blk.place('R321', *P(5.0, -4.4), 0)                 # SUSP_IND -> 1k -> D311
    # east side: pin 23 decoupling at the pin; straps of pins 22 / 24 / 25 in a second column
    blk.place('C314', *P(4.5, 0.15), 0)                 # VDD33 (pin 23), pad 1 west
    blk.place('R318', *P(6.9, -0.6), 0)                 # CFG_SEL0 10k to GND (pin 24)
    blk.place('R319', *P(6.9, -1.7), 0)                 # HS_IND 47k to GND (pin 25)
    blk.place('R320', *P(9.0, -1.7), 0)                 # HS_IND -> 1k -> D310
    blk.place('R316', *P(6.9, 1.3), 0)                  # NON_REM1 47k to the rail (pin 22)
    # south side: fan to a row of parts 1.1 mm apart (pin order kept)
    row = [('C312', 10, 270), ('R322', 12, 270), ('R326', 13, 90), ('C317', 14, 270), ('C313', 15, 270),
           ('R323', 16, 270), ('R327', 17, 90)]
    x0 = cx - 3.3
    for i, (ref, pin, rot) in enumerate(row):
        blk.place(ref, round(x0 + 1.1 * i, 3), round(cy + 5.95, 3), rot)
    blk.place('R324', *P(-4.4, 5.95), 270)              # LEAFA_PWR -> 22k -> LEAFA_EN, pad 1 up
    blk.place('R325', *P(4.4, 5.95), 270)               # LEAFB_PWR -> 22k -> LEAFB_EN, pad 1 up
    # west side: pin 5 decoupling and the four port-disable straps (pins 6..9), one column; the hand-drawn
    # fan (draw_root_escapes) brings pins 6..9 down to lanes 1.1 mm apart
    blk.place('C311', round(WEST_COL, 3), round(cy, 3), 180)                     # VDDA33 (pin 5), pad 1 east
    for i, ref in enumerate(('R312', 'R313', 'R314', 'R315')):
        blk.place(ref, round(WEST_COL, 3), round(cy + 1.05 + 1.1 * i, 3), 0)   # pad 2 (PRT_DIS) east
    # rail: bead from +3V3 and the bulk capacitor
    blk.place('FB301', *P(9.0, 2.6), 0)                 # pad 1 +3V3 west, pad 2 rail east
    blk.place('C310', *P(9.0, 4.4), 0)                  # 10 uF, pad 1 rail
    place_root_misc(blk)


TP_ORDER = ('TP303', 'TP302', 'TP304', 'TP305', 'TP301')
TP_LABEL = {'TP301': 'VBUS', 'TP302': 'VOK', 'TP303': 'RST', 'TP304': 'ENA', 'TP305': 'ENB'}


def place_root_misc(blk):
    """Receptacle neighbours (CC, VBUS), the VBUS sense / reset chain, LEDs and test pads."""
    jx = J301_AT[0] - 3.70 - 0.54                       # rear end of the J301 lands
    # CC pull-downs and TVS at the CC vias (behind the land row)
    blk.place('R302', round(jx - 2.9, 2), 17.25, 180)   # CC2 5k1, pad 1 (CC2) east
    blk.place('D302', round(jx - 4.75, 2), 17.25, 180)   # CC2 TVS
    blk.place('R301', round(jx - 2.9, 2), 23.55, 180)   # CC1 5k1
    blk.place('D301', round(jx - 4.75, 2), 23.55, 180)   # CC1 TVS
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
    # LEDs at the board edge south of J301 (HS: upstream High-Speed, HOST: configured)
    blk.place('D310', 236.5, 28.6, 0, ref_text='hide')
    blk.place('D311', 236.5, 31.4, 0, ref_text='hide')
    # test pads (ruling S17), in a row along the zone's south edge, 2 mm from taller parts
    # order west -> east: HUB_RST_N next to the supervisor, VBUS_UP at the receptacle end (its 4-letter
    # label needs the free column under J301)
    for i, ref in enumerate(TP_ORDER):
        blk.place(ref, round(224.3 + 2.35 * i, 2), 32.6, 0, ref_text='hide')


def draw_root_escapes(blk):
    """Hand-drawn escapes of the U301 pins that sit next to a USB90 pin (README 6.2 'boxed in'):
    29 (VDDA33) and 28 (SUSP_IND) north-east, 32..36 north-west in a 45 degree fan, 5 (VDDA33) west.
    Each one turns away from the pair as soon as the land ends, so the part closer than 0.50 mm to the
    pair track outside the courtyard is as short as the geometry allows (listed in docs/layout/usb.md)."""
    pin = lambda n: blk.pad('U301', n)
    rail = '/USB/Root/+3V3_HUB0'
    # 29 -> C315 pad 1, 28 -> R317 pad 1 (both NE)
    p29, p28 = pin(29), pin(28)
    e29 = p29.y - p29.h / 2
    c = blk.pad('C315', 1)
    x29 = p29.x - 0.06                                  # 0.20 mm from pin 28's land corner (Power clearance)
    blk.neck(rail, [p29.xy, (x29, e29), (c.x - 0.25, e29 - (c.x - 0.25 - x29)), c.xy])
    # pin 28 leaves its land sideways (east), under pin 29's diagonal, towards R317
    r = blk.pad('R317', 1)
    ys = e29 + 0.15
    blk.track('/USB/Root/SUSP_IND', [p28.xy, (p28.x, ys), (r.x - 0.60, ys), (r.x - 0.60 + (ys - r.y), r.y), r.xy], 0.20)
    # 32..36: 45 degree fan to verticals 1.1 mm apart
    e = pin(32).y - pin(32).h / 2
    verts = {}
    for k, n in enumerate((32, 33, 34, 35, 36)):
        p = pin(n)
        t = 0.30 + 0.60 * k                             # diagonal run of pin n (starts at the land end)
        verts[n] = (round(p.x - t, 3), round(e - t, 3))
    net = {32: '/USB/Root/X0_OUT', 33: '/USB/Root/X0_IN', 34: '/USB/Root/PLLFILT', 35: '/USB/Root/RBIAS', 36: rail}
    yx = blk.pad('Y301', 1)                             # crystal X_IN (bottom-left)
    yo = blk.pad('Y301', 3)                             # crystal X_OUT (top-right)
    ends = {34: blk.pad('C318', 1), 35: blk.pad('R311', 1), 36: blk.pad('C316', 1)}
    for n in (32, 33, 34, 35, 36):
        p = pin(n)
        v = verts[n]
        off = -0.10 if n == 36 else 0.0                 # VDDA33 (Power, 0.20 clearance) leaves its land 0.1 west
        pts = [p.xy, (p.x + off, e), (v[0], v[1] - off)]
        v = pts[-1]
        if n == 32:                                     # up between the crystal's pad columns, into X_OUT
            pts += [(v[0], yo.y + 0.30), (v[0] + 0.30, yo.y), yo.xy]
        elif n == 33:
            pts += [(v[0], yx.y)]
        else:
            pts += [(v[0], ends[n].y)]
        if n == 36:
            # 0.20 neck while it runs beside the RBIAS diagonal; full 0.30 once past RBIAS's corner
            # (ruling L2: <= 3 mm of narrow Power track per pin)
            a = 1.874
            sp = (round(p.x + off - a, 3), round(e - a, 3))
            blk.neck(net[n], pts[:2] + [sp])
            blk.track(net[n], [sp] + pts[2:], 0.30)
        else:                                           # RBIAS 0.15 mm: 0.2 mm from the VDDA33 land beside it
            blk.track(net[n], pts, 0.15 if n == 35 else 0.20)
    # 5 -> C311 pad 1 (west), straight
    p5 = pin(5)
    c = blk.pad('C311', 1)
    blk.neck(rail, [p5.xy, (c.x, p5.y)])
    # 6..9 -> straps: 45 degree fan down to lanes 1.1 mm apart; the outermost pin turns first
    xw = p5.x - p5.w / 2
    for k, n in enumerate((6, 7, 8, 9)):
        p = pin(n)
        r = blk.pad(('R312', 'R313', 'R314', 'R315')[k], 2)
        lat = r.y - p.y
        xs = xw - 0.30 * (3 - k)
        blk.track(blk.pad('U301', n).net, [p.xy, (xs, p.y), (xs - lat, r.y), r.xy], 0.20)
    # 10, 12..17 -> south row: 45 degree fan, outer pins turn first (left group 10, 12, 13; right 15, 16, 17)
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
    return verts


def draw_hub_pairs(blk):
    """HUBA (pins 2/1) and HUBB (pins 4/3) out of U301's west side, as toolkit diff pairs (full-width
    entry into the 0.5 mm lands, skew compensation by 45 degree bumps).  HUBA jogs 0.85 mm north at
    once, HUBB 0.49 mm north 0.35 mm later (both clear of each other's mitres), then HUBA goes north at
    HUBA_X, HUBB south down the corridor at HUBB_X.  Open ends: see PORTS."""
    pa_p, pa_n = blk.pad('U301', 2), blk.pad('U301', 1)
    pb_p, pb_n = blk.pad('U301', 4), blk.pad('U301', 3)
    xe = pa_p.x - pa_p.w / 2                            # land outer end (west)
    ya = (pa_p.y + pa_n.y) / 2
    yb = (pb_p.y + pb_n.y) / 2
    x1, x2 = xe - 0.20, xe - 0.50
    ja, jb = 0.85, 0.49
    ya2, yb2 = ya - ja, yb - jb
    ca = [(xe - 0.135, ya), (x1, ya), (x1 - ja, ya2), (HUBA_X + 0.60, ya2), (HUBA_X, ya2 - 0.60), (HUBA_X, HUBA_PORT_Y)]
    cb = [(xe - 0.135, yb), (x2, yb), (x2 - jb, yb2), (HUBB_X + 0.60, yb2), (HUBB_X, yb2 + 0.60), (HUBB_X, HUBB_PORT_Y)]
    ra = blk.diffpair(HUBA_P, HUBA_N, ca, start=(pa_p, pa_n))
    rb = blk.diffpair(HUBB_P, HUBB_N, cb, start=(pb_p, pb_n))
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
    set_ref(blk, 'Y301', 208.0, 13.7)
    set_ref(blk, 'U305', 220.5, 22.55)                 # above the part (C303 between)
    set_ref(blk, 'U306', 220.7, 27.7)                   # above the part
    # LEDs: function labels east of the parts, reading upwards (polarity: the footprint's cathode bar)
    blk.text('HS', 239.0, 29.2, size=1.0, rot=90, justify='left')
    blk.text('HOST', 239.0, 33.4, size=1.0, rot=90, justify='left')
    # test pads of ruling S17: net labels above the pads, reading upwards from the pad
    for i, ref in enumerate(TP_ORDER):
        blk.text(TP_LABEL[ref], 224.3 + 2.35 * i, 31.40, size=1.0, rot=90, justify='left')


def draw_v3_port(blk):
    """+3V3 entry for the integrator (task: 'one +3V3 port at the corridor/power border, about board
    (204, 40)'): two 0.60 / 0.30 vias into the L3 +3V3 plane of the corridor and a 0.50 mm L1 stub to the
    zone border.  The hubs and U305 / U306 take +3V3 from that plane through their own vias."""
    x, y = V3_PORT
    blk.via(V3, x - 0.70, y - 0.45, power=True)
    blk.via(V3, x - 0.70, y + 0.45, power=True)
    blk.track(V3, [(x - 0.70, y - 0.45), (x - 0.70, y + 0.45)], 0.50)
    blk.track(V3, [(x - 0.70, y), (x, y)], 0.50)


def build(blk, route=True):
    rep = {}
    place_root(blk)
    place_root_support(blk)
    blk.ep_vias('U301')
    rep['upstream'] = draw_upstream(blk)
    rep['escapes'] = draw_root_escapes(blk)
    # HUBA / HUBB to their open ends; the P/N twist both links need (identical hub ports) and the leaf
    # ends are not laid out (docs/layout/usb.md)
    rep['hub_pairs'] = draw_hub_pairs(blk)
    draw_v3_port(blk)
    silk_root(blk)
    if route:
        rr = blk.router(region=geom.rect(200.2, 12.0, 239.6, 33.97), layers=('F.Cu', 'B.Cu'), passes=2)
        rep['router_root'] = rr.route(exclude=[HUBA_P, HUBA_N, HUBB_P, HUBB_N])
    return rep
