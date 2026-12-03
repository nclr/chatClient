"""Placement tables and hand-drawn critical copper of the tuner cell (helper of blocks/cell.py).

All coordinates are cell-local (cell.py).  Two anchors: U_RTL (U1102 centre, rotation 0) and U_TUN
(U1101 centre, rotation 180).  Every table entry below is an offset from one of them or from a
pad; absolute numbers are used only for the decreed ports and for the groups at the cell edges.

Pin geometry used throughout (from the footprints, cell frame):
  U1102 (QFN-48, 0.4 mm): land ends at U +/- 3.35; top pins 37..48 at x = Ux + 2.2 - 0.4 (p - 37)
  U1101 (QFN-24, 0.5 mm, rotated 180): land ends at T +/- 2.375; top pins 7..12 at x = Tx + 1.25 - 0.5 (p - 7),
  left pins 13..18 at y = Ty - 1.25 + 0.5 (p - 13), right pins 6..1 at y = Ty - 1.25 .. + 1.25,
  bottom pins 19..24 at x = Tx - 1.25 + 0.5 (p - 19)
"""
SQ2 = 2 ** 0.5
U_RTL = (19.20, 9.00)
U_TUN = (16.75, 23.00)
RF_X = 20.00


def R(dx, dy):
    """Point relative to the RTL2832U centre."""
    return (round(U_RTL[0] + dx, 4), round(U_RTL[1] + dy, 4))


def T(dx, dy):
    """Point relative to the R860 centre."""
    return (round(U_TUN[0] + dx, 4), round(U_TUN[1] + dy, 4))


# ----------------------------------------------------------------------------- RF input network
# L1101 (8.2 nH): pad 2 on top (TUN_RFIN), pad 1 below (RF_B); C1102 (330 pF): pad 2 on top (RF_B);
# C1101 (10 nF): pad 2 on top (RF_A), pad 1 at the port (RF_T1).  Courtyards touch (0.895 + 0.955,
# 0.955 + 0.955).  D1101 (BAV99) beside the RF_A node, pad 3 towards the line, pads 1 / 2 to GND.
L1_Y = U_TUN[1] + 4.25           # L1101 pad 2 centre lands exactly on the 45 degree line from pin 24
C2_Y = L1_Y + 1.85
C1_Y = C2_Y + 1.95


def rf_positions():
    c2_1 = C2_Y + 0.48
    c1_2 = C1_Y - 0.48
    return {'L1101': (RF_X, L1_Y, 90), 'C1102': (RF_X, C2_Y, 90), 'C1101': (RF_X, C1_Y, 90),
            'D1101': (RF_X + 2.50, round(round((c2_1 + c1_2) / 2 / 0.05) * 0.05, 2), 180)}


# ----------------------------------------------------------------------------- placement tables
# ref: (x, y, rot) in absolute cell coordinates, computed from the anchors
def table():
    t = {}
    # ---- R860 left side (pins 13..18): fan-out targets 1.1 mm apart, parts in column A (x = Tx - 4.15)
    xa = U_TUN[0] - 4.15
    t['R1106'] = (xa, U_TUN[1] - 1.85, 180)        # IF_P 220 R (pin 13), pad 1 facing the R860
    t['C1108'] = (xa, U_TUN[1] + 1.45, 180)        # VDD_PLL 100 nF (pin 17)
    t['C1104'] = (xa, U_TUN[1] + 2.55, 180)        # VCC 100 nF (pin 18)
    # pins 14 (TUN_VAGC) and 15 (CP) run on through column A to column B
    xb = U_TUN[0] - 6.20
    t['C1119'] = (xb, U_TUN[1] - 1.25, 90)         # TUN_VAGC 100 nF, pad 1 below on the VAGC lane
    t['C1111'] = (xb, U_TUN[1] + 0.85, 270)        # CP 330 pF, pad 1 on top on the CP lane
    t['R1110'] = (xb - 1.70, U_TUN[1] - 0.75, 0)   # AGC_OD (pad 1) -> TUN_VAGC (pad 2, on the lane)
    t['R1109'] = (xb - 3.70, U_TUN[1] - 0.75, 0)   # +3V3_TUN (pad 1) -> AGC_OD (pad 2)
    t['R1102'] = (xb - 1.70, U_TUN[1] + 0.35, 180)  # CP (pad 1, on the lane) -> CP_RC
    t['C1112'] = (xb - 3.25, U_TUN[1] + 0.85, 270)  # CP_RC 6.8 nF
    # ---- R860 top side: IF_N, VCC (oscillator), CLK, crystal
    t['R1107'] = (U_TUN[0] - 3.35, U_TUN[1] - 2.95, 180)   # IF_N 220 R at the end of the pin-12 escape
    t['C1106'] = (U_TUN[0] - 3.25, U_TUN[1] - 5.60, 90)    # VCC pin 11 100 nF, pad 1 below
    t['R1103'] = (U_TUN[0] + 0.10, U_TUN[1] - 3.80, 270)   # 0 R pin 9 (pad 2, below) -> XTAL_Y (pad 1)
    t['Y1101'] = (U_TUN[0] + 1.05, U_TUN[1] - 6.60, 0)     # crystal: pad 1 (XTAL_Y) above R1103
    t['C1114'] = (U_TUN[0] - 1.85, U_TUN[1] - 5.70, 270)   # 27 pF XTAL_Y, left of crystal pad 1 (B8: 0.20 left for the guard)
    t['R1120'] = (U_TUN[0] + 3.75, U_TUN[1] - 6.40, 270)   # 0 R XTAL_I (pad 2, below) -> XTAL_YI
    t['C1113'] = (U_TUN[0] + 5.15, U_TUN[1] - 6.95, 0)     # 27 pF XTAL_YI, pad 1 left, right of R1120
    t['C1116'] = (U_TUN[0] - 2.45, U_TUN[1] - 7.75, 90)    # 10 nF TUN_CLK (pad 1, below) -> RTL_XI
    t['R1104'] = (9.60, 15.20, 0)                           # TCXO supply (DNP); Y_P4 reaches it on L4
    t['C1115'] = (9.60, 16.30, 180)                         # TCXO decoupling (DNP), pad 1 right
    # ---- R860 right side (pins 1..6) and the tuner I2C
    t['C1109'] = T(3.60, -0.15) + (0,)                    # DET1 1 uF (pin 4), courtyard just above C1105's
    t['C1110'] = (U_TUN[0] + 5.60, U_TUN[1] - 0.75, 0)  # DET2 100 nF (pin 5), second column
    # VCC pin 2 100 nF at the pin (ruling V13): vertical, pad 1 on top on the pin-2 line (0.97 mm from the
    # land end; its silk 0.15 mm clear of the R860 pin-1 mark), GND pad 2 below with its own via under it; the feed
    # from C1107 joins the pin-2 line right of the cap (cell_route, XF_TUN)
    t['C1105'] = T(3.65, 1.25) + (270,)
    # TUN_SDA row (y = Ty - 2.85, from pin 7) with its parts above it; TUN_SCL row (y = Ty - 1.75,
    # from pin 6) with its parts below it, right of C1110 / C1105
    t['C1121'] = (21.40, U_TUN[1] - 3.35, 90)              # TUN_SDA 33 pF, pad 1 below on the row
    t['R1114'] = (22.45, U_TUN[1] - 3.35, 270)             # TUN_SDA pull-up, pad 2 below on the row
    t['R1112'] = (24.00, U_TUN[1] - 2.85, 180)             # TUN_SDA (pad 2, left) -> T_SDA (pad 1)
    t['C1120'] = (23.90, U_TUN[1] - 1.25, 270)             # TUN_SCL 33 pF, pad 1 on top on the row
    t['R1113'] = (24.95, U_TUN[1] - 1.25, 90)              # TUN_SCL pull-up, pad 2 on top on the row
    t['R1111'] = (26.60, U_TUN[1] - 1.75, 180)             # TUN_SCL (pad 2, left) -> T_SCL (pad 1)
    t['R1108'] = (11.40, 13.00, 0)                         # IF shunt site (DNP) across the IF pair
    t['FB1101'] = (28.60, 22.40, 180)                       # +3V3 (pad 1, right) -> +3V3_TUN (pad 2)
    t['C1107'] = (28.60, 24.10, 0)                          # +3V3_TUN 10 uF, pad 1 left
    # ---- R860 bottom side: tracking filter and pin 23
    t['C1103'] = (U_TUN[0] + 0.85, U_TUN[1] + 3.60, 270)   # TUN_VCC23 10 nF under pin 23 (pad 1 on top)
    t['R1101'] = (U_TUN[0] + 1.90, U_TUN[1] + 4.20, 90)    # +3V3_TUN (pad 1, below) -> TUN_VCC23 (pad 2)
    t['L1103'] = (U_TUN[0] - 1.00, U_TUN[1] + 3.40, 180)   # TF1N (pad 1 <- pin 21) / TF2N (pad 2 <- pin 19)
    t['L1102'] = (U_TUN[0] - 0.40, U_TUN[1] + 5.30, 180)   # TF1P (pad 1 <- pin 22) / TF2P (pad 2 <- pin 20)

    # ---- RTL2832U top (ruling B1): pin 42 straight up into C1140, which sits beside the USB pair
    # with its pad 1 reaching into ESCAPE_U1102; pins 43 / 44 / 46 fan up-left to a row of
    # 0402s at 0.95 mm pitch (courtyards 0.92) whose GND pads join the T9 ring, pin 47's cap stands
    # at the pin (phase 3d, V13); pin 48 (R12K)
    # leaves left along the land end to R1117.  Each boxed-in supply cap is fed through a via on
    # its pin route (L4 to the bead / bulk cap): see cell_route.draw, "RTL2832U top".
    ytop = U_RTL[1] - 6.05                                    # 2.95: beads and bulk caps further left
    yrow = U_RTL[1] - 6.70                                    # 2.30: the fan row (pad 2 top 0.04 from the ring)
    for ref, dx in (('C1128', -1.20), ('C1135', -2.15), ('C1141', -3.10), ('C1127', -5.00)):
        t[ref] = (round(U_RTL[0] + dx, 4), yrow, 90)         # pad 1 below, facing the pin
    # pin 47's +1V2_ADC 100 nF at the pin (ruling V13, phase 3d): out of the row into the corner left of
    # the pin row, horizontal with pad 1 right on the pin-47 line (pad edge 1.06 mm from the land, body
    # 1.05 mm from the QFN body); its slot in the row is free for the ring via at local x 15.0 (V7)
    t['C1136'] = R(-3.40, -4.30) + (180,)
    t['C1140'] = R(-0.05, -5.00) + (90,)                      # +1V2_USB 100 nF at pin 42, pad 1 below
    t['R1117'] = R(-5.15, -4.15) + (90,)                      # R12K 10 k: pad 1 (R12K) below, GND on top
    t['C1139'] = (10.65, ytop, 90)                            # +1V2_USB 2.2 uF
    t['FB1106'] = (9.60, ytop, 90)                            # +1V2 -> +1V2_USB
    t['FB1103'] = (12.30, ytop + 2.05, 0)                     # +3V3 -> +3V3_ADC
    t['FB1104'] = (9.80, ytop + 2.05, 0)                      # +1V2 -> +1V2_ADC
    t['C1134'] = (9.80, ytop + 3.15, 0)                       # +1V2_ADC 2.2 uF
    t['R1118'] = R(2.10, -4.55) + (270,)                      # IRRC pull-up, pad 2 below on pin 38
    # ---- RTL2832U left: ADC coupling, PLL rail, XI / XO, pin 12
    t['C1117'] = R(-4.55, -2.70) + (0,)                       # IFP_F (pad 1) -> ADC_IP (pad 2, pin 1)
    t['C1118'] = R(-4.55, -1.65) + (0,)                       # IFN_F -> ADC_IN (pin 2)
    t['C1138'] = R(-4.55, -0.40) + (180,)                     # +1V2_PLL 100 nF (pin 7)
    t['FB1105'] = (9.80, U_RTL[1] + 0.30, 0)                  # +1V2 -> +1V2_PLL
    t['C1137'] = (9.80, U_RTL[1] + 1.40, 0)                   # +1V2_PLL 2.2 uF
    t['R1105'] = R(-4.90, 1.50) + (90,)                       # 1 M: XI (pad 1, below) / XO (pad 2)
    t['C1130'] = R(-4.20, 3.95) + (270,)                      # +1V2 100 nF (pin 12)
    # ---- RTL2832U bottom
    t['C1125'] = R(-1.65, 4.55) + (270,)                      # +3V3_RTL 100 nF (pin 14)
    t['C1131'] = R(1.70, 4.60) + (270,)                       # +1V2 100 nF (pins 20 / 23 FB), pad 1 on top
    # ---- RTL2832U right: supply pins, ENSWREG straps, switcher
    t['C1124'] = R(4.55, 2.30) + (0,)                         # +3V3_RTL 100 nF at pins 25 / 26
    t['C1132'] = R(4.45, 0.50) + (90,)                        # +1V2 100 nF (pin 28), vertical: lane runs on
    t['C1126'] = R(5.00, -0.95) + (0,)                        # +3V3_RTL 100 nF (pin 33)
    t['C1133'] = R(5.00, -2.45) + (90,)                       # +1V2 100 nF (pin 34), vertical: lane runs on (V13: 1.4 mm)
    t['R1121'] = (31.20, 11.20, 0)                            # +3V3_RTL (pad 1) -> ENSWREG (pad 2); L4 from pin 27
    t['R1122'] = (31.20, 12.25, 180)                          # ENSWREG (pad 1, right) -> GND, DNP
    t['C1123'] = (28.60, 10.95, 0)                            # +3V3_RTL 10 uF (switcher input, via L4)
    t['L1104'] = R(6.30, 5.00) + (0,)                         # 4.7 uH: SW_LX pad 1 (left), +1V2 pad 2
    t['C1129'] = R(9.20, 5.25) + (90,)                        # +1V2 22 uF: pad 1 below, GND pad 2 on top
    t['FB1102'] = R(9.40, 0.35) + (180,)                      # +3V3 (pad 1, right) -> +3V3_RTL
    t['R1115'] = (35.80, 21.35, 0)                            # EE_SCL pull-up (with the EEPROM)
    t['R1116'] = (35.80, 20.30, 0)                            # EE_SDA pull-up
    # ---- USB edge, right of the pair: LDO, LED
    # (ruling V9, phase 3d: the bodies of C1146 / C1143 / C1145 stand >= 1.05 mm from the LDO body)
    t['U1104'] = (25.50, 3.60, 270)        # LDO: EN bottom-left, IN bottom-right, OUT top-right
    t['C1146'] = (23.20, 4.40, 270)        # 1 nF at EN (pin 4, ruling S14); PWR_EN passes pad 1 (top)
    t['C1143'] = (26.15, 6.15, 270)        # VMID_C 100 nF at IN (pad 1 on top)
    t['FB1107'] = (28.20, 4.60, 180)       # VMID (pad 1, right: vias to L3) -> VMID_C (pad 2)
    t['C1142'] = (28.20, 7.00, 270)        # VMID_C 10 uF
    t['C1145'] = (28.05, 2.60, 0)          # +3V3_T1 100 nF at OUT
    t['C1144'] = (30.75, 2.70, 0)          # +3V3_T1 10 uF
    t['TP1101'] = (33.60, 2.70, 0)         # +3V3_T1 test pad (ruling V10): bare 1 mm pad on the trunk corner
    t['D1102'] = (36.20, 3.00, 0)          # in-use LED (pad 1 = K -> GPIO4)
    t['R1119'] = (36.20, 4.60, 180)        # LED series resistor
    t['U1103'] = (34.20, 26.50, 0)         # EEPROM site (DNP), out of the way
    t['C1122'] = (36.60, 22.90, 0)         # EEPROM decoupling (DNP)
    return {k: (round(v[0], 4), round(v[1], 4), v[2]) for k, v in t.items()}


SILK_REF = ('U1101', 'U1102', 'U1103', 'U1104', 'Y1101', 'D1101', 'D1102', 'L1104')


# ----------------------------------------------------------------------------- drawing helpers
def fan(blk, net, pad, out, side, shift, end, width=None, neck=False):
    """Escape a fine-pitch pad straight out by ``out`` beyond the pad end, then 45 degrees
    sideways by ``shift`` (``side`` +1 / -1 = to the left / right of the escape direction), then
    straight on to ``end`` (a point, or a distance beyond the bend along the escape direction)."""
    p0 = pad.xy
    p1 = pad.end(out)
    lx, ly = pad.uy * side, -pad.ux * side            # unit vector to the left (side=+1) of the escape
    p2 = (round(p1[0] + pad.ux * shift + lx * shift, 6), round(p1[1] + pad.uy * shift + ly * shift, 6))
    pts = [p0, p1, p2] if shift else [p0, p1]
    if isinstance(end, (int, float)):
        pts.append((round(pts[-1][0] + pad.ux * end, 6), round(pts[-1][1] + pad.uy * end, 6)))
    elif end is not None:
        pts.append(end)
    if neck:
        return blk.neck(net, pts, width or 0.2)
    return blk.track(net, pts, width)


def draw_rf(blk):
    """RF input: RF_T1 (port -> C1101.1) and TUN_RFIN (R860 pin 24 -> L1101.2) as 0.14 mm RF75
    tracks; the two short internal nodes RF_A_T1 (C1101.2 / D1101.3 / C1102.1) and RF_B_T1
    (C1102.2 / L1101.1) as small copper zones (see the report: "RF75 to RF75" (1.5 mm track to
    track) cannot be met by two tracks at the two ends of a 0402 series part)."""
    rep = {}
    p24 = blk.pad('U1101', 24)
    l1_2 = blk.pad('L1101', 2)
    c1_1 = blk.pad('C1101', 1)
    # TUN_RFIN: from inside pin 24 (0.55 mm in from its outer end) at 45 degrees down-right, away
    # from pin 23, straight into the centre of L1101 pad 2
    a = (p24.x, round(p24.y + p24.length / 2 - 0.55, 4))
    dx = l1_2.x - a[0]
    assert abs((l1_2.y - a[1]) - dx) < 1e-6, ('TUN_RFIN is not 45 degrees', a, l1_2.xy)
    blk.track('TUN_RFIN_T1', [a, l1_2.xy])
    blk.track('RF_T1', [c1_1.xy, (RF_X, 33.0)])
    rep['TUN_RFIN_mm'] = round(SQ2 * dx, 3)
    rep['RF_T1_mm'] = round(33.0 - c1_1.y, 3)
    l1_1, c2_2, c2_1, c1_2, d3 = (blk.pad('L1101', 1), blk.pad('C1102', 2), blk.pad('C1102', 1),
                                  blk.pad('C1101', 2), blk.pad('D1101', 3))
    w = 0.25
    blk.zone('RF_B_T1', 'F.Cu', [(RF_X - w, l1_1.y - 0.05), (RF_X + w, l1_1.y - 0.05),
                                 (RF_X + w, c2_2.y + 0.05), (RF_X - w, c2_2.y + 0.05)],
             priority=20, clearance=0.40, connect='solid', min_width=0.15, name='cell:RF_B node')
    yb0, yb1 = d3.y - 0.22, d3.y + 0.22
    blk.zone('RF_A_T1', 'F.Cu', [(RF_X - w, c2_1.y - 0.05), (RF_X + w, c2_1.y - 0.05), (RF_X + w, yb0),
                                 (d3.x - 0.30, yb0), (d3.x - 0.30, yb1), (RF_X + w, yb1),
                                 (RF_X + w, c1_2.y + 0.05), (RF_X - w, c1_2.y + 0.05)],
             priority=20, clearance=0.40, connect='solid', min_width=0.15, name='cell:RF_A node')
    for n in ('1', '2'):                               # two ground vias at the shunt element
        p = blk.pad('D1101', n)
        blk.via('GND', p.end(0.10 + 0.225 + 0.05))
    return rep


USB_NECK_TOP = 4.05           # local y where the 0.20 / 0.15 neck of the pair ends (see draw_usb)


def draw_usb(blk):
    """USB pair from U1102 pads 40 (P) / 41 (N) straight to the decreed port (x 20.24 / 19.76).

    Drawn by hand (not blk.diffpair) because of ruling B1 at pin 42: the lines leave the lands as the
    spec 05 2.3 neck-down, 0.20 mm wide with a 0.15 mm gap (centres 0.175 mm either side of x = 20.00,
    inside the 0.20 mm lands), and stay necked up to y = USB_NECK_TOP, so that the +1V2_USB escape of
    pin 42 (0.20 mm at x 19.40) and C1140 beside it keep the 0.20 mm Power clearance; then one 45 degree
    jog of 0.065 mm to the 0.28 / 0.20 mm pair (centres 19.76 / 20.24) that runs straight to the port.
    The jog and the 0.28 mm line do not touch ESCAPE_U1102 (top at y 4.405), so the rule file checks them
    against the pin-42 track in full: 0.50 mm needs the jog at y <= 4.09.  Neck length beyond the land
    end 1.60 mm + 0.09 mm jog (spec 05 2.3 allows 2 mm).  The two lines are mirror images: equal length,
    skew 0."""
    dp, dm = blk.pad('U1102', 40), blk.pad('U1102', 41)
    mid_x = round((dp.x + dm.x) / 2, 6)
    half_n = (rules_neck_w() + rules_neck_gap()) / 2            # 0.175
    half_w = 0.24                                              # (0.28 + 0.20) / 2
    y0 = round(dm.end(0)[1] + 0.10, 4)                         # start 0.10 inside the land's outer end
    yj = USB_NECK_TOP
    d = round(half_w - half_n, 4)                              # 0.065: the 45 degree jog
    rep = {'kind': 'diffpair (hand)', 'width': 0.28, 'gap': 0.20, 'neck_w': 0.20, 'neck_gap': 0.15}
    for net, s in (('USB_T1_N', -1), ('USB_T1_P', +1)):
        xn, xw = round(mid_x + s * half_n, 4), round(mid_x + s * half_w, 4)
        neck = [(xn, y0), (xn, yj), (xw, round(yj - d, 4))]
        blk.track(net, neck, 0.20)
        blk.track(net, [(xw, round(yj - d, 4)), (xw, 0.0)], 0.28)
        L = (y0 - yj) + d * SQ2 + (yj - d)
        rep['length_' + ('n' if s < 0 else 'p')] = round(L, 4)
    rep['skew'] = round(abs(rep['length_p'] - rep['length_n']), 4)
    rep['neck_length'] = round((y0 - yj) + d * SQ2, 4)
    rep['neck_beyond_land'] = round((y0 - 0.10 - yj) + d * SQ2, 4)
    rep['ok'] = rep['skew'] < 0.15 and rep['neck_beyond_land'] <= 2.0
    return rep


def rules_neck_w():
    from octopcb import rules
    return rules.USB_NECK_W


def rules_neck_gap():
    from octopcb import rules
    return rules.USB_NECK_GAP
