"""Hand-drawn copper of the tuner cell (helper of blocks/cell.py): pin escapes at the two QFNs,
crystal, clock, IF pair, the 1.2 V switcher loop and FB, and the LDO.  Everything is computed from
pad positions (blk.pad) so that the drawing follows the placement table of cell_geo.py.

Conventions: P(ref, pin) = pad centre; end(d) = point d beyond the pad's outer end.  45 degree
jogs only.  Power nets leave fine-pitch pins as 0.20 mm necks and widen where there is room.
"""
SQ2 = 2 ** 0.5
Y_P4_VIA = (15.35, 15.30)      # TCXO supply link (DNP option) drops to L4 here, left of the crystal
XF_TUN = 21.40                 # +3V3_TUN feed from C1107 rises at this x into the pin-2 line (right of C1105)


def _r(p):
    return (round(p[0], 4), round(p[1], 4))


def diag(p, dx, dy):
    """Point reached from p by a 45 degree move of |dx| = |dy|."""
    assert abs(abs(dx) - abs(dy)) < 1e-9, (dx, dy)
    return _r((p[0] + dx, p[1] + dy))


def draw_rtl_top(blk):
    """RTL2832U top row, pins 42..48 (ruling B1).  Cell-local geometry, U1102 at rotation 0:
    land outer ends at y = 5.65, pins at 0.40 mm pitch (48 at x 17.00 .. 42 at x 19.40), the USB pair
    necked at x 19.825 / 20.175 up to y 4.10 (cell_geo.draw_usb), ESCAPE_U1102 up to y 4.405.

    pin 42 +1V2_USB  0.20 mm straight up from the pad centre at x 19.40, 0.225 mm from the USB_N neck,
                     ending inside the bottom-right corner of C1140 pad 1 at y 4.65 (the whole track lies
                     inside ESCAPE_U1102: 1.40 mm, waived and counted by stats, limit 1.5 mm; it passes the
                     pad centre, so the router adds no escape stub of its own).  C1140 is fed
                     through a +1V2_USB via left of its pad 1 (L4 to C1139 / FB1106).
    pins 43, 44, 46  straight out, then 45 degrees up-left on parallel lines (x - y = 13.70, 13.13,
                     12.55: >= 0.40 mm centre to centre), then straight up into the row
                     C1128 / C1135 / C1141 (x 18.00 / 17.05 / 16.10).  The Power lines are 0.20 mm necks
                     up to their feed via and 0.30 mm after it; the feed vias (+3V3_ADC at C1128,
                     +1V2_ADC at C1135, at y 3.45: mask web >= 0.10 mm to pad 1, ruling V3) take the
                     rail to L4.
    pin 47 +1V2_ADC  on the line x - y = 11.90 through pad 1 of C1136, which stands at the pin (ruling V13,
                     phase 3d: horizontal, pad 1 right), on to its feed via at (15.15, 3.25); C1136 pad 2
                     has its own GND via, which also takes R1117's GND pad.
    pin 48 R12K      leaves the land end to the left at y 5.70 and climbs 45 degrees into R1117 pad 1.
    GND              row pads 2 on a 0.5 mm bus merged with the T9 ring; C1140 pad 2 through a GND via
                     and a track to C1128 pad 2."""
    pad = blk.pad
    v = lambda n: pad('U1102', n)                                    # noqa: E731
    rep = {}
    ye = v(42).end(0)[1]                                             # 5.65: outer end of the top lands

    def fan(pin, net, o, ref, w_after=None, via_y=None, neck_to=None, w_neck=0.20):
        """pin straight out to y = x_pin - o, 45 degrees up-left until x = x of the cap, straight up into
        pad 1 of ``ref``; optional feed via at (x_cap, via_y); 0.20 mm up to neck_to (a point on the
        route given by its y, or the via), w_after beyond it."""
        p, q = v(pin), pad(ref, 1)
        a = (p.x, round(p.x - o, 4))
        xc = q.x if pin != 43 else round(q.x - 0.05, 4)
        b = (xc, round(xc - o, 4))
        pts = [p.xy, a, b, (xc, q.y)]
        if w_after is None:
            blk.track(net, pts, w_neck)
            return {'pts': pts}
        # split at neck_to (y on the route, measured on the vertical or on the diagonal)
        cut = neck_to
        if cut[1] <= b[1]:                                           # on the vertical part
            narrow, wide = [p.xy, a, b, cut], [cut, (xc, q.y)]
        else:                                                        # on the diagonal
            narrow, wide = [p.xy, a, cut], [cut, b, (xc, q.y)]
        blk.track(net, narrow, w_neck)
        blk.track(net, wide, w_after)
        if via_y is not None:
            blk.via(net, (xc, via_y) if via_y != 'cut' else cut)
        return {'pts': pts, 'neck_to': cut}

    # pin 43 +3V3_ADC -> C1128: the vertical runs at x 17.95 (0.05 left of the cap centre) to keep the
    # +1V2_USB feed via 0.225 mm away; necked until y 4.10 (beside the pin 44 diagonal), via at 3.45
    rep[43] = fan(43, '+3V3_ADC_T1', 13.70, 'C1128', w_after=0.30, via_y=3.45, neck_to=(17.95, 4.10))
    # pin 44 +1V2_ADC -> C1135: necked to its feed via at (17.05, 3.45), 0.30 into the pad
    rep[44] = fan(44, '+1V2_ADC_T1', 13.13, 'C1135', w_after=0.30, via_y=3.45, neck_to=(17.05, 3.45))
    # pin 46 VCMI -> C1141
    rep[46] = fan(46, 'VCMI_T1', 12.55, 'C1141')
    # pin 47 +1V2_ADC -> C1136 at the pin: 0.20 out of the pin row, 0.30 from (17.10, 5.20) on the same
    # 45 degree line through pad 1 (vertex at the point of the line nearest the pad centre) on to the
    # feed via at (15.15, 3.25)
    p47, c1136 = v(47), pad('C1136', 1)
    o47 = 11.90
    a = (p47.x, round(p47.x - o47, 4))
    k = diag(a, -0.30, -0.30)
    blk.track('+1V2_ADC_T1', [p47.xy, a, k], 0.20)
    d = (c1136.x - c1136.y) - o47
    m = (round(c1136.x - d / 2, 4), round(c1136.y + d / 2, 4))
    v47 = (15.15, round(15.15 - o47, 4))
    blk.track('+1V2_ADC_T1', [k, m, v47], 0.30)
    blk.via('+1V2_ADC_T1', v47)
    # C1136 pad 2: 45 degrees up-left into its own GND via; R1117's GND pad joins the same via
    c36g, r17g = pad('C1136', 2), pad('R1117', 2)
    e = diag(c36g.xy, -0.30, -0.30)
    g47 = (e[0], round(e[1] - 0.42, 4))
    blk.track('GND', [c36g.xy, e, g47], 0.30)
    blk.via('GND', g47)
    f = diag(r17g.xy, abs(g47[1] - r17g.y), g47[1] - r17g.y)        # 45 degrees up-right, then right
    blk.track('GND', [r17g.xy, f, g47], 0.25)
    rep[47] = {'pts': [p47.xy, a, k, m, v47], 'via': v47, 'gnd_via': g47}
    # pin 48 R12K: along the land end to the left, then 45 degrees up into R1117 pad 1
    p48, r1117 = v(48), pad('R1117', 1)
    y48 = round(ye + 0.05, 4)
    c = (round(r1117.x + (y48 - r1117.y), 4), y48)
    blk.track('R12K_T1', [p48.xy, (p48.x, y48), c, r1117.xy])
    rep[48] = {'pts': [p48.xy, (p48.x, y48), c, r1117.xy]}
    # pin 42 +1V2_USB: straight up into the bottom-right corner of C1140 pad 1, all inside the zone
    p42, c40 = v(42), pad('C1140', 1)
    top = round(c40.y + c40.h / 2 - 0.11, 4)                         # 4.65
    blk.track('+1V2_USB_T1', [p42.xy, (p42.x, top)], 0.20)
    vf = (18.55, 4.05)                                               # C1140 feed via, left of pad 1
    blk.via('+1V2_USB_T1', vf)
    e = diag(vf, 0.35, 0.35)
    blk.track('+1V2_USB_T1', [vf, e], 0.30)
    rep[42] = {'track': [p42.xy, (p42.x, top)], 'feed_via': vf, 'C1140_pad1': c40.xy}
    # GND: the row pads 2 on a 0.5 mm bus that overlaps the inner edge of the T9 ring
    g = [pad(r, 2) for r in ('C1127', 'C1141', 'C1135', 'C1128')]
    yb = 1.75
    blk.track('GND', [(g[0].x, yb), (g[-1].x, yb)], 0.50)          # overlaps every pad 2 (y 1.54-2.10)
    # C1140 pad 2: up, 45 degrees through a GND via into C1128 pad 2
    c40g, c28g = pad('C1140', 2), pad('C1128', 2)
    a = (c40g.x, round(c40g.y - 0.67, 4))
    gv = diag(a, -0.30, -0.30)
    blk.track('GND', [c40g.xy, a, gv], 0.30)
    blk.via('GND', gv)
    blk.track('GND', [gv, diag(gv, -(gv[0] - c28g.x - 0.25), -(gv[0] - c28g.x - 0.25))], 0.30)
    rep['gnd_via_C1140'] = gv
    return rep


def draw(blk):
    pad = blk.pad
    rep = {}

    # ================================================================ R860 (U1101, rotated 180)
    u = lambda n: pad('U1101', n)                                    # noqa: E731
    # ---- top side: fan to the upper left, leftmost pin turns first (12, 11, 10), 0.15 mm steps
    p12, p11, p10, p9, p8, p7 = u(12), u(11), u(10), u(9), u(8), u(7)
    r1107 = pad('R1107', 1)
    a = _r(p12.end(0.075))
    b = diag(a, -(a[1] - r1107.y), -(a[1] - r1107.y))
    blk.track('IF_N_T1', [p12.xy, a, b, r1107.xy])
    c1106 = pad('C1106', 1)
    a = _r(p11.end(0.225))
    blk.neck('+3V3_TUN_T1', [p11.xy, a])
    blk.track('+3V3_TUN_T1', [a, diag(a, c1106.x - a[0], c1106.x - a[0])], 0.30)
    c1116 = pad('C1116', 1)
    a = _r(p10.end(0.375))
    b = diag(a, c1116.x - a[0], c1116.x - a[0])
    blk.track('TUN_CLK_T1', [p10.xy, a, b, c1116.xy])
    rep['TUN_CLK_mm'] = round(0.375 + SQ2 * abs(c1116.x - a[0]) + abs(b[1] - c1116.y), 3)
    # pin 9 (XTAL_O) straight up into R1103 pad 2; R1103 pad 1 straight up into Y1101 pad 1 (XTAL_Y)
    r1103_2, r1103_1, y1 = pad('R1103', 2), pad('R1103', 1), pad('Y1101', 1)
    blk.track('XTAL_O_T1', [p9.xy, (p9.x, r1103_2.y)])
    blk.track('XTAL_Y_T1', [r1103_1.xy, (r1103_1.x, round(y1.y + 0.50, 4))])   # stops outside the body
    c1114 = pad('C1114', 1)
    blk.track('XTAL_Y_T1', [c1114.xy, (round(y1.x - 0.60, 4), c1114.y)])
    # pin 8 (XTAL_I): up 0.7, 45 degrees right, along y = 19.5 under the crystal, up the right side
    # of the crystal into R1120 pad 2; R1120 pad 1 (XTAL_YI) left into Y1101 pad 3 and up to C1113
    r1120_2, r1120_1, y3, c1113 = pad('R1120', 2), pad('R1120', 1), pad('Y1101', 3), pad('C1113', 1)
    a = (p8.x, round(p8.y - p8.length / 2 - 0.725, 4))
    b = diag(a, 0.4, -0.4)
    c = (round(r1120_2.x - 0.4, 4), b[1])
    d = diag(c, 0.4, -0.4)
    blk.track('XTAL_I_T1', [p8.xy, a, b, c, d, r1120_2.xy])
    rep['XTAL_I_mm'] = round(abs(p8.y - a[1]) + 2 * 0.4 * SQ2 + (c[0] - b[0]) + (d[1] - r1120_2.y), 3)
    yi = round(r1120_1.y - 0.10, 4)
    blk.track('XTAL_YI_T1', [(r1120_1.x, yi), (round(y3.x + 0.60, 4), yi)])
    blk.track('XTAL_YI_T1', [(r1120_1.x, yi), (c1113.x, yi)])
    # pin 7 (TUN_SDA): 45 degrees up-right, then right along the SDA row to R1112 pad 2
    r1112 = pad('R1112', 2)
    a = _r(p7.end(0.075))
    b = diag(a, a[1] - r1112.y, -(a[1] - r1112.y))
    blk.track('TUN_SDA_T1', [p7.xy, a, b, r1112.xy])
    # ---- right side: pin 6 (TUN_SCL) up-right to the SCL row, pins 5 / 4 / 2 straight to their caps
    p6, p5, p4, p2 = u(6), u(5), u(4), u(2)
    r1111 = pad('R1111', 2)
    a = _r(p6.end(0.075))
    b = diag(a, a[1] - r1111.y, -(a[1] - r1111.y))
    blk.track('TUN_SCL_T1', [p6.xy, a, b, r1111.xy])
    blk.track('DET2_T1', [p5.xy, pad('C1110', 1).xy])
    c1109 = pad('C1109', 1)
    blk.track('DET1_T1', [p4.xy, (c1109.x, p4.y)])
    # pin 2 (+3V3_TUN) straight on through pad 1 of C1105 (vertical, at the pin: ruling V13) to the
    # feed rising at XF_TUN; C1105 pad 2 has its own GND via right under it (clear of the L4 link at y 24.45)
    c1105, c1105g = pad('C1105', 1), pad('C1105', 2)
    a = _r(p2.end(0.10))
    blk.neck('+3V3_TUN_T1', [p2.xy, a])
    blk.track('+3V3_TUN_T1', [a, c1105.xy, (XF_TUN, p2.y)], 0.30)
    g2 = (c1105g.x, round(c1105g.y + 0.72, 4))
    blk.track('GND', [c1105g.xy, g2], 0.30)
    blk.via('GND', g2)
    rep['C1105_gnd_via'] = g2
    # ---- left side: fan to 1.1 mm spacing, parts in column A; pins 14 / 15 run on to column B
    p13, p14, p15, p16, p17, p18 = u(13), u(14), u(15), u(16), u(17), u(18)
    r1106 = pad('R1106', 1)
    a = _r(p13.end(0.125))
    b = diag(a, -(a[1] - r1106.y), -(a[1] - r1106.y))
    blk.track('IF_P_T1', [p13.xy, a, b, r1106.xy])
    blk.track('TUN_VAGC_T1', [p14.xy, (pad('R1110', 2).x, p14.y)])
    r1102 = pad('R1102', 1)
    a = _r(p15.end(0.125))
    b = diag(a, -(r1102.y - a[1]), r1102.y - a[1])
    blk.track('CP_T1', [p15.xy, a, b, r1102.xy])
    blk.track('GND', [p16.xy, (round(p16.x + 0.85, 4), p16.y)], 0.25)        # pin 16 into the exposed pad
    c1108 = pad('C1108', 1)
    a = _r(p17.end(0.225))
    b = diag(a, -(c1108.y - a[1]), c1108.y - a[1])
    blk.track('VDD_PLL_T1', [p17.xy, a, b, c1108.xy])
    c1104 = pad('C1104', 1)
    a = _r(p18.end(0.075))
    b = diag(a, -(c1104.y - a[1]), c1104.y - a[1])
    blk.neck('+3V3_TUN_T1', [p18.xy, a, b])
    # ---- bottom side: tracking filter, pin 23
    p19, p20, p21, p22, p23 = u(19), u(20), u(21), u(22), u(23)
    l3_2, l3_1, l2_2, l2_1 = pad('L1103', 2), pad('L1103', 1), pad('L1102', 2), pad('L1102', 1)
    for net, p, tgt in (('TF2N_T1', p19, l3_2), ('TF2P_T1', p20, l2_2)):
        a = _r(p.end(0.075))
        b = diag(a, -0.25, 0.25)
        blk.track(net, [p.xy, a, b, (b[0], tgt.y)])
    blk.track('TF1N_T1', [p21.xy, (p21.x, l3_1.y)])
    blk.track('TF1P_T1', [p22.xy, (p22.x, l2_1.y)])
    c1103, r1101 = pad('C1103', 1), pad('R1101', 2)
    blk.track('TUN_VCC23_T1', [p23.xy, (p23.x, c1103.y)])
    k = (round(r1101.x - (r1101.y - c1103.y), 4), c1103.y)
    blk.track('TUN_VCC23_T1', [(p23.x, c1103.y), k, r1101.xy])
    rep['TF_mm'] = {'TF1N': round(abs(l3_1.y - p21.y), 2), 'TF2N': round(abs(l3_2.y - p19.y) + 0.10, 2),
                    'TF1P': round(abs(l2_1.y - p22.y), 2), 'TF2P': round(abs(l2_2.y - p20.y) + 0.10, 2)}

    # ================================================================ RTL2832U (U1102)
    v = lambda n: pad('U1102', n)                                    # noqa: E731
    # ---- crystal clock into XI: C1116 pad 2 straight up to R1105 pad 1 (XI), then right into pin 11
    r1105_1, r1105_2 = pad('R1105', 1), pad('R1105', 2)
    c1116_2 = pad('C1116', 2)
    p11r, p10r, p12r = v(11), v(10), v(12)
    blk.track('RTL_XI_T1', [c1116_2.xy, (c1116_2.x, r1105_1.y)])
    blk.track('RTL_XI_T1', [(r1105_1.x, p11r.y), p11r.xy])
    blk.track('RTL_XO_T1', [p10r.xy, (round(r1105_2.x + 0.40, 4), p10r.y),
                            diag((r1105_2.x + 0.40, p10r.y), -0.25, -0.25)])
    rep['RTL_XI_mm'] = round(abs(c1116_2.y - r1105_1.y) + abs(p11r.x - r1105_1.x), 3)
    # ---- pin 12 (+1V2) left then down into C1130
    c1130 = pad('C1130', 1)
    a = (round(c1130.x + 0.30, 4), p12r.y)
    b = diag(a, -0.30, 0.30)
    blk.neck('+1V2_T1', [p12r.xy, a, b, (b[0], c1130.y)])
    # ---- pins 1 / 2 (ADC inputs) into C1117 / C1118, pin 7 into C1138
    p1, p2r, p7r = v(1), v(2), v(7)
    c1117, c1118, c1138 = pad('C1117', 2), pad('C1118', 2), pad('C1138', 1)
    a = (round(p1.x - p1.length / 2 - 0.25, 4), p1.y)
    blk.track('ADC_IP_T1', [p1.xy, a, diag(a, -(p1.y - c1117.y - 0.15), -(p1.y - c1117.y - 0.15))])
    blk.track('ADC_IN_T1', [p2r.xy, (c1118.x + 0.1, p2r.y)])
    a = (round(p7r.x - p7r.length / 2 - 0.25, 4), p7r.y)
    blk.neck('+1V2_PLL_T1', [p7r.xy, a, diag(a, -(p7r.y - c1138.y - 0.15), -(p7r.y - c1138.y - 0.15))])
    rep['rtl_top'] = draw_rtl_top(blk)
    p38, r1118 = v(38), pad('R1118', 2)
    blk.track('IRRC_T1', [p38.xy, (p38.x, r1118.y)])
    for pin in (39, 45, 3, 8):                                       # GND pins into the exposed pad
        p = v(pin)
        blk.track('GND', [p.xy, _r(p.out(-0.85))], 0.20)
    # ---- AGC_OD (pin 13): via right below the pin, one 45 degree L4 track to the R1110 / R1109 node
    p13r, r1110_1, r1109_2 = v(13), pad('R1110', 1), pad('R1109', 2)
    a = (p13r.x, round(p13r.y + p13r.length / 2 + 0.20, 4))
    va = diag(a, -0.30, 0.30)
    blk.track('AGC_OD_T1', [p13r.xy, a, va])
    blk.via('AGC_OD_T1', va)
    xm = round((r1110_1.x + r1109_2.x) / 2, 4)
    vb = (xm, round(r1110_1.y - 0.80, 4))
    blk.track('AGC_OD_T1', [r1109_2.xy, r1110_1.xy])
    blk.track('AGC_OD_T1', [(xm, r1110_1.y), vb])
    blk.via('AGC_OD_T1', vb)
    blk.track('AGC_OD_T1', [va, (vb[0], va[1]), vb], layer='B.Cu')
    rep['AGC_OD_L4_mm'] = round(abs(va[0] - vb[0]) + abs(vb[1] - va[1]), 3)
    # ---- EE_SDA (19): short 45 degree escape into a via below the pin, then on L4 under the switcher
    # row to the EEPROM corner (EEPROM DNP; R1116 is its fitted pull-up).  T_SCL, T_SDA and EE_SCL
    # (pins 16..18) leave through the gap between the crystal and C1131 (router, in that priority).
    p19r = v(19)
    a = (p19r.x, round(p19r.y + p19r.length / 2 + 0.60, 4))
    v19 = diag(a, 0.45, 0.45)
    blk.track('EE_SDA_T1', [p19r.xy, a, v19])
    blk.via('EE_SDA_T1', v19)
    r1116 = pad('R1116', 2)
    e19 = (round(r1116.x + 0.70, 4), r1116.y)
    k = (round(e19[0] - (e19[1] - v19[1]), 4), v19[1])
    blk.track('EE_SDA_T1', [v19, k, e19], layer='B.Cu')
    blk.via('EE_SDA_T1', e19)
    blk.track('EE_SDA_T1', [e19, r1116.xy])
    rep['EE_SDA_L4_mm'] = round((k[0] - v19[0]) + SQ2 * (e19[1] - v19[1]), 3)
    # ---- T_SCL (16): down past C1125, left under it into a via, then on L4 above the crystal
    # keep-out and diagonally down to a via above R1111 (T_SCL side of the 220 R)
    p16r, r1111_1 = v(16), pad('R1111', 1)
    yl16 = 14.60
    a = (p16r.x, round(yl16 - 0.15, 4))
    v16 = (16.60, 14.50)
    blk.track('T_SCL_T1', [p16r.xy, a, diag(a, -0.15, 0.15), (v16[0], yl16)])
    blk.via('T_SCL_T1', v16)
    v16b = (r1111_1.x, round(r1111_1.y - 0.85, 4))
    y4 = 14.30
    k = (round(v16b[0] - (v16b[1] - y4), 4), y4)
    blk.track('T_SCL_T1', [v16, (round(v16[0] + 0.2, 4), y4), k, v16b], layer='B.Cu')
    blk.via('T_SCL_T1', v16b)
    blk.track('T_SCL_T1', [v16b, r1111_1.xy])
    rep['T_SCL_L4_mm'] = round(0.283 + (k[0] - v16[0] - 0.2) + SQ2 * (v16b[1] - y4), 3)
    # ---- bottom side
    p14r, p20r, p23r, p24r = v(14), v(20), v(23), v(24)
    c1125, c1131 = pad('C1125', 1), pad('C1131', 1)
    blk.neck('+3V3_RTL_T1', [p14r.xy, (p14r.x, c1125.y)])
    c1125_2 = pad('C1125', 2)                                      # its GND via, left of the pad
    g3 = (round(c1125_2.x - 1.80, 4), round(c1125_2.y - 0.08, 4))
    blk.track('GND', [(c1125_2.x, g3[1]), g3], 0.20)
    blk.via('GND', g3)
    # pin 20 joins the FB line of pin 23; FB runs straight down into C1131 pad 1 (Kelvin sense of
    # the 1.2 V switcher at the 100 nF of pin 20); the rail leaves C1131 pad 1 to the right
    a = (p20r.x, round(p20r.y + p20r.length / 2 + 0.20, 4))
    b = diag(a, 0.30, 0.30)
    blk.neck('+1V2_T1', [p20r.xy, a, b, (round(c1131.x - 0.25, 4), b[1])])
    blk.neck('+1V2_T1', [p23r.xy, (p23r.x, round(c1131.y - 0.10, 4))])
    c1131_2 = pad('C1131', 2)                                      # its GND via, 45 degrees down-right
    g = diag(c1131_2.xy, -0.50, 0.50)
    blk.track('GND', [c1131_2.xy, g, (g[0], round(g[1] + 0.42, 4))], 0.30)
    g = (g[0], round(g[1] + 0.42, 4))
    blk.via('GND', g)
    # 1.2 V switch node: pin 24 down, 45 degrees right, along y = 12.75 into L1104 pad 1
    l4_1, l4_2, c1129 = pad('L1104', 1), pad('L1104', 2), pad('C1129', 1)
    a = (p24r.x, round(p24r.y + p24r.length / 2 + 0.15, 4))
    b = diag(a, 0.25, 0.25)
    blk.neck('SW_LX_T1', [p24r.xy, a, b])
    blk.track('SW_LX_T1', [b, (l4_1.x, b[1]), (l4_1.x, round(b[1] + 0.35, 4))], 0.40)
    rep['SW_LX_mm'] = round(abs(a[1] - p24r.y) + 0.25 * SQ2 + (l4_1.x - b[0]) + 0.35, 3)
    blk.track('+1V2_T1', [(l4_2.x, c1129.y), c1129.xy], 0.60)
    # ---- right side.  Pins 25 / 26 are joined at their outer ends and leave as one lane into
    # C1124; ENSWREG (27) drops to L4 next to C1124; pin 28 runs through the pad of the vertical
    # C1132 on to the 1.2 V trunk; LED_K (30) and the +3V3_RTL feed of pin 33 drop to L4 in the
    # 1 mm band in front of the pins; pin 34 jogs to y - 0.3 and runs through C1133 to the trunk.
    c1124, c1132, c1126, c1133 = pad('C1124', 1), pad('C1132', 1), pad('C1126', 1), pad('C1133', 1)
    p25, p26, p27, p28, p30, p33, p34 = v(25), v(26), v(27), v(28), v(30), v(33), v(34)
    xo = round(p25.x + p25.length / 2 - 0.10, 4)                 # inside the outer ends of the lands
    blk.neck('+3V3_RTL_T1', [(xo, p26.y), (xo, p25.y)])
    blk.neck('+3V3_RTL_T1', [p25.xy, (c1124.x, p25.y)])
    vf = (c1124.x, round(c1124.y + 0.80, 4))                    # +3V3_RTL feed via under C1124
    blk.track('+3V3_RTL_T1', [c1124.xy, vf], 0.30)
    blk.via('+3V3_RTL_T1', vf)
    a = (round(p27.x + p27.length / 2 + 0.15, 4), p27.y)
    b = diag(a, 0.20, 0.20)
    ven = (round(c1124.x + 1.60, 4), b[1])
    blk.track('ENSWREG_T1', [p27.xy, a, b, ven])
    blk.via('ENSWREG_T1', ven)
    xt = l4_2.x                                                  # 1.2 V trunk (L1), from L1104 pad 2 upwards
    blk.neck('+1V2_T1', [p28.xy, (c1132.x, p28.y)])
    blk.track('+1V2_T1', [(c1132.x, p28.y), (xt, p28.y)], 0.30)
    vl = (round(p30.x + p30.length / 2 + 0.40, 4), p30.y)        # LED_K via in the 1 mm band
    blk.track('LED_K_T1', [p30.xy, vl])
    blk.via('LED_K_T1', vl)
    blk.neck('+3V3_RTL_T1', [p33.xy, (c1126.x, p33.y)])
    v33 = (round(vl[0] + 0.05, 4), round(p33.y + 0.45, 4))
    blk.track('+3V3_RTL_T1', [(v33[0], p33.y), v33], 0.20)
    blk.via('+3V3_RTL_T1', v33)
    a = (round(p34.x + p34.length / 2 + 0.15, 4), p34.y)
    b = diag(a, 0.30, -0.30)                                     # lane at y 7.30: 0.24 mm below C1143 (V9)
    blk.neck('+1V2_T1', [p34.xy, a, b, (c1133.x, b[1])])
    blk.track('+1V2_T1', [(c1133.x, b[1]), (xt, b[1])], 0.30)
    l4_2b = (xt, round(l4_2.y - l4_2.h / 2 + 0.20, 4))
    blk.track('+1V2_T1', [l4_2b, (xt, b[1])], 0.40)
    rep['right_vias'] = {'+3V3_RTL': [vf, v33], 'ENSWREG': ven, 'LED_K': vl}

    # ================================================================ IF pair
    # IFP_F (from R1106 pad 2) and IFN_F (from R1107 pad 2) as a 0.5 mm pitch pair up the left side
    # to C1117 / C1118 pad 1; the pair spreads to the pads of the DNP shunt site R1108 on the way.
    rp, rn = pad('R1106', 2), pad('R1107', 2)
    sp, sn = pad('R1108', 1), pad('R1108', 2)
    cp_, cn_ = pad('C1117', 1), pad('C1118', 1)
    xn = round(sn.x - 0.26, 4)                     # IFN column
    xp = round(sp.x + 0.26, 4)                     # IFP column (0.5 mm left of IFN)
    def spread(x, xs, ys):
        d = xs - x
        return [(x, round(ys + 0.26 + abs(d), 4)), (xs, round(ys + 0.26, 4)), (xs, round(ys - 0.26, 4)),
                (x, round(ys - 0.26 - abs(d), 4))]
    a = (round(xn + 0.20, 4), rn.y)
    ifn = [rn.xy, a, diag(a, -0.20, -0.20)] + spread(xn, sn.x, sn.y)
    e = (xn, round(cn_.y + 0.50, 4))
    ifn += [e, diag(e, 0.50, -0.50), cn_.xy]
    a = (round(xp + 0.20, 4), rp.y)
    ifp = [rp.xy, a, diag(a, -0.20, -0.20)] + spread(xp, sp.x, sp.y)
    e = (xp, round(cp_.y + 0.50, 4))
    ifp += [e, diag(e, 0.50, -0.50), cp_.xy]
    blk.track('IFN_F_T1', ifn)
    blk.track('IFP_F_T1', ifp)
    L = lambda pts: sum(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 for (x0, y0), (x1, y1) in zip(pts, pts[1:]))  # noqa: E731
    rep['IF_pair_mm'] = {'IFN_F': round(L(ifn), 3), 'IFP_F': round(L(ifp), 3)}

    # ================================================================ LDO U1104 (rotated 270)
    w = lambda n: pad('U1104', n)                                    # noqa: E731
    en, vin, vout = w(4), w(6), w(1)
    # PWR_EN: from the port straight down into C1146 pad 1 (top), right along its centre line, then
    # 45 degrees down to the EN pin's row and into pin 4
    c1146 = pad('C1146', 1)
    e = (round(en.x - 0.50, 4), en.y)
    dd = round(en.y - c1146.y, 4)
    blk.track('PWR_EN_1', [(23.00, 0.0), (23.00, c1146.y), (round(e[0] - dd, 4), c1146.y), e, en.xy])
    # ruling V15: two more GND vias at the exposed pad, left and right of it between the pin rows,
    # each joined to the pad by a 0.30 mm L1 track (the pad has its two vias inside, EP_VIAS)
    ep = w(7)
    gl, gr = (round(ep.x - 1.35, 4), ep.y), (round(ep.x + 1.30, 4), ep.y)
    for g, x_in in ((gl, round(ep.x - 0.55, 4)), (gr, round(ep.x + 0.55, 4))):
        blk.via('GND', g)
        blk.track('GND', [g, (x_in, g[1])], 0.30)
    rep['U1104_EP_gnd_vias'] = [gl, gr]
    c1143, fb7_2, fb7_1, c1142 = pad('C1143', 1), pad('FB1107', 2), pad('FB1107', 1), pad('C1142', 1)
    blk.track('VMID_C_T1', [vin.xy, (vin.x, c1143.y)], 0.40)
    blk.track('VMID_C_T1', [vin.xy, (fb7_2.x, vin.y)], 0.40)
    blk.track('VMID_C_T1', [(fb7_2.x, vin.y), (fb7_2.x, round(c1142.y - 0.45, 4)),
                            diag((fb7_2.x, round(c1142.y - 0.45, 4)), 0.45, 0.45)], 0.50)
    xv = round(round((fb7_1.x + 0.80) / 0.05) * 0.05, 4)
    vm = [(xv, round(fb7_1.y + 0.05, 4)), (xv, round(fb7_1.y + 0.85, 4))]
    blk.track('VMID', [fb7_1.xy, (vm[0][0], fb7_1.y), vm[0]], 0.50)
    blk.track('VMID', [vm[0], vm[1]], 0.50)
    for p in vm:
        blk.via('VMID', p[0], p[1], power=True)
    rep['VMID_vias'] = vm
    c1145, c1144 = pad('C1145', 1), pad('C1144', 1)
    blk.track('+3V3_T1', [vout.xy, c1145.xy], 0.40)
    # +3V3_T1: LDO output -> C1145 -> under C1144 -> trunk down the right side of the cell (x = XT3)
    # with branches to FB1102 (+3V3_RTL) and FB1101 (+3V3_TUN); FB1103 (+3V3_ADC) is the router's
    XT3 = 32.60
    yl = round(c1145.y + 1.30, 4)
    a = (round(c1145.x - 0.12, 4), c1145.y)                    # 0.275 mm right of the EP's right GND via
    blk.track('+3V3_T1', [a, (a[0], yl), (c1144.x, yl), c1144.xy], 0.30)
    fb2, fb1 = pad('FB1102', 1), pad('FB1101', 1)
    blk.track('+3V3_T1', [(c1144.x, yl), (XT3, yl), (XT3, fb1.y), fb1.xy], 0.50)
    # ruling V10: test pad TP1101 right of C1144, joined to the trunk corner (down, then 45 degrees);
    # silk label under it
    tp = pad('TP1101', 1)
    blk.track('+3V3_T1', [tp.xy, (tp.x, round(yl - (tp.x - XT3), 4)), (XT3, yl)], 0.30)
    blk.text('3V3', tp.x, round(tp.y + 2.05, 4))
    rep['TP1101'] = tp.xy
    blk.track('+3V3_T1', [(XT3, fb2.y), fb2.xy], 0.40)
    rep['+3V3_T1_trunk_mm'] = round((XT3 - c1144.x) + (fb1.y - yl) + (XT3 - fb1.x), 3)

    # ================================================================ +3V3_TUN
    # right network: FB1101 pad 2 -> C1107 -> lane at y = YF -> R860 pin 2 track; R1113 pull-up drops
    # onto the lane; one L4 link under the R860 to the left network; left network: C1104 (pin 18),
    # bottom track to R1101 (pin 23), far-left trunk to R1109 / R1104, short L4 hop to C1106 (pin 11)
    fb1_2, c1107 = pad('FB1101', 2), pad('C1107', 1)
    YF = 25.00
    XF = XF_TUN
    blk.track('+3V3_TUN_T1', [fb1_2.xy, (fb1_2.x, c1107.y)], 0.40)
    blk.track('+3V3_TUN_T1', [(round(c1107.x - 0.20, 4), c1107.y), (round(c1107.x - 0.20, 4), YF), (XF, YF),
                              (XF, p2.y)], 0.30)
    r1114 = pad('R1114', 1)                                       # SDA pull-up: from FB1101 over the I2C rows
    ytop = round(r1114.y - 0.55, 4)
    blk.track('+3V3_TUN_T1', [fb1_2.xy, (fb1_2.x, ytop), (r1114.x, ytop), r1114.xy], 0.30)
    r1113 = pad('R1113', 1)
    blk.track('+3V3_TUN_T1', [r1113.xy, (r1113.x, YF)], 0.30)
    vr = (XF, 24.45)
    c1104_1 = pad('C1104', 1)
    vlft = (13.90, 26.60)
    blk.via('+3V3_TUN_T1', vr)
    blk.via('+3V3_TUN_T1', vlft)
    k = (round(vlft[0] + (vlft[1] - vr[1]), 4), vr[1])
    blk.track('+3V3_TUN_T1', [vr, k, vlft], 0.30, layer='B.Cu')
    rep['+3V3_TUN_L4_link_mm'] = round((vr[0] - k[0]) + SQ2 * (vlft[1] - vr[1]), 3)
    blk.track('+3V3_TUN_T1', [vlft, (c1104_1.x, vlft[1]), c1104_1.xy], 0.30)
    r1101_1 = pad('R1101', 1)
    yb = 29.60
    blk.track('+3V3_TUN_T1', [vlft, (vlft[0], yb), (r1101_1.x, yb), r1101_1.xy], 0.30)
    r1109_1, r1104_1 = pad('R1109', 1), pad('R1104', 1)
    xl = r1109_1.x
    blk.track('+3V3_TUN_T1', [(c1104_1.x, vlft[1]), (xl, vlft[1]), (xl, r1104_1.y), r1104_1.xy], 0.30)
    c1106_1 = pad('C1106', 1)
    vh1, vh2 = (10.60, 18.40), (12.60, 18.40)
    blk.track('+3V3_TUN_T1', [(xl, vh1[1]), vh1], 0.30)
    blk.via('+3V3_TUN_T1', vh1)
    blk.via('+3V3_TUN_T1', vh2)
    blk.track('+3V3_TUN_T1', [vh1, vh2], 0.30, layer='B.Cu')
    e = diag(vh2, 0.28, -0.28)
    blk.track('+3V3_TUN_T1', [vh2, e, (c1106_1.x, e[1])], 0.30)

    # ================================================================ Y_P4 (TCXO option, DNP parts)
    y4, r1104_2, c1115_1 = pad('Y1101', 4), pad('R1104', 2), pad('C1115', 1)
    vy1 = Y_P4_VIA
    vy2 = (r1104_2.x, round(r1104_2.y - 0.70, 4))                   # mask web 0.13 mm to the pad (V3)
    blk.track('Y_P4_T1', [(round(y4.x - 0.60, 4), vy1[1]), vy1])
    blk.via('Y_P4_T1', vy1)
    blk.via('Y_P4_T1', vy2)
    k = diag(vy1, -(vy1[1] - vy2[1]), -(vy1[1] - vy2[1]))
    blk.track('Y_P4_T1', [vy1, k, vy2], layer='B.Cu')
    blk.track('Y_P4_T1', [vy2, r1104_2.xy, c1115_1.xy])
    return rep
