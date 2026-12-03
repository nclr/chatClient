"""Power block (docs/ARCHITECTURE.md 7.1 zone 'Power': x 204-240, y 34-105; rulings P1-P6, S8, S15, S16, S23, B10).

Frame: the block is instantiated once at the board origin, unrotated: LOCAL = BOARD coordinates (mm, y down).
Everything is hand-drawn (pours, tracks, vias by waypoints relative to pads); the router is not used.

Power flow (design/sheets/power.py, docs/footprints/power.md):
  J401 (DC jack, right edge, axis y = 78) -> L403 common-mode choke (west of the jack, input pads facing it,
  C401 / C402 between them, no board GND on L1 under its jack-side half) -> F401 -> Q401 reverse-polarity P-FET
  (west column, drain tab south towards F401 on L1 + L4 thermal copper with 8 power vias, leads north) ->
  D402 / R401 at the leads -> VIN_RP strip north to D401 (TVS, own group of 4 power vias), C403, FB401, TP402 ->
  VIN_PROT.  All of it as pours, >= 2.5 mm wide where the lands allow.
  VIN_PROT runs on an L4 strap (TI: "wide VIN plane on a lower layer") to both input pin pairs of BUCK1 (via the
  10 uF bulk capacitors), to the bulk capacitor C404, and as 0.8 mm L4 lines to TP403, the LED, BUCK2 and the fan
  link R403.
  BUCK1 (north): U401 LM61460 below L401 in the orientation of the data sheet example (fig. 11-2: SW pin 10
  north into the inductor, VIN2/PGND2 west, VIN1/PGND1 east, 100 nF at both pin pairs on L1, boot parts west of
  pins 13/14 with the SW connection under the package between pins 12 and 13, CVCC / BIAS / feedback divider
  south, RT / EN east).  The VMID land of L401 feeds an L1 VMID pour that runs east between two rows of 4 x 22 uF;
  the 8 power vias (0.60 / 0.30) into the L3 VMID plane sit at its east end, AFTER the capacitors.  The feedback
  sense (R416 / C418) is a 0.30 mm L1 line from that via block along the east edge, away from L401 and both SW
  nodes.
  U404 TLV75733P (hub LDO) in the north-west corner: +3V3 leaves on L1 along y 40.0 and ends on the usb block's
  port (204, 40).
  BUCK2 (south-east, farther from the tuner cells than BUCK1): U402 TPS62933F as in its data sheet example
  (fig. 12-2): 100 nF across pins 3 / 4, 10 uF beside it, L402 south, boot / soft-start east, feedback divider
  north-east with a separate +5V5_PRE sense line on L4 from the output pour (east of L402).  +5V5_PRE leaves on L4
  at (206, 103) towards the RF zone.
  VMID plane ties: 3 mm L4 VMID copper with 6 power vias each at the west border, level with each cell row.
  J402 (fan header) in the south-west, its silkscreen line along its west side.

Every position derives from a handful of anchors (U401, L401, U402, U404, Q401, L403, J401); the parts of a
regulator are placed relative to its IC centre and its pins.  Helper modules (same directory): power_geo.py
(pours, vias, silkscreen placement), power_check.py (the measurements docs/layout/power.md quotes).
"""
import importlib.util
from pathlib import Path

import pcbnew

_spec = importlib.util.spec_from_file_location('power_geo', Path(__file__).with_name('power_geo.py'))
pg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pg)
rect = pg.rect

NAME = 'power'

# ---------------------------------------------------------------------------- region and ports
# ARCHITECTURE 7.1 'Power' x 204-240 / y 34-105, plus a 0.6 mm tab beyond x = 240 for the courtyard of the
# DC jack, whose body front face lies on the board edge (courtyard 0.545 mm beyond it).
JACK_TAB = (71.40, 83.10)
REGION = [(204.0, 34.0), (240.0, 34.0), (240.0, JACK_TAB[0]), (240.6, JACK_TAB[0]), (240.6, JACK_TAB[1]),
          (240.0, JACK_TAB[1]), (240.0, 105.0), (204.0, 105.0)]
HOLE = (236.0, 101.0)              # mounting hole H404 (integrator), keep 4.5 mm clear
HOLE_R = 4.5

GND = 'GND'
VIN_JACK, GND_JACK, VIN_CM = 'VIN_JACK', '/Power/GND_JACK', '/Power/VIN_CM'
VIN_FUSED, VIN_RP, RP_GATE = '/Power/VIN_FUSED', '/Power/VIN_RP', '/Power/RP_GATE'
VIN = 'VIN_PROT'
VMID, VMID_H, V3 = 'VMID', '/Power/VMID_H', '+3V3'
B1_SW, B1_CBOOT, B1_RBOOT = '/Power/B1_SW', '/Power/B1_CBOOT', '/Power/B1_RBOOT'
B1_EN, B1_RT, B1_BIAS, B1_VCC = '/Power/B1_EN', '/Power/B1_RT', '/Power/B1_BIAS', '/Power/B1_VCC'
B1_FB, B1_FF, VMID_PG = '/Power/B1_FB', '/Power/B1_FF', '/Power/VMID_PG'
LED_A, FAN_V = '/Power/LED_A', '/Power/FAN_V'
B2_SW, B2_BST, B2_BSTC = '/Power/RF5V/B2_SW', '/Power/RF5V/B2_BST', '/Power/RF5V/B2_BSTC'
B2_EN, B2_SS, B2_FB, B2_FBT = '/Power/RF5V/B2_EN', '/Power/RF5V/B2_SS', '/Power/RF5V/B2_FB', '/Power/RF5V/B2_FBT'
PRE = '/Power/RF5V/+5V5_PRE'

V3_PORT = (204.0, 40.0)            # +3V3 on L1, meets the usb block's port '+3V3' (204.0, 40.0) exactly
PRE_PORT = (206.0, 103.0)          # +5V5_PRE on L4 towards the RF zone (rf block port on L4: (38, 91.44) since phase 3d, was (38, 100))
VMID_A_PORT = (204.0, 44.0)        # VMID plane tie on L4 towards the top cell row (cells y 13-46)
VMID_B_PORT = (204.0, 86.0)        # VMID plane tie on L4 towards the bottom cell row (cells y 59-92)
TIE_W = 3.0                        # width of the L4 VMID tie copper at the border
RP_NORTH_X, RP_NORTH_Y = 204.85, 48.50   # ruling V23: VIN_RP L1 pour at x >= 204.85 for y <= 48.5 (LEAFB_EN >= 1.5 mm)
PRE_W = 1.00                       # ruling V16: +5V5_PRE output run on L4 (was 0.80 mm)

PORTS = [
    dict(name='+3V3', net=V3, x=V3_PORT[0], y=V3_PORT[1], layer='F.Cu', dir='W'),
    dict(name='+5V5_PRE', net=PRE, x=PRE_PORT[0], y=PRE_PORT[1], layer='B.Cu', dir='W'),
    dict(name='VMID_A', net=VMID, x=VMID_A_PORT[0], y=VMID_A_PORT[1], layer='B.Cu', dir='W'),
    dict(name='VMID_B', net=VMID, x=VMID_B_PORT[0], y=VMID_B_PORT[1], layer='B.Cu', dir='W'),
    dict(name='VMID_PLANE', net=VMID, x=222.0, y=70.0, layer='In2.Cu', dir='C'),
    dict(name='GND', net=GND, x=222.0, y=70.0, layer='In1.Cu', dir='C'),
]
ALLOW_UNCONNECTED = []

INPUT_PARTS = ['J401', 'C401', 'C402', 'L403', 'F401', 'Q401', 'R401', 'D402', 'D401', 'C403', 'FB401', 'C404',
               'R402', 'D403', 'R403', 'J402']
BUCK1_PARTS = ['U401', 'L401', 'C411', 'C412', 'C413', 'C414', 'C415', 'R411', 'R412', 'R413', 'R414', 'R415',
               'R416', 'R417', 'R418', 'C416', 'C417', 'C418', 'R419',
               'C421', 'C422', 'C423', 'C424', 'C425', 'C426', 'C427', 'C428', 'C429']
LDO_PARTS = ['FB403', 'C451', 'C452', 'U404', 'C453', 'C454']
BUCK2_PARTS = ['U402', 'L402', 'C431', 'C432', 'C433', 'C434', 'C435', 'C436', 'C437', 'C438',
               'R431', 'R432', 'R433', 'R434', 'R435', 'R436']
# TP406 (+5V5_PRE), TP407, TP421 belong to the rf block (ruling B7)
TEST_PARTS = ['TP401', 'TP402', 'TP403', 'TP404', 'TP405', 'TP408', 'TP409', 'TP410', 'TP411', 'TP412', 'TP413',
              'TP414', 'TP422']


def parts():
    return INPUT_PARTS + BUCK1_PARTS + LDO_PARTS + BUCK2_PARTS + TEST_PARTS


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


# ---------------------------------------------------------------------------- anchors
U1_AT = (221.30, 56.00)            # U401 LM61460, rot 90: SW pin 10 north
L1_AT = (221.30, 45.00)            # L401 FXL1350, rot 90: SW land south, VMID land north (11.0 mm above U401)
BANK_X0, BANK_DX = 229.40, 2.40    # 2 x 4 x 22 uF east of the VMID land, columns at BANK_X0 + i * BANK_DX
BANK_YT, BANK_YB = 36.65, 41.35    # top row (rot 90, VMID south), bottom row (rot 270, VMID north)
VBLOCK_X = (238.35, 239.25)        # the 8 VMID power vias, after the capacitors
VBLOCK_Y = (37.45, 38.45, 39.45, 40.45)
LDO_AT = (209.00, 40.65)           # U404 rot 0: pin 1 (OUT) at y 40.0 = +3V3 port line
Q_AT = (208.20, 65.00)             # Q401 rot 270: tab (drain) south, leads north (S west, G east)
CMC_AT = (214.35, 76.50)           # L403 rot 180: input pads east (VIN_JACK south, GND_JACK north)
JACK_AT = (226.30, 78.00)          # J401 pad 1 (centre pin); rot 90: body front face on x = 240
U2_AT = (225.50, 87.50)            # U402 TPS62933F rot 0 (pins 1-4 west, 5-8 east)
FAN_AT = (209.50, 96.50)           # J402 pin 1, rot 0


def U1(dx, dy):
    """Point relative to the U401 centre."""
    return (round(U1_AT[0] + dx, 4), round(U1_AT[1] + dy, 4))


def U2(dx, dy):
    """Point relative to the U402 centre."""
    return (round(U2_AT[0] + dx, 4), round(U2_AT[1] + dy, 4))


# ============================================================================ placement
def place_input(blk):
    blk.place('J401', *JACK_AT, 90, ref_text='hide')
    cx, cy = CMC_AT
    blk.place('L403', cx, cy, 180, ref_text='hide')
    # C401 / C402 straddle the GND_JACK (north) / VIN_JACK (south) lines east of L403, lands 3.0 mm from J401.1
    blk.place('C401', cx + 5.60, cy, 90)
    blk.place('C402', cx + 7.15, cy, 90)
    qx, qy = Q_AT
    blk.place('Q401', qx, qy, 270, ref_text='hide')
    blk.place('F401', qx, qy + 8.70, 90, ref_text='hide')           # VIN_FUSED north (to the tab), VIN_CM south
    blk.place('D402', qx, qy - 7.25, 0, ref_text='hide')            # K (VIN_RP) west, A (RP_GATE) east
    blk.place('R401', qx + 3.50, qy - 7.20, 0)                      # RP_GATE west, GND east (courtyard below C412)
    # VIN_RP strip runs north from the source lead (west) to the TVS; C403 and FB401 east of it
    blk.place('D401', qx - 0.40, qy - 15.40, 0, ref_text='hide')    # K (VIN_RP) west, A (GND) east
    blk.place('C403', qx + 0.50, qy - 12.00, 0)                     # VIN_RP west, GND east
    blk.place('FB401', qx + 0.80, qy - 9.90, 0, ref_text='hide')    # VIN_RP west, VIN_PROT east


def place_buck1(blk):
    blk.place('L401', *L1_AT, 90, ref_text='hide')
    blk.place('U401', *U1_AT, 90, ref_text='hide')
    # input capacitors: 100 nF directly at both VIN/PGND pin pairs (GND north at PGND, VIN south at VIN), 1.0 mm
    # body gap to the package; the 10 uF beside them in the same orientation (V14, CIN2 of DS fig. 11-2): GND
    # terminal north on the PGND row, VIN terminal south on the VIN band
    blk.place('C414', *U1(-3.15, -1.50), 90)
    blk.place('C413', *U1(+3.15, -1.50), 90)
    blk.place('C412', *U1(-8.00, -1.10), 90)
    blk.place('C411', *U1(+8.00, -1.10), 90)
    # boot (V14): CBOOT C415 vertical directly west of pins 13 / 14 (1.0 mm land gap, 1.3 mm body gap): SW from
    # pin 10 under the package between pins 12 and 13 (DS 11.1) into its north pad, CBOOT (pin 14) into its south
    # pad; RBOOT (pin 13, between the two) runs under C415 between its pads to R411 west of it (R411.2 = CBOOT
    # next to C415.2)
    blk.place('C415', *U1(-3.45, +1.60), 270)
    blk.place('R411', *U1(-6.00, +2.40), 0)
    # VCC / AGND, BIAS, feedback divider (south of pins 1-5), RT and EN (east of pins 6 / 7)
    blk.place('C416', *U1(-1.00, +4.20), 0)                  # VCC west (pin 2), GND east (pin 3 = AGND)
    blk.place('C417', *U1(-3.35, +4.95), 270)                # BIAS north, GND south
    blk.place('R412', *U1(-4.90, +4.95), 90)                 # BIAS north, VMID south
    blk.place('R417', *U1(+0.55, +6.00), 270)                # FB north (straight below pin 4), GND south
    blk.place('R416', *U1(+2.10, +5.50), 180)                # FB west, VMID (sense) east
    blk.place('R418', *U1(+2.10, +6.55), 180)                # FB west, FF east
    blk.place('C418', *U1(+4.10, +6.55), 180)                # FF west, VMID (sense) east
    blk.place('R413', *U1(+3.35, +1.15), 0)                  # RT west (pin 6), GND east
    blk.place('R414', *U1(+5.00, +0.00), 270)                # VIN_PROT north (on the VIN band), EN south
    blk.place('R415', *U1(+6.25, +1.80), 0)                  # EN west, GND east (south of C411)
    for i in range(4):
        x = BANK_X0 + i * BANK_DX
        blk.place(['C421', 'C422', 'C423', 'C424'][i], x, BANK_YT, 90)     # VMID pad south
        blk.place(['C425', 'C426', 'C428', 'C429'][i], x, BANK_YB, 270)    # VMID pad north
    blk.place('C427', L1_AT[0] - 2.20, 35.65, 90)            # 100 nF at the VMID land (VMID south)


def place_ldo(blk):
    x, y = LDO_AT
    blk.place('U404', x, y, 0, ref_text='hide')
    # V9: 1.0 mm body ring round the WSON (C454 0.20 mm and C452 0.05 mm further out than in phase 3c)
    blk.place('C454', x - 2.25, y - 0.15, 270)               # +3V3 north (pin 1 line), GND south
    blk.place('C453', x - 3.80, y + 0.30, 270)
    blk.place('C452', x + 2.25, y - 0.15, 270)               # VMID_H north (pin 6 line), GND south
    blk.place('C451', x + 3.80, y + 0.30, 270)
    blk.place('FB403', x + 3.70, y - 3.00, 180)              # VMID east, VMID_H west
    blk.place('R419', x - 1.50, y - 2.90, 90)                # +3V3 south, VMID_PG north (to TP405)


def place_buck2(blk):
    blk.place('U402', *U2_AT, 0, ref_text='hide')
    # V14 (DS fig. 12-2): 100 nF vertical directly across pins 3 / 4 (VIN north level with pin 3, GND south level
    # with pin 4); the 10 uF beside it in the same orientation (GND pad on the pin 4 side)
    blk.place('C432', *U2(-2.15, +0.50), 270)
    blk.place('C431', *U2(-4.60, +1.30), 270)
    blk.place('L402', *U2(+2.00, +7.45), 270, ref_text='hide')   # SW land north, +5V5_PRE land south
    blk.place('R435', *U2(+2.35, +0.25), 180)                # BST west (pin 6), BSTC east
    blk.place('C433', *U2(+4.10, +1.30), 90)                 # BSTC north, SW south
    blk.place('C434', *U2(+6.50, -0.45), 0)                  # SS west, GND east
    blk.place('R434', *U2(+1.00, -2.35), 90)                 # FB south (pin 8 bus), GND north
    blk.place('R436', *U2(+2.05, -2.35), 270)                # FB south, FBT north
    blk.place('R433', *U2(+3.10, -3.85), 180)                # FBT west, +5V5_PRE east
    blk.place('C435', *U2(+3.10, -2.00), 270)                # DNP feed-forward: +5V5_PRE north, FB south
    blk.place('R432', *U2(-2.90, -1.60), 180)                # EN east, GND west
    blk.place('R431', *U2(-2.90, -2.65), 0)                  # VIN_PROT west, EN east
    blk.place('C436', *U2(-4.00, +7.00), 180)                # +5V5_PRE east, GND west
    blk.place('C437', *U2(-4.00, +9.40), 180)
    blk.place('C438', *U2(-4.00, +11.50), 180)


def place_misc(blk):
    fx, fy = FAN_AT
    blk.place('J402', fx, fy, 0, ref_text='hide')
    blk.place('R403', fx + 1.25, fy - 5.20, 0)                     # VIN_PROT west, FAN_V east
    blk.place('C404', 233.60, 64.80, 0, ref_text='hide')          # VIN_PROT bulk (+ west), GND east
    blk.place('R402', 214.80, 66.20, 0)                            # VIN_PROT west, LED_A east
    blk.place('D403', 218.20, 66.20, 180, ref_text='hide')         # anode west (LED_A), cathode east (GND)


def place_tests(blk):
    blk.place('TP401', 220.50, 81.50, 0, ref_text='hide')   # VIN_JACK
    blk.place('TP402', 206.00, 46.00, 0, ref_text='hide')   # VIN_RP (north end of the VIN_RP strip)
    blk.place('TP403', 224.40, 66.50, 0, ref_text='hide')   # VIN_PROT
    blk.place('TP404', 222.60, 35.70, 0, ref_text='hide')   # VMID (on the VMID pour; GND TP411 within 10 mm)
    blk.place('TP405', *U1(+3.70, +3.30), 0, ref_text='hide')   # VMID_PG (on the PGOOD trace of U401)
    blk.place('TP408', 205.50, 35.40, 0, ref_text='hide')   # +3V3
    blk.place('TP409', *U1(-5.30, +0.45), 0, ref_text='hide')   # B1_SW (beside C415's SW pad)
    blk.place('TP410', 235.50, 57.60, 0, ref_text='hide')   # GND near BUCK1 (>= 2.0 mm from the C404 can)
    blk.place('TP411', 212.90, 35.40, 0, ref_text='hide')   # GND near the hub LDO
    blk.place('TP412', 216.90, 92.00, 0, ref_text='hide')   # GND near BUCK2 (>= 2.0 mm from J402)
    blk.place('TP413', 219.80, 62.50, 0, ref_text='hide')   # GND (V10) for TP403 / TP405 / TP409
    blk.place('TP414', 210.20, 44.00, 0, ref_text='hide')   # GND (V10) for TP402
    blk.place('TP422', 212.50, 86.00, 0, ref_text='hide')   # GND loop, converter area


# ============================================================================ copper: input path
def draw_input(blk, cx):
    """J401 -> L403 -> F401 -> Q401 -> D401 / C403 -> FB401 as pours (>= 2.5 mm wide where the lands allow), the
    FET tab as thermal copper on L1 stitched to an L4 copy, the TVS with its own via group to L2."""
    j1, j2, j3 = blk.pad('J401', 1), blk.pad('J401', 2), blk.pad('J401', 3)
    c1, c4, c2, c3 = (blk.pad('L403', n) for n in (1, 4, 2, 3))
    f1, f2 = blk.pad('F401', 1), blk.pad('F401', 2)
    q_s, q_g, q_d = blk.pad('Q401', 3), blk.pad('Q401', 1), blk.pad('Q401', 2)
    tht = dict(connect='tht_thermal', thermal_gap=0.30, thermal_spoke=0.60)
    # VIN_JACK: J401.1 -> L403.1, C401.1, C402.1, TP401 (band y 76.9-79.8 under the choke's east half)
    t1 = blk.pad('TP401', 1)
    xc = CMC_AT[0]                                            # choke centre line: jack side east of it
    pg.pour_union(blk, cx, VIN_JACK, [(xc, 76.75, j1.x + 1.50, 79.80), (t1.x - 0.75, 79.0, t1.x + 0.75, t1.y)],
                  name='VIN_JACK', **tht)
    # GND_JACK: L403.2, C401.2, C402.2, J401.3 and J401.2 (around the east of J401.1); no board GND under the
    # jack-side half of L403 (sheet note)
    pg.pour_union(blk, cx, GND_JACK, [(xc, 72.80, j3.x + 1.60, 76.35),
                                      (j3.x - 0.80, 72.80, j2.x + 1.70, j2.y + 1.60)], name='GND_JACK', **tht)
    # VIN_CM: L403.4 -> F401.1
    pg.pour_union(blk, cx, VIN_CM, [(f1.x - 1.10, f1.y - 0.90, f1.x + 1.40, 79.30),
                                    (f1.x - 1.10, c3.y + 1.00, c4.x + 1.30, 79.30)], name='VIN_CM')
    # VIN_FUSED: F401.2 + the drain tab, thermal copper on L1 and L4, 8 power vias east of the tab
    fused = [(204.30, q_d.y - q_d.h / 2 - 0.65, 213.40, f2.y + f2.h / 2 + 0.05)]
    pg.pour_union(blk, cx, VIN_FUSED, fused, name='VIN_FUSED thermal L1')
    pg.pour_union(blk, cx, VIN_FUSED, [(204.30, q_d.y - q_d.h / 2 - 0.65, 213.40, f2.y - 0.40)], layer='B.Cu',
                  name='VIN_FUSED thermal L4')
    xs = (212.20, 212.95)
    ys = [round(q_d.y - 3.0 + 2.0 * k, 2) for k in range(4)]
    pg.vias(blk, cx, VIN_FUSED, [(x, y) for y in ys for x in xs], power=True)
    # VIN_RP: source lead -> D402.K -> TP402 -> C403.1 / FB401.1 -> D401.K (strip x 204.3-207.3); ruling V23: north of
    # y 48.5 (TP402 end) the strip starts at x 204.85, so that LEAFB_EN's hop via, L1 hop and port in the corridor
    # (usb blocks, x <= 203.55) keep >= 1.5 mm
    d1k, c3p, fbp = blk.pad('D401', 1), blk.pad('C403', 1), blk.pad('FB401', 1)
    t2 = blk.pad('TP402', 1)
    pg.pour_union(blk, cx, VIN_RP, [(RP_NORTH_X, t2.y - t2.h / 2 - 0.05, 207.30, RP_NORTH_Y),
                                    (204.30, RP_NORTH_Y, 207.30, q_s.y + q_s.h / 2 + 0.05),
                                    (207.30, c3p.y - c3p.h / 2 - 0.05, fbp.x + fbp.w / 2, fbp.y + fbp.h / 2 + 0.05)],
                  name='VIN_RP')
    # RP_GATE: gate lead -> D402.A and R401.1
    da, r1 = blk.pad('D402', 2), blk.pad('R401', 1)
    top = q_g.y - q_g.h / 2
    blk.track(RP_GATE, [(q_g.x - 0.30, top + 0.20), (q_g.x - 0.30, da.y + 0.30), (da.x, da.y)], 0.40)
    blk.track(RP_GATE, [(q_g.x + 0.30, top + 0.20), (q_g.x + 0.30, r1.y + 0.30), (r1.x, r1.y)], 0.40)
    pg.vias(blk, cx, GND, [(blk.pad('R401', 2).x + 0.75, r1.y)])
    # VIN_PROT out of FB401 (V14): island from FB401.2 east to C412's VIN pad (2.5 x 2.65 mm), 6 power vias into the
    # L4 strap in two columns between the two lands, each >= 0.45 mm from a land edge (V3 web 0.125 mm)
    fb2, c12v = blk.pad('FB401', 2), blk.pad('C412', 1)
    xa, xb = round(fb2.x + fb2.w / 2 + 0.45, 3), round(c12v.x - c12v.w / 2 - 0.45, 3)
    pg.pour_union(blk, cx, VIN, [(fb2.x - fb2.w / 2, 54.20, c12v.x - c12v.w / 2 + 0.05, 56.85)], name='VIN_PROT FB401')
    fv = [(x, round(fb2.y + dy, 3)) for x in (xa, xb) for dy in (-0.45, 0.35, 1.15)]
    pg.vias(blk, cx, VIN, fv, power=True)
    cx.rep['fb401_vias'] = fv
    da2 = blk.pad('D401', 2)
    pg.vias(blk, cx, GND, [(da2.x + 1.75, da2.y - 0.60), (da2.x + 1.75, da2.y + 0.50), (da2.x + 0.85, da2.y + 1.80),
                           (da2.x - 0.35, da2.y + 1.80)], power=True)
    cx.rep['tvs_gnd_vias'] = 4
    # GND of the choke output (L403.3): two power vias north of the land
    pg.vias(blk, cx, GND, [(c3.x - 0.70, c3.y - 1.40), (c3.x + 0.30, c3.y - 1.40)], power=True)
    # C401 / C402 return: nothing (GND_JACK island); C403 GND via
    c3g = blk.pad('C403', 2)
    pg.vias(blk, cx, GND, [(c3g.x + 0.95, c3g.y)])


# ============================================================================ copper: BUCK1
def draw_buck1(blk, cx):
    """LM61460 per its data sheet (11.1 / fig. 11-2): input loops on L1 at both pin pairs, SW pad straight into the
    inductor land, boot SW trace under the package between pins 12 and 13, VCC / AGND, BIAS and the feedback
    divider south of the pins, VMID pour through the 2 x 4 bank to 8 power vias after the capacitors."""
    P = lambda n: blk.pad('U401', n)
    sw, p11, p9, p12, p8 = P(10), P(11), P(9), P(12), P(8)
    lsw = blk.pad('L401', 1)
    ux, uy = U1_AT
    sw_n = sw.y - sw.h / 2                                    # north end of pad 10
    land_s = lsw.y + lsw.h / 2                                # south edge of the inductor's SW land
    # SW: trapezoid pad 10 -> land (narrow at the package, between the PGND feet, 0.2 mm clear of them)
    pg.pour(blk, cx, B1_SW, [(ux - 0.70, sw_n + 0.40), (ux - 0.70, sw_n - 0.30), (ux - 1.30, land_s - 0.10),
                             (ux + 1.30, land_s - 0.10), (ux + 0.70, sw_n - 0.30), (ux + 0.70, sw_n + 0.40)],
            name='B1_SW')
    cx.rep['sw_gap_mm'] = round(sw_n - land_s, 3)
    # input loops: VIN bands pin 12 -> C414.1 -> C412.1 and pin 8 -> C413.1 (+ R414.1) -> C411.1; the bulk VIN pads
    # (south terminals) are part of the bands, their GND pads (north) sit on the PGND row (V14)
    c12, c14, c13, c11 = (blk.pad(r, 1) for r in ('C412', 'C414', 'C413', 'C411'))
    yb0, yb1 = 54.85, 55.72
    pg.pour_union(blk, cx, VIN, [(c12.x - c12.w / 2 - 0.05, yb0, c12.x + c12.w / 2 + 0.05, c12.y + c12.h / 2),
                                 (c12.x, yb0, p12.x + p12.w / 2, yb1)], name='VIN west')
    xe = round(c11.x + c11.w / 2 + 0.45, 3)                  # strap vias east of C411.1 (0.45 mm from the land)
    pg.pour_union(blk, cx, VIN, [(p8.x - p8.w / 2, yb0, c11.x, yb1 + 0.05),
                                 (c11.x - c11.w / 2 - 0.05, yb0, c11.x + c11.w / 2 + 0.05, c11.y + c11.h / 2),
                                 (c11.x + c11.w / 2, c11.y - 0.85, xe + 0.45, c11.y + c11.h / 2 + 0.25)],
                  name='VIN east')
    bv = [(round(c12.x + c12.w / 2 + 0.45, 3), 55.30), (round(c11.x - c11.w / 2 - 0.55, 3), 55.30),
          (xe, round(c11.y - 0.40, 3)), (xe, round(c11.y + 0.40, 3))]
    pg.vias(blk, cx, VIN, bv, power=True)
    # PGND: the board's L1 GND pour joins C414.2 / pin 11 and C413.2 / pin 9; via rows between the 100 nF GND pads
    # and the inductor land, one via between each 100 nF and its PGND pin, and (V14) one more per side in the
    # 0.73 mm gap between the 100 nF GND pad and the PGND pin (0.11 mm mask web to the pin, none in a land)
    gv = []
    for sgn in (-1, +1):
        gv += [(ux + sgn * x, 52.80) for x in (1.70, 2.50, 3.30, 4.10)]
        gv += [(ux + sgn * 2.15, 53.55), (ux + sgn * 4.70, 53.70), (ux + sgn * 1.20, 53.40), (ux + sgn * 2.31, 54.35)]
    pg.vias(blk, cx, GND, gv)
    # bulk GND pads (north): a row of three vias above each, one beside the outer end
    bg = []
    for g, sgn in ((blk.pad('C412', 2), -1), (blk.pad('C411', 2), +1)):
        yv = round(g.y - g.h / 2 - 0.40, 3)
        bg += [(round(g.x + dx, 3), yv) for dx in (-0.85, 0.0, 0.85)] + [(round(g.x + sgn * (g.w / 2 + 0.45), 3),
                                                                          round(g.y - 0.05, 3))]
    pg.vias(blk, cx, GND, bg)
    # boot (V14, DS 11.1): SW from pad 10 under the package between pins 12 and 13 straight into C415.1 (north pad);
    # CBOOT pin 14 -> C415.2 (south pad) on a riser beside pin 1; RBOOT pin 13 -> riser between C415 and the CBOOT
    # riser -> under C415 between its pads -> R411.1; R411.2 (CBOOT) -> C415.2.  TP409 on a 0.25 mm stub west of C415.1
    c15sw, c15b, r11a, r11b = blk.pad('C415', 1), blk.pad('C415', 2), blk.pad('R411', 1), blk.pad('R411', 2)
    p13, p14 = P(13), P(14)
    ys = round((p12.y + p12.h / 2 + p13.y - p13.h / 2) / 2, 4)          # middle of the gap
    tp9 = blk.pad('TP409', 1)
    blk.track(B1_SW, [(sw.x, ys), (c15sw.x, ys), (c15sw.x, c15sw.y)], 0.30)
    blk.track(B1_SW, [(c15sw.x, tp9.y), (tp9.x, tp9.y)], 0.25)
    xr = round(c15sw.x + c15sw.w / 2 + 0.31, 3)                         # RBOOT riser, 0.21 mm from the SW pad
    xk = round(p14.x - p14.w / 2 - 0.31, 3)                             # CBOOT riser, 0.185 mm from pin 1
    yc = round((c15sw.y + c15b.y) / 2, 3)                               # between C415's pads
    blk.track(B1_RBOOT, [(p13.x, p13.y), (xr, p13.y), (xr, yc), (r11a.x, yc), (r11a.x, r11a.y)], 0.20)
    blk.track(B1_CBOOT, [(p14.x, p14.y), (xk, p14.y), (xk, c15b.y), (c15b.x, c15b.y)], 0.25)
    blk.track(B1_CBOOT, [(r11b.x, r11b.y), (c15b.x, r11b.y)], 0.30)
    cx.rep['boot'] = {'xr': xr, 'xk': xk, 'yc': yc}
    # VCC / AGND / BIAS / FB / PGOOD / RT / EN (south and east of the package)
    p1, p2, p3, p4, p5, p6, p7 = (P(n) for n in (1, 2, 3, 4, 5, 6, 7))
    cv, cg = blk.pad('C416', 1), blk.pad('C416', 2)
    yo = p2.y + p2.h / 2                                      # outer end of the south pins
    blk.track(B1_VCC, [(p2.x, p2.y), (p2.x, yo + 0.35), (cv.x + 0.25, cv.y - 0.35), (cv.x, cv.y)], 0.25)
    blk.track(GND, [(p3.x, p3.y), (p3.x, cg.y)], 0.30)
    pg.vias(blk, cx, GND, [(cg.x - 0.05, cg.y + 1.00)])
    cb, r12b = blk.pad('C417', 1), blk.pad('R412', 2)
    f1x = 220.15                                              # x of pin 1's foot
    blk.track(B1_BIAS, [(f1x, yo - 0.10), (f1x, yo + 0.20), (f1x - 1.15, yo + 1.35), (cb.x + 0.20, yo + 1.35),
                        (cb.x, cb.y)], 0.25)
    blk.track(B1_BIAS, [(cb.x, cb.y), (r12b.x, r12b.y)], 0.25)
    r12a = blk.pad('R412', 1)
    pg.vias(blk, cx, VMID, [(r12a.x, r12a.y + 0.90)], power=True)
    blk.track(VMID, [(r12a.x, r12a.y), (r12a.x, r12a.y + 0.90)], 0.30)
    pg.vias(blk, cx, GND, [(blk.pad('C417', 2).x, blk.pad('C417', 2).y + 0.85)])
    r17a, r16b, r18b = blk.pad('R417', 1), blk.pad('R416', 2), blk.pad('R418', 2)
    blk.track(B1_FB, [(p4.x, p4.y), (p4.x, r17a.y)], 0.20)
    blk.track(B1_FB, [(r17a.x, r17a.y), (r16b.x, r16b.y), (r18b.x, r18b.y)], 0.20)
    pg.vias(blk, cx, GND, [(blk.pad('R417', 2).x, blk.pad('R417', 2).y + 0.85)])
    r18a, c18b = blk.pad('R418', 1), blk.pad('C418', 2)
    blk.track(B1_FF, [(r18a.x, r18a.y), (c18b.x, c18b.y)], 0.20)
    # PGOOD: diagonal south-east off the foot of pin 5 onto TP405, a via to L4 (on to the pull-up R419 at the LDO)
    t5 = blk.pad('TP405', 1)
    pgv = (round(t5.x - 1.30, 2), t5.y)
    blk.track(VMID_PG, [(222.45, yo - 0.10), (222.45, yo + 0.10), (222.45 + (t5.y - yo - 0.10), t5.y), (t5.x, t5.y)],
              0.20)
    blk.via(VMID_PG, *pgv)
    cx.rep['pg_via'] = pgv
    r13a, r13b = blk.pad('R413', 1), blk.pad('R413', 2)
    blk.track(B1_RT, [(p6.x, p6.y), (r13a.x, r13a.y)], 0.20)
    pg.vias(blk, cx, GND, [(r13b.x, r13b.y + 0.85)])
    r14b, r15a, r15b = blk.pad('R414', 2), blk.pad('R415', 1), blk.pad('R415', 2)
    ye = 56.45
    blk.track(B1_EN, [(p7.x, p7.y), (p7.x + p7.w / 2 + 0.05, p7.y), (p7.x + p7.w / 2 + 0.20, ye), (r14b.x, ye),
                      (r14b.x, r14b.y)], 0.20)
    blk.track(B1_EN, [(r14b.x, r14b.y), (r14b.x, round(r15a.y - (r15a.x - r14b.x), 3)), (r15a.x, r15a.y)], 0.20)
    pg.vias(blk, cx, GND, [(r15b.x, r15b.y + 0.85)])


def draw_vmid(blk, cx):
    """VMID: L401's VMID land -> L1 pour through the bank -> 8 power vias into the L3 plane after the capacitors;
    the feedback sense trace leaves the via block on L1 along the east edge (away from L401 and both SW nodes)."""
    lv = blk.pad('L401', 2)
    x1 = BANK_X0 - 1.30
    x4 = BANK_X0 + 3 * BANK_DX + 1.10
    shapes = [(lv.x - lv.w / 2 - 0.25, 35.60, x1, lv.y + lv.h / 2 + 0.30),
              (x1, 37.35, x4, 40.60),
              (x4, 36.30, 239.70, 41.60)]
    pg.pour_union(blk, cx, VMID, shapes, name='VMID out')
    vb = [(x, y) for y in VBLOCK_Y for x in VBLOCK_X]
    pg.vias(blk, cx, VMID, vb, power=True)
    cx.rep['vmid_vias_after_caps'] = len(vb)
    # bank and C427 GND: vias at the outer (GND) lands, 0.15 mm beyond their outer edge, level with the gaps between
    # the lands (V3: the rounded land corners leave a 0.18 mm mask web; inside the gaps it was 0.05 mm)
    gx = [BANK_X0 - 1.20 + i * BANK_DX for i in range(5)]
    gt, gb = blk.pad('C421', 2), blk.pad('C425', 2)
    yn, ysb = round(gt.y - gt.h / 2 - 0.15, 3), round(gb.y + gb.h / 2 + 0.15, 3)
    pg.vias(blk, cx, GND, [(x, yn) for x in gx] + [(x, ysb) for x in gx])
    c27g = blk.pad('C427', 2)
    pg.vias(blk, cx, GND, [(c27g.x - 1.05, c27g.y), (c27g.x + 1.05, c27g.y)])
    # feedback sense (Kelvin at the via block): east edge on L1, then west south of TP410 to R416.1 / C418.1
    r16a, c18a = blk.pad('R416', 1), blk.pad('C418', 1)
    xs, ysn = 239.35, 60.95
    start = (VBLOCK_X[1], VBLOCK_Y[-1])
    pts = [start, (xs, VBLOCK_Y[-1] + 0.10), (xs, ysn), (c18a.x + 0.55, ysn), (c18a.x, ysn + 0.55), (c18a.x, c18a.y)]
    blk.track(VMID, pts, 0.30)
    blk.track(VMID, [(r16a.x, r16a.y), (c18a.x - 0.30, r16a.y), (c18a.x, r16a.y + 0.30), (c18a.x, c18a.y)], 0.30)
    cx.rep['fb_sense_len'] = round(pg.track_len(pts), 2)


# ============================================================================ copper: hub LDO, VMID ties
def draw_ldo(blk, cx):
    """U404: +3V3 west along y 40.0 to the port (C454, C453 on the line), VMID_H east along the same line (C452,
    C451, FB403); EN (pin 4) joins IN east of pin 5; GND pins into the exposed pad, EP vias in the street."""
    P = lambda n: blk.pad('U404', n)
    p1, p2, p3, p4, p5, p6 = (P(n) for n in range(1, 7))
    y = p1.y
    blk.track(V3, [(p1.x, y), (p1.x - 0.55, y)], 0.30)
    blk.track(V3, [(p1.x - 0.55, y), V3_PORT], 0.60)
    t8, r19a, r19b = blk.pad('TP408', 1), blk.pad('R419', 1), blk.pad('R419', 2)
    blk.track(V3, [(t8.x, t8.y), (t8.x, y)], 0.40)
    blk.track(V3, [(r19a.x, r19a.y), (r19a.x, y)], 0.30)
    c51 = blk.pad('C451', 1)
    blk.track(VMID_H, [(p6.x, y), (p6.x + 0.55, y)], 0.30)
    blk.track(VMID_H, [(p6.x + 0.55, y), (c51.x, y)], 0.50)
    xe = round(p4.x + p4.w / 2 + 0.30, 3)                    # 0.20 mm between pin 5 (GND) and C452.2 (GND)
    blk.track(VMID_H, [(p4.x, p4.y), (xe, p4.y), (xe, y)], 0.20)
    fb2, fb1 = blk.pad('FB403', 2), blk.pad('FB403', 1)
    blk.track(VMID_H, [(fb2.x, fb2.y), (fb2.x, y)], 0.40)
    fvx = round(fb1.x + fb1.w / 2 + 0.45, 3)                   # V3: 0.125 mm mask web to FB403.1
    pg.vias(blk, cx, VMID, [(fvx, fb1.y)], power=True)
    blk.track(VMID, [(fb1.x, fb1.y), (fvx, fb1.y)], 0.40)
    ep = blk.pad('U404', 7)
    for q in (p2, p3):
        blk.track(GND, [(q.x, q.y), (ep.x - 0.30, q.y)], 0.25)
    blk.track(GND, [(p5.x, p5.y), (ep.x + 0.30, p5.y)], 0.25)
    blk.ep_vias('U404')
    g = [blk.pad(r, 2) for r in ('C454', 'C453', 'C452', 'C451')]
    pg.vias(blk, cx, GND, [(g[0].x, g[0].y + 0.80), (g[1].x - 0.55, g[1].y + 0.85), (g[2].x, g[2].y + 0.80),
                           (g[3].x + 0.55, g[3].y + 0.85)])
    t11 = blk.pad('TP411', 1)
    pg.vias(blk, cx, GND, [(t11.x + 1.20, t11.y)])
    blk.track(GND, [(t11.x, t11.y), (t11.x + 1.20, t11.y)], 0.40)


def draw_ties(blk, cx):
    """VMID plane ties for the integrator: an L4 VMID pad 3 mm wide at the west border with 6 power vias into the
    L3 VMID plane, one level with each cell row (crossing the corridor is the integrator's, on L4)."""
    out = {}
    for name, (px, py) in (('VMID_A', VMID_A_PORT), ('VMID_B', VMID_B_PORT)):
        pg.pour(blk, cx, VMID, rect(px, py - TIE_W / 2, px + 3.60, py + TIE_W / 2), layer='B.Cu', name=f'{name} tie')
        v = [(px + 1.0 + 1.0 * i, py + dy) for dy in (-0.50, 0.50) for i in range(3)]
        pg.vias(blk, cx, VMID, v, power=True)
        out[name] = len(v)
    cx.rep['ties'] = out


# ============================================================================ copper: VIN_PROT on L4
def draw_vin_l4(blk, cx):
    """VIN_PROT distribution on L4: strap under BUCK1 joining FB401, both bulk capacitors and both input pin
    pairs' bands (TI: VIN strap on a lower layer), a branch to C404, and 0.8 mm lines to TP403, the LED, BUCK2
    and the fan link."""
    ux, uy = U1_AT
    # y 54.15-57.3 at both ends (FB401 island vias, bulk VIN vias beside C412.1 / C411.1), 2.5 mm high in the middle
    # so that the PGND via rows of U401 (y 52.8-54.6) and the bulk GND vias (y 52.45) land in the L4 ground pour
    strap = [(209.60, 54.15, ux - 5.30, 57.30), (ux - 5.30, 54.80, ux + 5.30, 57.30), (ux + 5.30, 54.15, 232.40, 57.30)]
    c4p = blk.pad('C404', 1)
    branch = (c4p.x - 1.00, 57.30, c4p.x + 2.05, c4p.y - c4p.h / 2 - 0.30)
    pg.pour_union(blk, cx, VIN, strap + [branch], layer='B.Cu', name='VIN_PROT strap L4')
    cv = [(c4p.x - 1.10, c4p.y - c4p.h / 2 - 0.55), (c4p.x, c4p.y - c4p.h / 2 - 0.55),
          (c4p.x + 1.10, c4p.y - c4p.h / 2 - 0.55)]
    pg.pour(blk, cx, VIN, rect(c4p.x - 1.55, cv[0][1] - 0.45, c4p.x + 1.55, c4p.y - c4p.h / 2 + 0.20), name='C404 +')
    pg.vias(blk, cx, VIN, cv, power=True)
    # line west at y 64.6 (TP403, LED) and south at x 223.4 to BUCK2 and the fan
    yl, xl, yf = 64.60, 223.40, 83.60
    r2 = blk.pad('R402', 1)
    t3 = blk.pad('TP403', 1)
    vr2 = (r2.x, r2.y - 1.15)
    vt3 = (t3.x, t3.y - 1.30)
    r403 = blk.pad('R403', 1)
    vfan = (r403.x, r403.y - 1.25)
    vr31 = (blk.pad('R431', 1).x - 0.85, blk.pad('R431', 1).y)
    blk.track(VIN, [(c4p.x - 0.40, cv[0][1]), (c4p.x - 0.40, yl), (vr2[0], yl), vr2], 0.80, layer='B.Cu')
    blk.track(VIN, [(xl, yl), (xl, yf), (vfan[0], yf), vfan], 0.80, layer='B.Cu')
    blk.track(VIN, [vt3, (vt3[0], yl)], 0.80, layer='B.Cu')
    blk.track(VIN, [(vr31[0], yf), vr31], 0.80, layer='B.Cu')
    for v, pad in ((vr2, r2), (vt3, t3), (vfan, r403)):
        blk.via(VIN, *v, power=True)
        blk.track(VIN, [v, (pad.x, pad.y)], 0.40)
    blk.via(VIN, *vr31, power=True)
    blk.track(VIN, [vr31, (blk.pad('R431', 1).x, blk.pad('R431', 1).y)], 0.30)
    cx.rep['vin_l4'] = {'strap': strap, 'line_w': 0.80}
    return vr31


# ============================================================================ copper: BUCK2
def draw_buck2(blk, cx, vr31):
    """TPS62933F per its data sheet (12.1 / fig. 12-2): 100 nF across pins 3 / 4, 10 uF beside it, SW pin 5 down
    to L402, boot R435 / C433 east of pins 6 / 5, SS east, feedback divider north of pin 8 with the separate
    +5V5_PRE sense line on L4 from the output capacitors (east of L402, away from the SW land)."""
    P = lambda n: blk.pad('U402', n)
    p2, p3, p4, p5, p6, p7, p8 = (P(n) for n in (2, 3, 4, 5, 6, 7, 8))
    w = lambda p: p.x - p.w / 2                               # west end of a west-side pin
    e = lambda p: p.x + p.w / 2                               # east end of an east-side pin
    c32v, c32g, c31v, c31g = blk.pad('C432', 1), blk.pad('C432', 2), blk.pad('C431', 1), blk.pad('C431', 2)
    # input loop (V14): C432 vertical directly across pins 3 / 4, both joined on L1 by 0.60 mm of copper, no via in
    # the loop.  VIN: one pour C431.1 - C432.1 (1.15 mm high) with a neck into pin 3 as high as the pin (EN pin 2
    # and GND pin 4 sit 0.20 mm above / below it), 2 power vias to the L4 VIN line west of C431.1.  GND: one pour
    # pin 4 - C432.2 - C431.2 with 2 GND vias at pin 4 / C432.2 and 2 below C431.2
    yv0, yv1 = c31v.y - c31v.h / 2, p3.y + p3.h / 2
    xw = round(c31v.x - c31v.w / 2 - 0.70, 3)                       # VIN vias west of C431.1
    pg.pour_union(blk, cx, VIN, [(xw - 0.45, yv0, c32v.x + c32v.w / 2 + 0.025, yv1),
                                 (c32v.x + c32v.w / 2 - 0.05, p3.y - p3.h / 2, p3.x, yv1)], name='VIN BUCK2')
    vv = [(xw, round(c31v.y - 0.40, 3)), (xw, round(c31v.y + 0.40, 3))]
    pg.vias(blk, cx, VIN, vv, power=True)
    blk.track(VIN, [(xw, 83.60), vv[1]], 0.80, layer='B.Cu')       # from the L4 VIN line along y 83.6
    pg.pour_union(blk, cx, GND, [(c31g.x - c31g.w / 2 - 0.10, p4.y - p4.h / 2, p4.x, c31g.y + c31g.h / 2 + 0.70)],
                  name='GND BUCK2 input')
    gv2 = [(round(w(p4) + 0.125, 3), round(p4.y + p4.h / 2 + 0.55, 3)), (c32g.x, round(c32g.y + c32g.h / 2 + 0.40, 3))]
    pg.vias(blk, cx, GND, gv2 + [(round(c31g.x + dx, 3), round(c31g.y + c31g.h / 2 + 0.40, 3)) for dx in (-0.85, 0.85)])
    cx.rep['b2_gnd_vias_pin4'] = gv2
    # SW: pin 5 -> L402's SW land, C433.1 -> land
    lsw = blk.pad('L402', 1)
    ltop = lsw.y - lsw.h / 2
    pg.pour(blk, cx, B2_SW, [(p5.x - 0.30, p5.y - 0.15), (e(p5) + 0.15, p5.y - 0.15), (e(p5) + 0.15, p5.y + 0.25),
                             (e(p5) + 0.70, p5.y + 0.80), (e(p5) + 0.70, ltop + 0.20), (p5.x - 0.30, ltop + 0.20)],
            name='B2_SW pin')
    c33s, c33b = blk.pad('C433', 1), blk.pad('C433', 2)
    pg.pour(blk, cx, B2_SW, rect(c33s.x - c33s.w / 2, c33s.y - 0.20, c33s.x + c33s.w / 2, ltop + 0.20), name='B2_SW boot')
    cx.rep['b2_sw_gap_mm'] = round(ltop - (p5.y + p5.h / 2), 3)
    r35b, r35a = blk.pad('R435', 2), blk.pad('R435', 1)
    blk.track(B2_BST, [(p6.x, p6.y), (r35b.x, r35b.y)], 0.25)
    blk.track(B2_BSTC, [(r35a.x, r35a.y), (c33b.x, r35a.y), (c33b.x, c33b.y)], 0.30)
    # SS east above the boot parts
    c34s = blk.pad('C434', 1)
    ys = round(c34s.y, 3)
    blk.track(B2_SS, [(p7.x, p7.y), (e(p7) + 0.10, p7.y), (e(p7) + 0.10 + (p7.y - ys), ys), (c34s.x, ys)], 0.20)
    pg.vias(blk, cx, GND, [(blk.pad('C434', 2).x + 0.95, blk.pad('C434', 2).y)])
    # FB: pin 8 north to R434.1, bus east to R436.2 and C435.2; FBT R436.1 -> R433.2
    r34a, r36b, c35b, r36a, r33b = (blk.pad('R434', 1), blk.pad('R436', 2), blk.pad('C435', 2), blk.pad('R436', 1),
                                    blk.pad('R433', 2))
    yfb = round(r34a.y + 0.10, 3)
    blk.track(B2_FB, [(p8.x, p8.y), (r34a.x, p8.y - 0.05), (r34a.x, r34a.y)], 0.20)
    blk.track(B2_FB, [(r34a.x, yfb), (c35b.x, yfb), (c35b.x, c35b.y)], 0.20)
    blk.track(B2_FBT, [(r36a.x, r36a.y), (r36a.x, r36a.y - 0.25), (r33b.x, r33b.y)], 0.20)
    pg.vias(blk, cx, GND, [(blk.pad('R434', 2).x, blk.pad('R434', 2).y - 0.85)])
    # EN: pin 2 west, north between pin 1 and C432.1, to R432.1 / R431.2
    r32a, r31b = blk.pad('R432', 1), blk.pad('R431', 2)
    xen = round(w(p2) - 0.275, 3)
    yen = round(r32a.y + (xen - r32a.x - 0.49), 3)
    blk.track(B2_EN, [(p2.x, p2.y), (xen, p2.y), (xen, yen), (r32a.x + 0.49, r32a.y), (r32a.x, r32a.y)], 0.20)
    blk.track(B2_EN, [(r32a.x, r32a.y), (r31b.x, r31b.y)], 0.20)
    r32g = blk.pad('R432', 2)
    pg.vias(blk, cx, GND, [(r32g.x - 2.30, r32g.y)])
    blk.track(GND, [(r32g.x, r32g.y), (r32g.x - 2.30, r32g.y)], 0.30)
    # +5V5_PRE: VOUT land -> C436 / C437 / C438 (pour), output vias to L4 -> port; sense via near C438
    lvo = blk.pad('L402', 2)
    c36, c37, c38 = blk.pad('C436', 1), blk.pad('C437', 1), blk.pad('C438', 1)
    pre = [(c36.x - c36.w / 2, c36.y - c36.h / 2, c36.x + c36.w / 2 + 0.60, c38.y + c38.h / 2),
           (c38.x - c38.w / 2, c38.y - c38.h / 2, c36.x, c38.y + c38.h / 2),
           (c36.x, lvo.y - lvo.h / 2 + 0.05, lvo.x + lvo.w / 2, lvo.y + lvo.h / 2),
           (lvo.x + lvo.w / 2, lvo.y - 0.60, lvo.x + lvo.w / 2 + 1.10, lvo.y + 0.60)]
    pg.pour_union(blk, cx, PRE, pre, name='+5V5_PRE out')
    vo = [(c36.x + 0.95, c38.y + 0.10), (c36.x + 0.95, c38.y - 0.90)]
    pg.vias(blk, cx, PRE, vo, power=True)
    blk.track(PRE, [vo[1], vo[0], (vo[0][0], 101.30), (vo[0][0] - 1.70, PRE_PORT[1]), PRE_PORT], PRE_W, layer='B.Cu')
    vs = (lvo.x + lvo.w / 2 + 0.70, lvo.y)                  # sense: east end of the output pour
    blk.via(PRE, *vs)
    r33a, c35a = blk.pad('R433', 1), blk.pad('C435', 1)
    vfb = (r33a.x + 0.95, r33a.y + 0.75)
    blk.via(PRE, *vfb)
    xs = 232.00
    sense = [vs, (xs - 0.60, vs[1]), (xs, vs[1] - 0.60), (xs, vfb[1] + 0.60), (xs - 0.60, vfb[1]), vfb]
    blk.track(PRE, sense, 0.30, layer='B.Cu')
    blk.track(PRE, [vfb, (r33a.x, vfb[1]), (r33a.x, r33a.y)], 0.30)
    blk.track(PRE, [(r33a.x, vfb[1]), (c35a.x + 0.30, vfb[1]), (c35a.x, c35a.y)], 0.30)
    cx.rep['b2_sense_len'] = round(pg.track_len(sense), 2)
    # output capacitor returns
    pg.vias(blk, cx, GND, [(blk.pad(r, 2).x - 0.95, blk.pad(r, 2).y) for r in ('C436', 'C437', 'C438')])


def draw_misc(blk, cx):
    """LED, fan header link, test pads that need copper, ground loop."""
    r2b, d3a, d3k = blk.pad('R402', 2), blk.pad('D403', 2), blk.pad('D403', 1)
    blk.track(LED_A, [(r2b.x, r2b.y), (d3a.x, d3a.y)], 0.30)
    pg.vias(blk, cx, GND, [(d3k.x + 1.00, d3k.y)])
    blk.track(GND, [(d3k.x, d3k.y), (d3k.x + 1.00, d3k.y)], 0.40)
    r3b, j1 = blk.pad('R403', 2), blk.pad('J402', 1)
    blk.track(FAN_V, [(r3b.x, r3b.y), (r3b.x, j1.y - 1.60), (j1.x, j1.y - 1.60), (j1.x, j1.y)], 0.80)
    # GND test pads: TP410 (the VMID sense line runs south of it), TP412, TP422; V10 pads TP413 / TP414
    for ref, sel in (('TP410', 'EN'), ('TP412', 'ENS'), ('TP422', 'ENS'), ('TP413', 'S'), ('TP414', 'S')):
        t = blk.pad(ref, 1)
        pts = {'E': (t.x + t.w / 2 + 0.55, t.y), 'N': (t.x, t.y - t.h / 2 - 0.55), 'S': (t.x, t.y + t.h / 2 + 0.55)}
        pg.vias(blk, cx, GND, [pts[k] for k in sel])
    # VMID_PG: U401 pin 5 via -> L4 west at y 59.05 and north at x 208.0 (west of the VIN strap, east of the VMID
    # tie) -> via beside R419 -> R419.2 / TP405 on L1
    pgv = cx.rep['pg_via']
    r19b = blk.pad('R419', 2)
    top = (round(r19b.x + 0.95, 2), r19b.y + 0.05)
    blk.track(VMID_PG, [pgv, (208.00, pgv[1]), (208.00, top[1] + 0.45), top], 0.20, layer='B.Cu')
    blk.via(VMID_PG, *top)
    blk.track(VMID_PG, [top, (r19b.x, r19b.y)], 0.20)


# ============================================================================ GND stitching
STITCH = [(228.60, 44.30, 239.00, 51.60),      # east of L401, between the bank and C411
          (211.80, 46.30, 214.40, 51.70),      # between the TVS and L401
          (213.80, 67.60, 222.80, 72.30),      # between the LED and the choke
          (232.60, 84.20, 239.40, 95.00),      # east of BUCK2 (outside the mounting-hole circle)
          (215.20, 93.60, 219.00, 101.50),     # west of BUCK2's output capacitors
          (204.50, 79.80, 208.80, 83.80)]      # south of the fuse


def draw_stitch(blk, cx):
    """GND stitching (L1 pour - L2 - L4 pour) in the free ground areas of the zone, 2.5 mm pitch; the toolkit skips
    every candidate that would violate a clearance.  Thermal copper of both bucks = this L1 / L4 ground."""
    placed = 0
    for r in STITCH:
        p, _ = blk.stitch(rect(*r), pitch=2.5, margin=0.5)
        placed += len(p)
    cx.rep['stitch_vias'] = placed


# ============================================================================ silkscreen
JACK_SILK = '12 V DC (9-20 V), centre +'                     # ruling P5, exactly
FAN_SILK = 'FAN = VIN (9-20 V)  1 = +  2 = -'                # ruling S16, exactly
SILK_REFS = ['U401', 'U402', 'U404', 'J401', 'J402', 'L401', 'L402', 'L403', 'FB401', 'Q401', 'D401', 'D402',
             'D403', 'F401', 'C404']
TP_NET = {'TP401': 'VIN_JACK', 'TP402': 'VIN_RP', 'TP403': 'VIN_PROT', 'TP404': 'VMID', 'TP405': 'VMID_PG',
          'TP408': '+3V3', 'TP409': 'B1_SW', 'TP410': 'GND', 'TP411': 'GND', 'TP412': 'GND', 'TP413': 'GND',
          'TP414': 'GND', 'TP422': 'GND'}


TP_LABEL_AT = {'TP409': [(214.35, 61.75, 90), (214.60, 61.75, 90),   # south-west, between R411 and R412 / Q401
                         (214.60, 62.00, 90)],
               'TP414': [(213.00, 44.00, 0)],                        # east of the pad, below C451
               'TP413': [(217.00, 63.95, 0), (217.05, 63.90, 0),     # south-west of the pad, between C417 and D403
                         (217.10, 63.90, 0)]}


def _crt(blk, ref):
    fp = blk.board.fp(blk.ref(ref))
    fp.BuildCourtyardCaches()
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    return (pg.TO_MM(bb.GetLeft()), pg.TO_MM(bb.GetTop()), pg.TO_MM(bb.GetRight()), pg.TO_MM(bb.GetBottom()))


def draw_silk(blk, cx):
    """Ruling P5 / S16 texts at the jack and the fan header, references of ICs, connectors, inductors, the FET,
    diodes and the LED, and every test pad with its reference and net name; 0402 / 0603 passives keep their
    reference on F.Fab.  Each text goes to the first candidate spot that clears pads and other silkscreen."""
    sk = pg.Silk(blk, (204.05, 34.05, 239.80, 104.80), circles=[(HOLE[0], HOLE[1], HOLE_R)])
    # 1. the two ruling texts: P5 just north of the jack body, S16 along the west side of the fan header
    j = _crt(blk, 'J401')
    sk.group('J401 P5', [('text', JACK_SILK)],
             [[(228.40 - dx, j[1] - 0.90 - dy, 0, 'center')] for dy in (0.0, 0.05, 0.1) for dx in (0.0, 0.4, 0.8)])
    f = _crt(blk, 'J402')
    sk.group('J402 S16', [('text', FAN_SILK)],
             [[(f[0] - 1.50 + dx, f[3] + 2.60 - 14.50 - dy, 90, 'center')] for dy in (0.0, 0.5, 1.0, 1.5)
              for dx in (0.0, -0.1)])
    # 2. IC references, 3. test pads (reference + net name, else net name only), 4. other references
    def part(ref, rmax=7.0):
        c = _crt(blk, ref)
        cxp, cyp = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        rr = rmax + max(c[2] - c[0], c[3] - c[1]) / 2
        pts = pg.scan(cxp, cyp, rr, 0.25, keep_out=c)
        cands = [[(x, y, 0, 'center')] for x, y in pts] + [[(x, y, 90, 'center')] for x, y in pts]
        sk.group(ref, [('ref', ref)], cands)
    for ref in ('U401', 'U402', 'U404'):
        if ref == 'U401':                                        # south of the divider, keeps TP405's side free
            sk.group(ref, [('ref', ref)], [[(U1_AT[0] - 0.30 + dx, U1_AT[1] + 8.00, 0, 'center')] for dx in (0, -0.5, 0.5)])
        if ref == 'U404':                                        # south-west of the LDO: TP414 / its label east
            sk.group(ref, [('ref', ref)], [[(LDO_AT[0] - 2.05, LDO_AT[1] + 2.95, 0, 'center')]])
        if ref not in sk.placed:
            if ref in sk.failed:
                sk.failed.remove(ref)
            part(ref)
    for ref, net in TP_NET.items():
        t = blk.pad(ref, 1)
        if ref in TP_LABEL_AT:                                   # pads whose 5 mm scan finds no room (phase 3d)
            if sk.group(ref + ' net only', [('text', net)], [[(x, y, r, 'center')] for x, y, r in TP_LABEL_AT[ref]]):
                continue
            sk.failed.remove(ref + ' net only')
        pts = pg.scan(t.x, t.y, 5.0, 0.25, keep_out=(t.x - 1.0, t.y - 1.0, t.x + 1.0, t.y + 1.0))
        rr = max(t.w, t.h) / 2 + 0.75                            # beside the pad first: right, left, above, below
        side = [(t.x + rr + 2.6, t.y), (t.x - rr - 2.6, t.y), (t.x, t.y - rr - 0.9), (t.x, t.y + rr + 0.9),
                (t.x, t.y + rr + 0.70), (t.x, t.y - rr - 0.70)]
        pts = side + pts
        if not sk.group(ref, [('ref', ref), ('text', net)],
                        [[(x, y - 0.85, 0, 'center'), (x, y + 0.85, 0, 'center')] for x, y in pts]):
            sk.failed.remove(ref)                                # fall back: net name only, reference on F.Fab
            sk.group(ref + ' net only', [('text', net)], [[(x, y, 0, 'center')] for x, y in pts] +
                     [[(x, y, 90, 'center')] for x, y in pts])
    d3 = _crt(blk, 'D403')
    sk.group('D403', [('ref', 'D403')], [[((d3[0] + d3[2]) / 2 + dx, d3[3] + 1.10, 0, 'center')] for dx in (0.4, 0.6, 0.8)])
    for ref in SILK_REFS:
        if ref not in sk.placed:
            if ref in sk.failed:
                sk.failed.remove(ref)
            part(ref, 4.0)
    cx.rep['silk_failed'] = list(sk.failed)
    cx.rep['silk_diag'] = {k: v for k, v in getattr(sk, 'diag', {}).items() if k in sk.failed}
    cx.rep['silk_placed'] = sorted(sk.placed)


# ============================================================================ build
def build(blk, route=True):
    assert (blk.tf.ox, blk.tf.oy, blk.tf.rot) == (0.0, 0.0, 0), 'power block is written in board coordinates'
    cx = pg.Ctx(blk)
    place_input(blk)
    place_buck1(blk)
    place_ldo(blk)
    place_buck2(blk)
    place_misc(blk)
    place_tests(blk)
    draw_input(blk, cx)
    draw_buck1(blk, cx)
    draw_vmid(blk, cx)
    draw_ldo(blk, cx)
    draw_ties(blk, cx)
    vr31 = draw_vin_l4(blk, cx)
    draw_buck2(blk, cx, vr31)
    draw_misc(blk, cx)
    draw_stitch(blk, cx)
    draw_silk(blk, cx)
    return cx.rep
