"""USB subsystem: USB-C upstream port -> root USB2514BI -> two leaf USB2514BI -> eight tuner cells.

Sheet instance "USB" (references 300-399).  Four pages:
    usb          J301 upstream port, ESD, common-mode choke, VBUS sense, reset chain, hub tree
    usb_root     root hub U301 (root ports 1, 2 used; 3, 4 disabled)  (sheet instance USB/Root)
    usb_leaf_a   leaf hub A = U302 (root port 1), tuners T1-T4      (sheet instance USB/LeafA)
    usb_leaf_b   leaf hub B = U303 (root port 2), tuners T5-T8      (sheet instance USB/LeafB)

Authority: docs/research/03_usb_hub.md section 3, as amended by docs/ARCHITECTURE.md rulings U1-U6:
    U1  3 x USB2514BI-AEZG-TR (C58940); one 24 MHz crystal per hub; no external 1 M across the crystals
    U2  no TPS2051B switches, bleed resistors or their capacitors; each leaf OCS_N1..4 has 10 k to that hub's 3.3 V
    U3  (as re-ruled, ARCHITECTURE section 6, S2) leaf PRTPWRn has 10 k to GND directly at the hub pin;
        PRTPWRn -> 100 k -> PWR_EN_n; capacitor PWR_EN_n to GND: none / 10 n / 22 n / 100 n for ports 1..4
    U4  reset chain, VBUS sensing, connector, ESD array, choke as spec 03; plus a 22 k VBUS bleed (R307, see below)
    U5  leaf A ports 1-4 = T1-T4, leaf B ports 1-4 = T5-T8

Interface (ARCHITECTURE section 4): global nets USB_T1_P/USB_T1_N .. USB_T8_P/USB_T8_N, PWR_EN_1..8;
power nets +3V3 (in), VBUS_UP (sourced here by J301, PWR_FLAG on this sheet), GND.

Sources for every pin number used below (docs/footprints/usb.md sections 3 and 4 hold the comparison):
    MCHP  docs/datasheets/USB2514B_DS00001692E_microchip.pdf  Fig. 3-3 (p.9), Table 3-1 (p.10-11), Table 3-2/3-3,
          Fig. 3-4..3-6 (straps), Table 5-1 (CFG_SEL), 5.5.1 (reset), 7.1 (crystal, internal 1 M)
    HRO   docs/datasheets/TYPE-C-31-M-12_C165948.pdf          pin table and land drawing
    ST    docs/datasheets/USBLC6-2SC6_C7519.pdf               Fig. 1
    NXP   docs/datasheets/74LVC1G17GW_C426705.pdf             Table 3
    TI    docs/datasheets/TLV803SDBZR_C132016.pdf             pin table (DBZ)
    TDK   docs/datasheets/ACM2012-900-2P_C307642.pdf          circuit diagram p.3
    YXC   docs/datasheets/X322524MOB4SI_C70590.pdf            "Top View Crystal Connection"

D+ / D- polarity (no swap anywhere; "_P" = D+, "_N" = D-):
    J301 A6+B6 (DP1, DP2) -> USB_CONN_P -> U304 I/O2 (3+4) -> L301 1..4 -> USB_UP_P -> U301.31 USBDP_UP
    J301 A7+B7 (DN1, DN2) -> USB_CONN_N -> U304 I/O1 (1+6) -> L301 2..3 -> USB_UP_N -> U301.30 USBDM_UP
    U301.2/.1 (DP/DM DN1) -> HUBA_P/HUBA_N -> U302.31/.30;  U301.4/.3 (DN2) -> HUBB_P/HUBB_N -> U303.31/.30
    leaf port k: USBDP_DNk -> USB_Tn_P, USBDM_DNk -> USB_Tn_N  (cell: USB_DP = RTL2832U HSDP, USB_DM = HSDM)

R307 (22 k).  ARCHITECTURE U4 says "22 k across the VBUS sense capacitor for a fast cut-off on unplug".  Fitted
across C301 (VBUS_UP to GND), NOT across C302: in parallel with R304 it would turn the 68 k / 100 k divider into
68 k / 18 k, VBUS = 5.25 V would give 1.10 V at U305, below the 74LVC1G17's minimum VT+ of 1.29 V, and the root hub
would never leave reset.  Across C301 it does what the ruling asks: the 1 uF on VBUS_UP discharges with
19.5 k x 1 uF = 19.5 ms instead of 168 ms.  Numbers: docs/footprints/usb.md section 6
(script design/standalone/usb/tools/usb_calc.py).

Ruling U3 as first written (10 k series, 100 k and up to 470 nF on the PWR_EN side) let a charged stagger
capacitor be read as BC_EN = 1 when a leaf left reset.  The re-ruled network removes that: with 10 k to GND at
the pin and 100 k in series, a capacitor charged to 3.3 V puts at most 3.3 V x 10k / 110k = 0.30 V on the strap
pin (VIL 0.8 V).  History and the old numbers: docs/footprints/usb.md section 6.5.
"""

# ---- USB2514B/Bi pin list, transcribed from MCHP Fig. 3-3 and Table 3-1 (numbers) / Table 3-2 (names).
# The names are those of the stock KiCad symbol Interface_USB:USB2514B_Bi; every connection below is written
# "number/name", so the toolchain rejects the build if a number and a name do not belong together.
from octo import NC, ModelError

HUB_PIN = {
    1: 'USBDM_DN1/PRT_DIS_M1', 2: 'USBDP_DN1/PRT_DIS_P1', 3: 'USBDM_DN2/PRT_DIS_M2', 4: 'USBDP_DN2/PRT_DIS_P2',
    5: 'VDDA33', 6: 'USBDM_DN3/PRT_DIS_M3', 7: 'USBDP_DN3/PRT_DIS_P3', 8: 'USBDM_DN4/PRT_DIS_M4',
    9: 'USBDP_DN4/PRT_DIS_P4', 10: 'VDDA33', 11: 'TEST', 12: 'PRTPWR1/BC_EN1', 13: 'OCS_N1', 14: 'CRFILT',
    15: 'VDD33', 16: 'PRTPWR2/BC_EN2', 17: 'OCS_N2', 18: 'PRTPWR3/BC_EN3', 19: 'OCS_N3', 20: 'PRTPWR4/BC_EN4',
    21: 'OCS_N4', 22: 'SDA/SMBDATA/NON_REM1', 23: 'VDD33', 24: 'SCL/SMBCLK/CFG_SEL0', 25: 'HS_IND/CFG_SEL1',
    26: 'RESET_N', 27: 'VBUS_DET', 28: 'SUSP_IND/LOCAL_PWR/NON_REM0', 29: 'VDDA33', 30: 'USBDM_UP',
    31: 'USBDP_UP', 32: 'XTALOUT', 33: 'XTALIN/CLKIN', 34: 'PLLFILT', 35: 'RBIAS', 36: 'VDDA33', 37: 'VSS',
}
HUB_SUPPLY = (5, 10, 15, 23, 29, 36)          # VDDA33 x 4, VDD33 x 2: one 100 nF each
# downstream port k -> (D- pin, D+ pin, PRTPWR pin, OCS_N pin)        MCHP Table 3-1
HUB_PORT = {1: (1, 2, 12, 13), 2: (3, 4, 16, 17), 3: (6, 7, 18, 19), 4: (8, 9, 20, 21)}
STAGGER = {1: None, 2: 'usb_c_10n', 3: 'usb_c_22n', 4: 'usb_c_100n'}        # ARCHITECTURE U3 as re-ruled (S2)


def _hub(sh, ref, nets):
    """Place one USB2514BI and connect all 37 pins: {pin number: net or NC}, names asserted."""
    if set(nets) != set(HUB_PIN):
        raise ModelError(f'{ref}: hub pin map incomplete: {sorted(set(HUB_PIN) ^ set(nets))}')
    u = sh.part(ref, 'usb_hub_usb2514bi')
    u.pins({f'{n}/{HUB_PIN[n]}': nets[n] for n in sorted(HUB_PIN)})
    return u


def _hub_common(rail, xi, xo):
    """Connections that are the same on all three hubs (supply, ground, test, analog filter / bias / crystal pins)."""
    m = {n: rail for n in HUB_SUPPLY}
    m.update({37: 'GND', 11: 'GND',                    # EP = the only VSS; TEST: "connect to ground" (Table 3-2)
              14: 'CRFILT', 34: 'PLLFILT', 35: 'RBIAS', 33: xi, 32: xo})
    return m


def _hub_support(sh, rail, xi, xo, y, fb, c_bulk, c_dec, c_crf, c_pll, c_xi, c_xo, r_bias):
    """Per-hub parts of spec 03 section 3.3 / 3.5: bead, bulk, six 100 nF, CRFILT, PLLFILT, RBIAS, crystal + 2 x 18 pF.
    (The external 1 M across the crystal is deleted, ruling U1: the hub has it inside, MCHP 7.1 note.)"""
    sh.two(fb, 'usb_fb_600r', '+3V3', rail)
    sh.pwr_flag(rail)                                  # rail behind a bead: tell ERC it is driven
    sh.two(c_bulk, 'usb_c_10u_0603', rail, 'GND')
    for c, n in zip(c_dec, HUB_SUPPLY):
        sh.two(c, 'usb_c_100n', rail, 'GND', fields={'Place': f'at hub pin {n}'})
    sh.two(c_crf, 'usb_c_100n', 'CRFILT', 'GND')       # pin 14: "up to 0.1 uF low-ESR", unchanged in rev E
    sh.two(c_pll, 'usb_c_100n', 'PLLFILT', 'GND')      # pin 34
    sh.two(r_bias, 'usb_r_12k', 'RBIAS', 'GND')        # pin 35: 12.0 k 1 %
    x = sh.part(y, 'usb_xtal_24m')
    x.pins({'1/1': xi, '3/3': xo, '2/G': 'GND'})       # YXC: 1 and 3 crystal, 2 and 4 lid (pin 4 stacked on 2)
    sh.two(c_xi, 'usb_c_18p', xi, 'GND')
    sh.two(c_xo, 'usb_c_18p', xo, 'GND')


def _leaf(design, name, title, hub_ref, y_ref, base, c_en, tuners, x_tag):
    """One leaf hub page.  ``base`` = 330 (leaf A) or 350 (leaf B); ``tuners`` = tuner numbers of ports 1..4."""
    sh = design.sheet(name, title)
    sh.port('UP_P', 'bidirectional', side='left')      # from the root hub port, D+
    sh.port('UP_N', 'bidirectional', side='left')      # D-
    sh.port('EN', 'input', side='left')                # root PRTPWR through 1 k: RESET_N and VBUS_DET of this hub
    rail, xi, xo = f'+3V3_HUB{x_tag}', f'X{x_tag}_IN', f'X{x_tag}_OUT'
    r = lambda n: f'R{base + n}'
    c = lambda n: f'C{base + n}'

    sh.block(f'Leaf hub {hub_ref}: ports 1-4 = T{tuners[0]}-T{tuners[-1]}', col_height=150)
    m = _hub_common(rail, xi, xo)
    m.update({31: 'UP_P', 30: 'UP_N', 26: 'EN', 27: 'EN',
              22: 'NON_REM1', 28: 'SUSP_IND', 24: 'CFG_SEL0', 25: 'CFG_SEL1'})
    for k, t in zip((1, 2, 3, 4), tuners):
        dm, dp, pwr, ocs = HUB_PORT[k]
        m.update({dp: f'USB_T{t}_P', dm: f'USB_T{t}_N', pwr: f'PRTPWR{k}', ocs: f'OCS_N{k}'})
    _hub(sh, hub_ref, m)

    sh.block('Reset / enable, straps, status LED')
    sh.two(c_en, 'usb_c_100n', 'EN', 'GND', fields={'Place': f'at {hub_ref} pins 26/27'})
    sh.two(r(6), 'usb_r_47k', rail, 'NON_REM1')        # pin 22 = 1
    sh.two(r(7), 'usb_r_47k', rail, 'SUSP_IND')        # pin 28 NON_REM0 = 1 -> NON_REM = 11, LED active low
    sh.two(r(8), 'usb_r_10k', 'CFG_SEL0', 'GND')       # pin 24 = 0
    sh.two(r(9), 'usb_r_47k', 'CFG_SEL1', 'GND')       # pin 25 = 0 -> CFG_SEL = 00
    # active-low LED (MCHP Fig. 3-6 "strap high"): rail -> LED -> 1 k -> pin 28
    sh.part(f'D{base + 1}', 'usb_led_red').pins({'2/A': rail, '1/K': 'LED_K'})
    sh.two(r(11), 'usb_r_1k', 'LED_K', 'SUSP_IND')
    sh.note('Straps (sampled when RESET_N rises, MCHP 5.5.1.1):\n'
            'CFG_SEL[1:0] = 00: default configuration, self-powered,\n'
            '  individual port power, individual over-current (Table 5-1)\n'
            'NON_REM[1:0] = 11: ports 1-3 non-removable, LED active low\n'
            'BC_EN1-4 = 0 (internal pull-down + 110 k to GND): no battery charging\n'
            f'LED D{base + 1}: lit = this hub configured and not suspended')

    sh.block('Supply (+3V3 -> bead -> ' + rail + '), filter pins, bias, clock', strip_width=150)
    _hub_support(sh, rail, xi, xo, y_ref, f'FB{base + 1}', c(0), [c(n) for n in range(1, 7)], c(7), c(8),
                 c(9), c(10), r(1))

    sh.block('Port power control and over-current pull-ups (ARCHITECTURE U2, U3)')
    for k, t in zip((1, 2, 3, 4), tuners):
        sh.two(r(11 + k), 'usb_r_10k', rail, f'OCS_N{k}')                    # U2: OCS_N inactive
        sh.two(f'R{380 + t}', 'usb_r_100k', f'PRTPWR{k}', f'PWR_EN_{t}')     # U3: series 100 k
        sh.two(f'R{390 + t}', 'usb_r_10k', f'PRTPWR{k}', 'GND')              # U3: strap pull-down AT THE HUB PIN
        if STAGGER[k]:
            sh.two(f'C{380 + t}', STAGGER[k], f'PWR_EN_{t}', 'GND')          # U3: stagger
    sh.note('PWR_EN_n drives the EN pin of the 3.3 V LDO in tuner cell n (ruling T8).\n'
            'Stagger capacitor, ports 1..4: none / 10n / 22n / 100n\n'
            '(tau 0 / 1 / 2.2 / 10 ms with the 100k series resistor).\n'
            'Rn9x 10k sits AT THE HUB PIN: it is the BC_EN strap (= 0).\n'
            'A charged stagger capacitor puts <= 0.30 V on the strap pin\n'
            '(3.3 V x 10k / 110k; VIL = 0.8 V), so the strap always reads 0.\n'
            'High level at the LDO EN pin: 3.3 V (EN current 10 nA).\n'
            'Hold a port off for >= 1 s when power-cycling a tuner.')
    return sh


def _root(design):
    """Root hub page: U301, upstream to J301, port 1 -> leaf A, port 2 -> leaf B, ports 3 and 4 disabled."""
    sh = design.sheet('usb_root', 'USB: root hub (U301)')
    for n in ('UP_P', 'UP_N'):
        sh.port(n, 'bidirectional', side='left')       # upstream pair from L301
    sh.port('RST_N', 'input', side='left')             # HUB_RST_N
    sh.port('VBUS_DET', 'input', side='left')          # VBUS_OK
    for n in ('DNA_P', 'DNA_N', 'DNB_P', 'DNB_N'):
        sh.port(n, 'bidirectional', side='right')      # port 1 -> leaf A, port 2 -> leaf B
    sh.port('EN_A', 'output', side='right')            # root PRTPWR1 through 1 k: reset + VBUS_DET of leaf A
    sh.port('EN_B', 'output', side='right')

    sh.block('Root hub U301: port 1 -> leaf A, port 2 -> leaf B, ports 3/4 disabled', col_height=150)
    rail = '+3V3_HUB0'
    m = _hub_common(rail, 'X0_IN', 'X0_OUT')
    m.update({31: 'UP_P', 30: 'UP_N', 26: 'RST_N', 27: 'VBUS_DET',
              2: 'DNA_P', 1: 'DNA_N', 4: 'DNB_P', 3: 'DNB_N',
              6: 'PRT_DIS_M3', 7: 'PRT_DIS_P3', 8: 'PRT_DIS_M4', 9: 'PRT_DIS_P4',
              12: 'LEAFA_PWR', 16: 'LEAFB_PWR',
              22: 'NON_REM1', 28: 'SUSP_IND', 24: 'CFG_SEL0', 25: 'HS_IND'})
    m.update({n: NC for n in (13, 17, 19, 21, 18, 20)})            # OCS_N1-4 (internal pull-up), PRTPWR3/4
    _hub(sh, 'U301', m)

    sh.block('Straps, branch enables, status LEDs')
    for ref, net in (('R312', 'PRT_DIS_M3'), ('R313', 'PRT_DIS_P3'), ('R314', 'PRT_DIS_M4'), ('R315', 'PRT_DIS_P4')):
        sh.two(ref, 'usb_r_10k', rail, net)            # both pins of a port pulled up = port disabled
    sh.two('R316', 'usb_r_47k', rail, 'NON_REM1')      # pin 22 = 1
    sh.two('R317', 'usb_r_47k', 'SUSP_IND', 'GND')     # pin 28 NON_REM0 = 0 -> NON_REM = 10, LED active high
    sh.two('R318', 'usb_r_10k', 'CFG_SEL0', 'GND')     # pin 24 = 0
    sh.two('R319', 'usb_r_47k', 'HS_IND', 'GND')       # pin 25 CFG_SEL1 = 0, LED active high
    # active-high LEDs (MCHP Fig. 3-6 "strap low"): pin -> 1 k -> LED -> GND
    sh.two('R320', 'usb_r_1k', 'HS_IND', 'LED_HS_A')
    sh.part('D310', 'usb_led_red').pins({'2/A': 'LED_HS_A', '1/K': 'GND'})          # "HS": upstream is High-Speed
    sh.two('R321', 'usb_r_1k', 'SUSP_IND', 'LED_HOST_A')
    sh.part('D311', 'usb_led_red').pins({'2/A': 'LED_HOST_A', '1/K': 'GND'})        # "HOST": configured, active
    sh.two('R322', 'usb_r_10k', 'LEAFA_PWR', 'GND')    # strap-safe pull-down: BC_EN1 = 0 against 2 CMOS inputs
    sh.two('R323', 'usb_r_10k', 'LEAFB_PWR', 'GND')
    sh.two('R324', 'usb_r_1k', 'LEAFA_PWR', 'EN_A')    # 1 k + 100 nF (C321 on the leaf page) = 0.1 ms
    sh.two('R325', 'usb_r_1k', 'LEAFB_PWR', 'EN_B')
    sh.note('Straps (sampled when RESET_N rises, MCHP 5.5.1.1):\n'
            'CFG_SEL[1:0] = 00: default configuration, self-powered,\n'
            '  individual port power, individual over-current (Table 5-1)\n'
            'NON_REM[1:0] = 10: ports 1, 2 non-removable, LEDs active high\n'
            'Ports 3, 4 disabled: 10 k pull-up on both data pins\n'
            'BC_EN1/2 = 0 (10 k to GND); PRTPWR3/4 and OCS_N1-4 open (internal pulls)\n'
            'PRTPWR1/2 = reset + VBUS_DET of leaf A / B (branch enable)\n'
            'D310 "HS": lit = upstream link is High-Speed; D311 "HOST": configured')

    sh.block('Supply (+3V3 -> bead -> ' + rail + '), filter pins, bias, clock', strip_width=150)
    _hub_support(sh, rail, 'X0_IN', 'X0_OUT', 'Y301', 'FB301', 'C310', [f'C{n}' for n in range(311, 317)],
                 'C317', 'C318', 'C319', 'C320', 'R311')
    return sh


def build(design):
    """Entry point: creates the USB sheet (plus the root-hub page and the two leaf pages) and returns it."""
    sh = design.sheet('usb', 'USB: upstream port, reset chain, hub tree')

    # ------------------------------------------------------------------ upstream port (spec 03 section 2, 3.7)
    sh.block('Upstream port: USB-C (data only), CC, ESD, common-mode choke', col_height=150)
    j = sh.part('J301', 'usb_conn_usbc_16p')
    j.pins({'A1/GND': 'GND',                           # A1, A12, B1, B12 are one stacked node in the symbol
            'A4/VBUS': 'VBUS_UP',                      # A4, A9, B4, B9 likewise
            'A5/CC1': 'CC1', 'B5/CC2': 'CC2',
            'A6/D+': 'USB_CONN_P', 'B6/D+': 'USB_CONN_P',      # HRO table: A6 DP1, B6 DP2
            'A7/D-': 'USB_CONN_N', 'B7/D-': 'USB_CONN_N',      # A7 DN1, B7 DN2
            'S1/SHIELD': 'GND'})                       # shell straight to the ground plane (spec 03 3.7)
    j.nc('A8', 'B8')                                   # SBU1, SBU2
    sh.two('R301', 'usb_r_5k1', 'CC1', 'GND')          # Rd, one per CC pin
    sh.two('R302', 'usb_r_5k1', 'CC2', 'GND')
    sh.two('D301', 'usb_tvs_pesd5v0f1bl', 'CC1', 'GND')
    sh.two('D302', 'usb_tvs_pesd5v0f1bl', 'CC2', 'GND')
    u304 = sh.part('U304', 'usb_esd_usblc6')
    u304.pins({'1/I/O1': 'USB_CONN_N', '6/I/O1': 'USB_CONN_N',      # routed through the pad pair, no stub
               '3/I/O2': 'USB_CONN_P', '4/I/O2': 'USB_CONN_P',
               '2/GND': 'GND', '5/VBUS': 'VBUS_UP'})
    l301 = sh.part('L301', 'usb_cmc_acm2012')
    l301.pins({'1/A': 'USB_CONN_P', '4/A': 'USB_UP_P',              # winding 1-4: D+
               '2/B': 'USB_CONN_N', '3/B': 'USB_UP_N'})             # winding 2-3: D-
    sh.note('90 ohm pairs (net class USB90): USB_CONN_P/N, USB_UP_P/N,\n'
            'HUBA_P/N, HUBB_P/N, USB_T1..8_P/N.  _P = D+, _N = D-.\n'
            'No series parts, no test points, no stubs on any pair.')

    # ------------------------------------------------------------------ VBUS sense and reset (spec 03 3.4, U4)
    sh.block('VBUS sense (never a supply) and reset chain')
    sh.pwr_flag('VBUS_UP')                             # connector-fed net
    sh.two('C301', 'usb_c_1u_50v_0603', 'VBUS_UP', 'GND')
    sh.two('R307', 'usb_r_22k', 'VBUS_UP', 'GND')      # ruling U4, fitted across C301: see the module docstring
    sh.two('R303', 'usb_r_68k', 'VBUS_UP', 'VBUS_SENSE')
    sh.two('R304', 'usb_r_100k', 'VBUS_SENSE', 'GND')
    sh.two('C302', 'usb_c_100n', 'VBUS_SENSE', 'GND')
    u305 = sh.part('U305', 'usb_buf_74lvc1g17')        # NXP Table 3: 1 n.c., 2 A, 3 GND, 4 Y, 5 VCC
    u305.pins({2: 'VBUS_SENSE', 4: 'VBUS_OK', '5/VCC': '+3V3', '3/GND': 'GND'})
    u305.nc('1/NC')
    sh.two('C303', 'usb_c_100n', '+3V3', 'GND', fields={'Place': 'at U305'})
    u306 = sh.part('U306', 'usb_sup_tlv803s')          # TI DBZ: 1 GND, 2 RESET (open drain), 3 VDD
    u306.pins({'3/VDD': '+3V3', '1/GND': 'GND', '2/~{RESET}': 'HUB_RST_N'})
    sh.two('C304', 'usb_c_100n', '+3V3', 'GND', fields={'Place': 'at U306'})
    sh.two('R305', 'usb_r_10k', 'VBUS_OK', 'HUB_RST_N')            # wired AND: 3.3 V good AND host VBUS present
    sh.two('C305', 'usb_c_100n', 'HUB_RST_N', 'GND')
    sh.note('VBUS_OK = 1 for VBUS > 3.31 V, 0 below 1.48 V (68k / 100k, 74LVC1G17).\n'
            'HUB_RST_N high only if +3V3 > 2.93 V for 200 ms AND VBUS_OK.\n'
            'No host: all hubs in reset, all PWR_EN low, nothing driven into the cable.\n'
            'R307 discharges C301 on unplug (19.5 ms); VBUS load 0.27 mA.')

    # ------------------------------------------------------------------ hub tree (one page per hub)
    sh.block('Hub tree: root hub and two leaf hubs (one page each)')
    sh.add(_root(design), 'Root', ports={'UP_P': 'USB_UP_P', 'UP_N': 'USB_UP_N', 'RST_N': 'HUB_RST_N',
                                         'VBUS_DET': 'VBUS_OK', 'DNA_P': 'HUBA_P', 'DNA_N': 'HUBA_N',
                                         'DNB_P': 'HUBB_P', 'DNB_N': 'HUBB_N', 'EN_A': 'LEAFA_EN', 'EN_B': 'LEAFB_EN'})
    leaf_a = _leaf(design, 'usb_leaf_a', 'USB: leaf hub A (U302), tuners T1-T4', 'U302', 'Y302', 330, 'C321',
                   (1, 2, 3, 4), 1)
    leaf_b = _leaf(design, 'usb_leaf_b', 'USB: leaf hub B (U303), tuners T5-T8', 'U303', 'Y303', 350, 'C322',
                   (5, 6, 7, 8), 2)
    sh.add(leaf_a, 'LeafA', ports={'UP_P': 'HUBA_P', 'UP_N': 'HUBA_N', 'EN': 'LEAFA_EN'})
    sh.add(leaf_b, 'LeafB', ports={'UP_P': 'HUBB_P', 'UP_N': 'HUBB_N', 'EN': 'LEAFB_EN'})
    return sh

