"""Power block (docs/ARCHITECTURE.md 7.1 zone 'Power': x 204-240, y 34-105; rulings P1-P6, S8, S15, S16, S23).

Frame: the block is instantiated once at the board origin, unrotated: LOCAL = BOARD coordinates (mm, y down).

Power flow (design/sheets/power.py, docs/footprints/power.md):
  J401 (DC jack, right edge, axis y = 78) -> L403 common-mode choke (west of the jack, input pins facing it) ->
  F401 fuse -> Q401 reverse-polarity P-FET (input column at the west side of the zone, flowing north) -> D401
  TVS / C403 -> FB401 -> VIN_PROT strip (L1) -> BUCK1 west input, C412, and the L4 VIN_PROT trunk (C404 bulk,
  BUCK1 east input, BUCK2, fan, LED).
  BUCK1 (top): U401 LM61460 below L401; SW pad 10 points north straight into L401's SW land; VMID land at the
  top, VMID bus east with the 2 x 4 x 22 uF bank, power vias into the L3 VMID plane at the east end of the bus.
  The layout follows the LM61460 data sheet example (fig. 11-2) in the same orientation: CIN_HF at both
  VIN/PGND pairs, CBOOT / RBOOT west of pins 13/14 with the SW connection under the package between pins 12 and
  13, CVCC under pins 2/3, the feedback divider under pin 4, sense taken at the east end of the bank.
  U404 TLV75733P (hub LDO, VMID -> +3V3) in the top-left corner; +3V3 leaves on L3 at the west border.
  BUCK2 (bottom): U402 TPS62933F as in its data sheet example (fig. 12-2): input caps west of pins 3/4, L402
  south, boot parts east of pins 5/6, SS and the feedback divider north-east; +5V5_PRE to the port (206, 103)
  on L4.  J402 fan header bottom right, below the jack.

Every position derives from a handful of anchors (J401, L401, U401, U402, U404, Q401); the parts of a
regulator are placed relative to its IC centre and its pins.  Helper module (same directory): power_geo.py.
"""
import importlib.util
from pathlib import Path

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

V3_PORT = (204.0, 39.70)           # +3V3 on L3 into the corridor's +3V3 plane (task: about (204, 40))
PRE_PORT = (206.0, 103.0)          # +5V5_PRE on L4 towards the RF zone (task: about (206, 103))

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

PORTS = [
    dict(name='+3V3', net=V3, x=V3_PORT[0], y=V3_PORT[1], layer='In2.Cu', dir='W'),
    dict(name='+5V5_PRE', net=PRE, x=PRE_PORT[0], y=PRE_PORT[1], layer='B.Cu', dir='W'),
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
TEST_PARTS = ['TP401', 'TP402', 'TP403', 'TP404', 'TP405', 'TP406', 'TP408', 'TP409', 'TP410', 'TP411', 'TP412',
              'TP422']


def parts():
    return INPUT_PARTS + BUCK1_PARTS + LDO_PARTS + BUCK2_PARTS + TEST_PARTS


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


# ---------------------------------------------------------------------------- anchors
JACK_AT = (226.30, 78.00)          # J401 pad 1 (centre pin); rot 90: body front face (fab y 13.70) on x = 240
L401_AT = (221.50, 44.70)          # rot 90: VMID land north, SW land south; courtyard x 214.905-228.095
U401_AT = (221.50, 55.30)          # rot 90: SW pad 10 points north; C414 / C413 courtyards touch L401's
BANK_X = [229.30, 231.70, 234.10, 236.50]     # 2 x 4 x 22 uF east of the VMID land, courtyards touching
L403_AT = (214.40, 76.50)          # rot 180: input (pins 1, 2) east towards the jack, output west
Q401_AT = (208.20, 64.10)          # rot 270: drain tab south (towards F401), leads north (S west, G east)
C404_AT = (217.30, 67.00)          # VIN_PROT bulk between the input column and BUCK1
U402_AT = (215.50, 88.50)          # rot 0: TI orientation, L402 south of it
LDO_AT = (209.55, 40.00)           # U404 rot 0: OUT west towards the +3V3 port, IN east
FAN_AT = (231.00, 87.60)           # J402 pin 1; rot 0: pins on a horizontal line below the jack
SPOT_A = (204.0, 43.0, 207.0, 47.0)    # kept free for the integrator's VMID taps (top cell row)
SPOT_B = (204.0, 80.5, 208.0, 92.0)    # kept free for the integrator's VMID taps (bottom cell row)
STRIP_X = (212.00, 214.25)         # L1 VIN_PROT strip from FB401 to BUCK1's west input and C412
TRUNK_X = 213.10                   # L4 VIN_PROT trunk (vertical part) and its strip vias
STRAP_Y = 64.00                    # L4 VIN_PROT strap to BUCK1's east input (horizontal part)
STRAP_X = 230.50                   # ... and its vertical part
TRUNK_W, STRAP_W = 2.0, 2.0


def P(blk, ref, num):
    return blk.pad(ref, num)


def U1(dx, dy):
    """Point relative to the U401 centre."""
    return (round(U401_AT[0] + dx, 4), round(U401_AT[1] + dy, 4))


def U2(dx, dy):
    """Point relative to the U402 centre."""
    return (round(U402_AT[0] + dx, 4), round(U402_AT[1] + dy, 4))


# ============================================================================ placement
def place_input(blk, cx):
    jx, jy = JACK_AT
    blk.place('J401', jx, jy, 90, ref_text='hide')
    lx, ly = L403_AT
    blk.place('L403', lx, ly, 180, ref_text='hide')
    # C401 / C402 straddle the VIN_JACK (south) / GND_JACK (north) line east of L403, lands 3.0 mm from J401.1
    blk.place('C401', lx + 5.55, ly, 90)
    blk.place('C402', lx + 7.10, ly, 90)
    qx, qy = Q401_AT
    blk.place('Q401', qx, qy, 270, ref_text='hide')
    blk.place('F401', qx, qy + 8.70, 90, ref_text='hide')           # courtyard touches Q401's
    blk.place('D402', qx, qy - 7.25, 0, ref_text='hide')            # between the two leads (K -> S, A -> G)
    blk.place('R401', qx + 2.90, qy - 7.15, 90)                     # RP_GATE south (to G), GND north
    blk.place('D401', qx, qy - 11.30, 0, ref_text='hide')
    blk.place('C403', qx + 0.05, qy - 14.40, 0)                     # at D401: VIN_RP west, GND east
    blk.place('FB401', qx + 0.80, qy - 16.50, 0, ref_text='hide')
    blk.place('C404', *C404_AT, 0, ref_text='hide')
    fx, fy = FAN_AT
    blk.place('J402', fx, fy, 0, ref_text='hide')
    blk.place('R403', fx - 5.30, fy, 0)                             # FAN_V land 3.0 mm from J402 pin 1
    blk.place('R402', 233.00, 67.00, 270)                           # VIN_PROT north, LED_A south
    blk.place('D403', 235.55, 67.825, 180, ref_text='hide')         # anode west (to R402), cathode east


def place_buck1(blk, cx):
    blk.place('L401', *L401_AT, 90, ref_text='hide')
    blk.place('U401', *U401_AT, 90, ref_text='hide')
    # input capacitors at both VIN/PGND pin pairs (GND north, VIN south), 1.0 mm body gap to the package
    blk.place('C414', *U1(-3.20, -1.50), 90)
    blk.place('C413', *U1(+3.20, -1.50), 90)
    blk.place('C412', 213.55, 59.60, 270)                    # west bulk on the VIN_PROT strip (VIN north)
    blk.place('C411', *U1(+8.30, -1.30), 90)                 # east bulk behind C413
    # boot: R411 at pins 13/14 (RBOOT north), C415 outside it (SW north, CBOOT south)
    blk.place('R411', *U1(-3.15, +1.85), 270)
    blk.place('C415', *U1(-4.70, +1.55), 270)
    # VCC / AGND, BIAS, feedback divider, RT, EN (south and east of the package)
    blk.place('C416', *U1(-0.15, +3.75), 0)                  # VCC west, AGND east
    blk.place('C417', *U1(-2.50, +5.00), 270)                # BIAS north, GND south
    blk.place('R412', *U1(-1.15, +5.60), 90)                 # BIAS north, VMID south
    blk.place('R417', *U1(+1.95, +4.20), 270)                # FB north, GND south
    blk.place('R416', *U1(+3.00, +4.20), 90)                 # FB north, VMID south
    blk.place('R418', *U1(+4.05, +4.20), 90)                 # FB north, FF south
    blk.place('C418', *U1(+4.05, +6.15), 90)                 # FF north, VMID south
    blk.place('R413', *U1(+3.35, +1.30), 0)                  # RT west, GND east
    blk.place('R415', *U1(+5.10, +2.95), 270)                # EN north, GND south
    blk.place('R414', *U1(+6.60, +2.44), 180)                # EN west, VIN_PROT east
    land_y = L401_AT[1] - 5.625                              # VMID land centre
    for i, x in enumerate(BANK_X):
        blk.place(['C421', 'C422', 'C423', 'C424'][i], x, land_y - 2.675, 90)    # VMID pad south
        blk.place(['C425', 'C426', 'C428', 'C429'][i], x, land_y + 2.675, 270)   # VMID pad north
    blk.place('C427', L401_AT[0] + 4.70, 35.60, 90)          # 100 nF at the VMID land (VMID south)
    blk.place('R419', 207.60, 36.60, 90)                     # VMID_PG pull-up at the hub LDO (+3V3 south)


def place_ldo(blk, cx):
    x, y = LDO_AT
    blk.place('U404', x, y, 0, ref_text='hide')
    blk.place('C454', x - 2.25, y - 0.15, 270)               # +3V3 north at pin 1, GND south
    blk.place('C453', x - 3.80, y - 0.15, 270)
    blk.place('C452', x + 2.25, y - 0.15, 270)               # VMID_H north at pin 6, GND south
    blk.place('C451', x + 3.80, y - 0.15, 270)
    blk.place('FB403', x + 3.30, y - 3.10, 0)                # VMID west, VMID_H east


def place_buck2(blk, cx):
    blk.place('U402', *U402_AT, 0, ref_text='hide')
    blk.place('C432', *U2(-2.15, +1.05), 270)                # VIN north (pin 3), GND south (pin 4)
    blk.place('C431', *U2(-4.60, +1.05), 270)
    blk.place('L402', *U2(+2.70, +7.10), 270, ref_text='hide')   # SW land north, +5V5_PRE land south
    blk.place('R435', *U2(+2.35, +0.50), 180)                # BST west (pin 6), BSTC east
    blk.place('C433', *U2(+2.90, +1.80), 0)                  # SW west, BSTC east
    blk.place('C434', *U2(+4.55, -0.90), 90)                 # SS south, GND north
    blk.place('R433', *U2(+0.90, -3.40), 90)                 # +5V5_PRE south, FBT north
    blk.place('R436', *U2(+1.95, -3.40), 270)                # FBT north, FB south
    blk.place('R434', *U2(+3.00, -3.40), 90)                 # FB south, GND north
    blk.place('C435', *U2(+0.80, -1.90), 0)                  # DNP feed-forward: +5V5_PRE west, FB east
    blk.place('R432', *U2(-1.65, -2.30), 90)                 # EN south, GND north
    blk.place('R431', *U2(-3.15, -1.85), 0)                  # VIN_PROT west, EN east
    blk.place('C436', *U2(-3.50, +10.10), 180)               # +5V5_PRE east, GND west
    blk.place('C437', *U2(-3.50, +12.50), 180)
    blk.place('C438', *U2(+0.80, +12.70), 0)                 # +5V5_PRE west, GND east


def place_tests(blk, cx):
    blk.place('TP401', 220.50, 81.00, 0, ref_text='hide')   # VIN_JACK
    blk.place('TP402', 205.40, 49.40, 0, ref_text='hide')   # VIN_RP
    blk.place('TP403', 213.20, 51.50, 0, ref_text='hide')   # VIN_PROT (on the strip)
    blk.place('TP404', 223.50, 35.60, 0, ref_text='hide')   # VMID (on the VMID land)
    blk.place('TP405', 209.60, 35.40, 0, ref_text='hide')   # VMID_PG
    blk.place('TP406', 216.20, 103.35, 0, ref_text='hide')  # +5V5_PRE
    blk.place('TP408', 205.75, 36.75, 0, ref_text='hide')   # +3V3
    blk.place('TP409', 214.95, 56.10, 0, ref_text='hide')   # B1_SW (next to C415's SW land)
    blk.place('TP410', 232.20, 60.00, 0, ref_text='hide')   # GND near BUCK1
    blk.place('TP411', 212.50, 43.20, 0, ref_text='hide')   # GND near the hub LDO
    blk.place('TP412', 209.00, 96.00, 0, ref_text='hide')   # GND near BUCK2
    blk.place('TP422', 227.20, 97.80, 90, ref_text='hide')  # GND loop, converter area


# ============================================================================ build
def build(blk, route=True):
    assert (blk.tf.ox, blk.tf.oy, blk.tf.rot) == (0.0, 0.0, 0), 'power block is written in board coordinates'
    cx = pg.Ctx(blk)
    place_input(blk, cx)
    place_buck1(blk, cx)
    place_ldo(blk, cx)
    place_buck2(blk, cx)
    place_tests(blk, cx)
    return cx.rep
