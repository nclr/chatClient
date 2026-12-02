"""USB subsystem: USB-C upstream port -> root USB2514BI -> two leaf USB2514BI -> eight tuner cells.

Sheet instance "USB" (references 300-399).  Four pages:
    usb          J301 upstream port, ESD, common-mode choke, VBUS sense, reset chain, hub tree
    usb_root     root hub U301 (root ports 1, 2 used; 3, 4 disabled)  (sheet instance USB/Root)
    usb_leaf_a   leaf hub A = U302 (root port 1), tuners T1-T4      (sheet instance USB/LeafA)
    usb_leaf_b   leaf hub B = U303 (root port 2), tuners T5-T8      (sheet instance USB/LeafB)

Authority: docs/research/03_usb_hub.md section 3, as amended by docs/ARCHITECTURE.md rulings U1-U6 and by the
audit rulings S11-S14, S17 (ARCHITECTURE section 8, which overrides the earlier text):
    U1  3 x USB2514BI-AEZG-TR (C58940); one 24 MHz crystal per hub; no external 1 M across the crystals
    U2  no TPS2051B switches, bleed resistors or their capacitors; each leaf OCS_N1..4 has 10 k to that hub's 3.3 V
    U3  (as re-ruled, S2) leaf PRTPWRn has 10 k to GND directly at the hub pin; PRTPWRn -> 100 k -> PWR_EN_n
    U4  reset chain, VBUS sensing, connector, ESD array, choke as spec 03; plus a 22 k VBUS bleed (R307, see below)
    U5  leaf A ports 1-4 = T1-T4, leaf B ports 1-4 = T5-T8
    S11 U304 pin 5 (clamp rail of the ESD array) is NOT on VBUS_UP: own net ESD_VCLAMP with C306 100 nF only
    S12 root PRTPWR1/2 (BC_EN straps, branch enables): R322/R323 = 2.2 k to GND at the pin, R324/R325 = 22 k in series
    S13 root OCS_N1 / OCS_N2: R326 / R327 10 k to the root hub rail +3V3_HUB0 (OCS_N3/4 of the disabled ports stay open)
    S14 stagger capacitor PWR_EN_n to GND: none / 100 n / 220 n / 470 n for leaf ports 1..4 (100 k series, 10 k strap
        pull-down unchanged); the 1 nF at each LDO EN pin is inside the tuner cell (sheets/tuner_cell.py, C46)
    S17 1.0 mm test pads TP301-TP305 (VBUS_UP, VBUS_OK, HUB_RST_N, LEAFA_EN, LEAFB_EN) and TP381 / TP384 / TP385 /
        TP388 (PWR_EN_1 / _4 / _5 / _8); none on a USB data pair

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
    J301 A6+B6 (DP1, DP2) -> USB_CONN_P -> U304 I/O2 (3+4) -> L301 2..3 (winding B) -> USB_UP_P -> U301.31 USBDP_UP
    J301 A7+B7 (DN1, DN2) -> USB_CONN_N -> U304 I/O1 (1+6) -> L301 1..4 (winding A) -> USB_UP_N -> U301.30 USBDM_UP

L301 winding assignment, ruling B2 (ARCHITECTURE section 11, pin assignment only).  As first captured D+ was on
winding A (1 -> 4) and D- on winding B (2 -> 3).  With L301 rotated 180 degrees between U304 and U301 in the USB root
layout, that order forced a P/N twist (two vias per line) on each side of the choke (docs/layout/usb.md F2).  The
windings are swapped: D+ enters pin 2 and leaves pin 3, D- enters pin 1 and leaves pin 4.  Both lines still enter
on the pin 1/2 side and leave on the 3/4 side, so the part is still a common-mode choke (TDK: "no polarity"); no
winding is connected in reverse.  The path J301 -> U304 -> L301 -> U301 is then planar on L1 for both lines
(proof from the placed pad geometry: docs/footprints/usb.md section 4.2).  U304's channels are unchanged.
    U301.2/.1 (DP/DM DN1) -> HUBA_P/HUBA_N -> U302.31/.30;  U301.4/.3 (DN2) -> HUBB_P/HUBB_N -> U303.31/.30
    leaf port k: USBDP_DNk -> USB_Tn_P, USBDM_DNk -> USB_Tn_N  (cell: USB_DP = RTL2832U HSDP, USB_DM = HSDM)

R307 (22 k), ruling U4 as amended: fitted across C301 (VBUS_UP to GND), not across the sense-node capacitor C302
(in parallel with R304 it would turn the 68 k / 100 k divider into 68 k / 18 k and the root hub would never leave
reset).  After the cable is pulled, C301 (1 uF) discharges through R307 || (R303 + R304) = 19.45 k: tau 19.5 ms.

VBUS-absent latch, ruling S11.  As first captured, U304 pin 5 was on VBUS_UP.  The USBLC6-2 has a diode from each
I/O pin to pin 5 (ST Fig. 1), so with the cable pulled the root hub's own D+ pull-up (1.5 k to 3.3 V, upstream port
still attached) fed VBUS_UP through U304: 2.4 .. 2.6 V on VBUS_UP, 1.44 .. 1.55 V on VBUS_SENSE, above the highest
VT- of U305 (1.36 V at 3.3 V) - VBUS_OK stayed high and the board never saw the unplug.  The earlier claim of this file and of
docs/footprints/usb.md that nothing can back-power VBUS_UP was wrong.  Now pin 5 is the local net ESD_VCLAMP with
C306 (100 nF) to GND and nothing else: the clamp rail floats to the data-line level and has no path to VBUS_UP.
VBUS_UP then really decays with 19.5 ms (exactly: 20.3 ms and 3.9 ms, two capacitors): VBUS_SENSE crosses VT- of
U305 after 24.5 ms typ (20.2 .. 27.1 ms for VT- max .. min at 3.3 V with nominal parts; 15.1 .. 33.0 ms over part
tolerances and VBUS 4.4 .. 5.5 V), the root hub is in reset 1.4 ms later, and VBUS_UP is below 0.8 V after 37.0 ms
(43.3 ms worst case).  Numbers: docs/footprints/usb.md section 6 (script design/standalone/usb/tools/usb_calc.py,
items 2 and 2a).

BC_EN straps (S2, S12, S14).  PRTPWRn of a USB2514B is also the strap BC_ENn, read when RESET_N rises; a capacitor
behind a series resistor that is still charged must not be read as 1.  Every PRTPWR pin that drives an RC network
therefore has its pull-down AT THE PIN and a series resistor ten times larger: leaves 10 k / 100 k (stagger
capacitors), root 2.2 k / 22 k (C321 / C322 at the leaf RESET_N + VBUS_DET).  A capacitor charged to 3.3 V puts at
most 3.3 V x 1/11 = 0.30 V on the strap pin (VIL 0.8 V), whatever its value, so S14 could return to large stagger
capacitors.  History: docs/footprints/usb.md section 6.5.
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
STAGGER = {1: None, 2: 'usb_c_100n', 3: 'usb_c_220n', 4: 'usb_c_470n'}      # ARCHITECTURE S14 (replaces S2's values)

# ---- PWR_EN timing, computed here so that the note on the leaf pages cannot disagree with the fitted values
# (same formulas as design/standalone/usb/tools/usb_calc.py item 4; TLV755P EN: off below 0.3 V, on above 1.0 V)
_C_NF = {None: 0.0, 'usb_c_100n': 100.0, 'usb_c_220n': 220.0, 'usb_c_470n': 470.0}
_C_EN_NF, _R_SER_K, _R_STRAP_K = 1.0, 100.0, 10.0          # cell C46, R38x, R39x


def _fmt(ms):
    return f'{ms:.2f}' if ms < 0.095 else f'{ms:.1f}' if ms < 99.5 else f'{ms:.0f}'


def stagger_times():
    """[(tau, earliest on, latest on, latest off)] in ms for leaf ports 1..4.
    on: tau x ln(3.3 / (3.3 - Vth)), Vth 0.3 V with C -10 % / R -1 % .. 1.0 V with C +10 % / R +1 %;
    off: EN below 0.3 V from 3.6 V through 100 k + 10 k (hub pin released), C +10 %, R +1 %."""
    from math import log
    out = []
    for k in (1, 2, 3, 4):
        tau = _R_SER_K * (_C_NF[STAGGER[k]] + _C_EN_NF) * 1e-3
        out.append((tau, tau * 0.9 * 0.99 * log(3.3 / 3.0), tau * 1.1 * 1.01 * log(3.3 / 2.3),
                    tau * (_R_SER_K + _R_STRAP_K) / _R_SER_K * 1.1 * 1.01 * log(3.6 / 0.3)))
    return out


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
    sh.port('EN', 'input', side='left')                # root PRTPWR through 22 k: RESET_N and VBUS_DET of this hub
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
            'BC_EN1-4 = 0 (10 k to GND at each PRTPWR pin): no battery charging\n'
            f'LED D{base + 1}: lit = this hub configured and not suspended')

    sh.block('Supply (+3V3 -> bead -> ' + rail + '), filter pins, bias, clock', strip_width=150)
    _hub_support(sh, rail, xi, xo, y_ref, f'FB{base + 1}', c(0), [c(n) for n in range(1, 7)], c(7), c(8),
                 c(9), c(10), r(1))

    sh.block('Port power control and over-current pull-ups (ARCHITECTURE U2, U3, S14)')
    for k, t in zip((1, 2, 3, 4), tuners):
        sh.two(r(11 + k), 'usb_r_10k', rail, f'OCS_N{k}')                    # U2: OCS_N inactive
        sh.two(f'R{380 + t}', 'usb_r_100k', f'PRTPWR{k}', f'PWR_EN_{t}')     # U3: series 100 k
        sh.two(f'R{390 + t}', 'usb_r_10k', f'PRTPWR{k}', 'GND',              # U3: strap pull-down AT THE HUB PIN
               fields={'Place': f'at {hub_ref} pin {HUB_PORT[k][2]}'})
        if STAGGER[k]:
            sh.two(f'C{380 + t}', STAGGER[k], f'PWR_EN_{t}', 'GND')          # S14: stagger
    st = stagger_times()
    for t in (tuners[0], tuners[-1]):                                        # S17: first and last port of the leaf
        sh.part(f'TP{380 + t}', 'usb_tp_1mm0', fields={'Net': f'PWR_EN_{t}'}).pin(1, f'PWR_EN_{t}')
    sh.note('PWR_EN_n drives the EN pin of the 3.3 V LDO in tuner cell n (ruling T8).\n'
            'Stagger capacitor, ports 1..4: none / 100n / 220n / 470n (ruling S14),\n'
            'plus 1 nF at the LDO EN pin inside every cell (C46 of the cell).\n'
            'tau with the 100k series resistor: ' + ' / '.join(_fmt(t[0]) for t in st) + ' ms; the LDO turns on\n'
            '(EN 0.3..1.0 V, C +-10 %) after ' + ' / '.join(f'{_fmt(t[1])}-{_fmt(t[2])}' for t in st) + ' ms.\n'
            'Equal LDO thresholds: >= 0.95 ms between consecutive ports.\n'
            'Rn9x 10k sits AT THE HUB PIN: it is the BC_EN strap (= 0).\n'
            'A charged stagger capacitor puts <= 0.30 V on the strap pin\n'
            '(3.3 V x 10k / 110k; VIL = 0.8 V), so the strap always reads 0.\n'
            'High level at the LDO EN pin: 3.3 V (EN current 10 nA).\n'
            'Port off: EN below 0.3 V after up to ' + ' / '.join(_fmt(t[3]) for t in st) + ' ms.\n'
            'Hold a port off for >= 1 s when power-cycling a tuner.\n'
            f'TP{380 + tuners[0]} / TP{380 + tuners[-1]}: 1.0 mm test pads on PWR_EN_{tuners[0]} / PWR_EN_{tuners[-1]} (S17).')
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
    sh.port('EN_A', 'output', side='right')            # root PRTPWR1 through 22 k: reset + VBUS_DET of leaf A
    sh.port('EN_B', 'output', side='right')

    sh.block('Root hub U301: port 1 -> leaf A, port 2 -> leaf B, ports 3/4 disabled', col_height=150)
    rail = '+3V3_HUB0'
    m = _hub_common(rail, 'X0_IN', 'X0_OUT')
    m.update({31: 'UP_P', 30: 'UP_N', 26: 'RST_N', 27: 'VBUS_DET',
              2: 'DNA_P', 1: 'DNA_N', 4: 'DNB_P', 3: 'DNB_N',
              6: 'PRT_DIS_M3', 7: 'PRT_DIS_P3', 8: 'PRT_DIS_M4', 9: 'PRT_DIS_P4',
              12: 'LEAFA_PWR', 16: 'LEAFB_PWR',
              13: 'OCS_N1', 17: 'OCS_N2',                          # S13: 10 k to the root hub rail (R326, R327)
              22: 'NON_REM1', 28: 'SUSP_IND', 24: 'CFG_SEL0', 25: 'HS_IND'})
    m.update({n: NC for n in (19, 21, 18, 20)})                    # OCS_N3/4 (internal pull-up), PRTPWR3/4: ports disabled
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
    # S12 = the S2 recipe on the root: strap pull-down AT THE PIN, series resistor ten times larger
    sh.two('R322', 'usb_r_2k2', 'LEAFA_PWR', 'GND', fields={'Place': 'at U301 pin 12'})    # BC_EN1 = 0
    sh.two('R323', 'usb_r_2k2', 'LEAFB_PWR', 'GND', fields={'Place': 'at U301 pin 16'})    # BC_EN2 = 0
    sh.two('R324', 'usb_r_22k', 'LEAFA_PWR', 'EN_A')   # 22 k x 100 nF (C321 on the leaf page) = 2.2 ms
    sh.two('R325', 'usb_r_22k', 'LEAFB_PWR', 'EN_B')   # 22 k x C322
    sh.two('R326', 'usb_r_10k', rail, 'OCS_N1')        # S13: over-current input of port 1 held inactive
    sh.two('R327', 'usb_r_10k', rail, 'OCS_N2')        # S13: port 2
    sh.note('Straps (sampled when RESET_N rises, MCHP 5.5.1.1):\n'
            'CFG_SEL[1:0] = 00: default configuration, self-powered,\n'
            '  individual port power, individual over-current (Table 5-1)\n'
            'NON_REM[1:0] = 10: ports 1, 2 non-removable, LEDs active high\n'
            'Ports 3, 4 disabled: 10 k pull-up on both data pins\n'
            'BC_EN1/2 = 0: R322 / R323 2.2 k to GND AT THE PIN (ruling S12)\n'
            'PRTPWR1/2 -> R324 / R325 22 k -> reset + VBUS_DET of leaf A / B\n'
            '  (branch enable; 2.2 ms with C321 / C322; a charged C321 / C322\n'
            '  puts <= 0.30 V on the strap pin, VIL = 0.8 V)\n'
            '  leaf input high level >= 2.46 V at a 3.0 V rail with 2 x 10 uA\n'
            '  leakage through 22 k (VIH = 2.0 V); measure at TP304 / TP305\n'
            'OCS_N1/2: R326 / R327 10 k to the hub rail (ruling S13)\n'
            'PRTPWR3/4, OCS_N3/4 (disabled ports): open, internal pulls\n'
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
               '2/GND': 'GND',
               '5/VBUS': 'ESD_VCLAMP'})                             # S11: clamp rail, NOT VBUS_UP (module docstring)
    sh.two('C306', 'usb_c_100n', 'ESD_VCLAMP', 'GND', fields={'Place': 'at U304 pins 5/2'})
    l301 = sh.part('L301', 'usb_cmc_acm2012')
    l301.pins({'2/B': 'USB_CONN_P', '3/B': 'USB_UP_P',              # winding B 2-3: D+  (ruling B2)
               '1/A': 'USB_CONN_N', '4/A': 'USB_UP_N'})             # winding A 1-4: D-  (ruling B2)
    sh.note('90 ohm pairs (net class USB90): USB_CONN_P/N, USB_UP_P/N,\n'
            'HUBA_P/N, HUBB_P/N, USB_T1..8_P/N.  _P = D+, _N = D-.\n'
            'No series parts, no test points, no stubs on any pair.\n'
            'U304 pin 5 = ESD_VCLAMP: C306 100 nF to GND and NOTHING else\n'
            '(ruling S11). On VBUS_UP it let the hub D+ pull-up hold\n'
            'VBUS_UP at 2.5 V after unplug, so VBUS_OK never fell.')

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
    for ref, net in (('TP301', 'VBUS_UP'), ('TP302', 'VBUS_OK'), ('TP303', 'HUB_RST_N'),
                     ('TP304', 'LEAFA_EN'), ('TP305', 'LEAFB_EN')):         # S17: 1.0 mm pads
        sh.part(ref, 'usb_tp_1mm0', fields={'Net': net}).pin(1, net)
    sh.note('VBUS_OK = 1 for VBUS > 3.31 V, 0 below 1.48 V (68k / 100k, 74LVC1G17).\n'
            'HUB_RST_N high only if +3V3 > 2.93 V for 200 ms AND VBUS_OK.\n'
            'No host: all hubs in reset, all PWR_EN low, nothing driven into the cable.\n'
            'Unplug: C301 discharges through R307 || (R303 + R304), tau 19.5 ms;\n'
            'VBUS_OK falls after 24.5 ms typ (15-33 ms), VBUS_UP < 0.8 V after 37 ms\n'
            '(43 ms worst case). Nothing on this board can feed VBUS_UP (S11).\n'
            'VBUS load 0.26 mA. First article: pull the cable while enumerated,\n'
            'TP301 must fall below 0.8 V and D311 go dark within about 50 ms.\n'
            'TP301-TP305: 1.0 mm test pads (ruling S17), LEAFA_EN / LEAFB_EN =\n'
            'RESET_N + VBUS_DET of leaf A / B.')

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

