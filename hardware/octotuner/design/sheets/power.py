"""Power subsystem and board-level mechanical / production items.

Sheet instance "Power" (references 400-499).  Three pages:
    power        (sheet instance Power)        DC jack J401 -> common-mode choke L403 -> fuse F401 ->
                 reverse-polarity FET Q401 -> TVS D401 -> bead FB401 -> VIN_PROT (bulk C404, power LED D403,
                 fan header J402);  BUCK1 U401 LM61460 VIN_PROT -> VMID 4.03 V (402 kHz, L401 6.8 uH, 8 x 22 uF);
                 U404 TLV75733P VMID -> +3V3 (hub rail, always on);  test points of these nets
    power_rf5v   (sheet instance Power/RF5V)   BUCK2 U402 TPS62933F VIN_PROT -> +5V5_PRE 5.52 V (500 kHz,
                 L402 10 uH);  U403 TLV76750 +5V5_PRE -> +5V_RF 5.0 V (LNA rail);  its test points
    power_mech   (sheet instance Power/Mech)   6 x M3 mounting holes, 3 fiducials, ground test loops and pads
The child pages have no ports: they use the global power nets only (VIN_PROT, +5V_RF, GND).

Authority: docs/research/04_power.md sections 3, 5, 8 as amended by docs/ARCHITECTURE.md:
    P1  architecture B.  The eight per-cell LDOs (TLV75533P, bead, capacitors) are NOT here: they are inside the
        tuner cell (ruling T8, sheets/tuner_cell.py).  PWR_EN_n and its pull-down live on the USB sheet (U3).
    P2  superseded by S15 (ARCHITECTURE section 8): the pre-regulator target is 5.50 V +-0.05 V nominal from Basic
        1 % resistors.  BUCK2 feedback: upper leg R433 47 k + R436 12 k in series = 59 k, lower leg R434 10 k:
        0.8 V x (1 + 59 k / 10 k) = 5.52 V.  Why three resistors: the TPS62933 data sheet (9.3.4) recommends a lower
        resistor of 10 k and an upper one of 10 k .. 300 k; with 10 k the upper leg must be 58.1 .. 59.4 k for
        5.45 .. 5.55 V, and no single Basic 1 % value exists there (59 k is E96, catalogue search 2026-12-02: no
        Basic or Preferred part in 0402 or 0603).  47 k, 12 k and 10 k are Basic 0402 lines the board already has.
        Two-resistor alternatives that were not taken: 30 k (Basic only in 0603) / 5.1 k = 5.51 V and 33 k / 5.6 k
        (5.6 k Basic only in 0603) = 5.51 V; both halve the recommended lower resistor and leave 8 .. 14 mV less
        headroom at the LDO.  The net that spec 04 calls +6V2_PRE (and the first capture +5V8_PRE) is named
        +5V5_PRE (local net) so that the name does not state a wrong voltage.
    P3  VMID has 8 x 22 uF positions: C421-C426, C428, C429 (C427 stays the 100 nF of spec 04 5.1.1).
        The feed-forward network C418 + R418 stays (C418 is the tuning element, 10-33 pF).
    P4  R420 (VMID_PG -> hub reset) does not exist.  VMID_PG = pull-up R419 + test point TP405 only.
    P5  input 9-20 V, 12 V nominal, centre positive; no over-voltage cut-off.  Silkscreen text at J401 is carried
        in the symbol field "Silk".
    P6  fan header J402 on VIN_PROT through the 0 ohm link R403.
    S16 R403 is an 0805 jumper (C17477: < 50 mohm, rated 2 A, 5 A overload; the 0402 link was rated 1 A);
        silkscreen at J402 "FAN = VIN (9-20 V)  1 = +  2 = -" (field "Silk"): the header carries the adapter voltage.
    M5  6 x M3 mounting holes;  spec 05 4.3: 3 fiducials;  spec 05 7.1: 4 ground loops.
    V10 two more GND test pads TP413 (about (219, 62), near TP403 / TP405 / TP409) and TP414 (about (215, 40),
        between TP402 and TP404): 1.0 mm bare pads like S17, so that every power test pad has GND within 10 mm.

Interface (ARCHITECTURE section 4): power nets VIN_JACK, VIN_PROT, VMID, +3V3, +5V_RF, GND.  No ports, no global
signal nets.  Every other net is local to its page (/Power/<name>, /Power/RF5V/<name>).

Pin numbers: docs/footprints/power.md section 2 gives the datasheet page for each; every multi-pin part below is
connected with "number/name", so the toolchain rejects a number that does not carry the expected name.
    U401  docs/datasheets/LM61460_C2864505.pdf   Fig. 6-1 / Table 6-1 (p.3)
    U402  docs/datasheets/TPS62933F_C5219272.pdf Fig. 7-1 / Table 7-1 (p.3)
    U404  docs/datasheets/TLV757P_C2868428.pdf   pin table p.3 (DRV)
    U403  docs/datasheets/TLV767_C2872569.pdf    Fig. 5-2 / Table 5-1 (p.3-4, fixed DRV)
    L403  docs/datasheets/TDK_ACM7060-701-2PL_C78246.pdf  circuit diagram p.3 (windings 1-4 and 2-3)
    J401  docs/datasheets/CUI_PJ-102AH_C3096093.pdf       schematic p.2 (1 centre pin, 2 sleeve, 3 switch)
    Q401  docs/datasheets/AOD4185_C400894.pdf             p.1 (DPAK top view: G, D = tab, S)

Mounting holes: connected DIRECTLY to GND, no 0 ohm link (reasons in the note on the sheet and in
docs/footprints/power.md section 5).
"""
from octo import NC

# ---------------------------------------------------------------------------------------------- numbers
# Computed here so that the notes on the sheet can never disagree with the fitted values.
R416, R417 = 100e3, 33e3                 # BUCK1 feedback (ohm)
R433, R436, R434 = 47e3, 12e3, 10e3      # BUCK2 feedback (ohm), ruling S15: upper leg R433 + R436, lower leg R434
R_FBT = R433 + R436                      # two 1 % resistors in series stay within 1 %
R413 = 33e3                              # BUCK1 RT
R414, R415 = 100e3, 20e3                 # BUCK1 EN divider
R431, R432 = 510e3, 100e3                # BUCK2 EN divider
TOL = 0.01                               # resistor tolerance


def _div(vref_lo, vref, vref_hi, rt, rb):
    """(min, nominal, max) output of a feedback divider with 1 % resistors."""
    return (vref_lo * (1 + rt * (1 - TOL) / (rb * (1 + TOL))), vref * (1 + rt / rb),
            vref_hi * (1 + rt * (1 + TOL) / (rb * (1 - TOL))))


VMID_MIN, VMID_NOM, VMID_MAX = _div(0.99, 1.0, 1.01, R416, R417)              # LM61460 VFB 1 V +-1 % (DS 7.4)
PRE_MIN, PRE_NOM, PRE_MAX = _div(0.784, 0.800, 0.816, R_FBT, R434)            # TPS62933F VFB -40..150 C (DS 8.5)
PRE_MIN85, _, PRE_MAX85 = _div(0.788, 0.800, 0.812, R_FBT, R434)              # 0..85 C
PRE_LEAK = 0.15e-6 * R_FBT * (1 + TOL)                                        # FB input leakage 0.15 uA max raises the output
FB402_DROP = 0.012                                                            # BLM18PG221 0.1 ohm x 120 mA
LDO_NOM, LDO_HI = 5.00, 5.05                                                  # TLV76750 output, +1 % over temperature
HEAD_NOM = PRE_NOM - FB402_DROP - LDO_NOM                                     # headroom of U403, everything nominal
HEAD_MIN = PRE_MIN - FB402_DROP - LDO_NOM                                     # pre-regulator at its minimum, output nominal
HEAD_MIN_HI = PRE_MIN - FB402_DROP - LDO_HI                                   # ... and the LDO output at +1 %
HEAD_MIN85 = PRE_MIN85 - FB402_DROP - LDO_HI                                  # the same at 0..85 C junction of U402
assert 5.45 <= PRE_NOM <= 5.55 and PRE_MAX + PRE_LEAK < 5.8, 'ruling S15: 5.50 V +-0.05 V nominal, worst case below 5.8 V'
F_B1 = 1.0 / (R413 / 1e3 / 1.346e4 + 3.3e-5)                                  # kHz, LM61460 DS eq. 2
B1_ON = 1.263 * (1 + R414 / R415)                                             # LM61460 DS eq. 14
B1_OFF = B1_ON * (1 - 0.28)
B2_ON = 1.21 * (1 + R431 / R432) - 0.7e-6 * R431                              # TPS6293x DS eq. 3-5
B2_OFF = 1.17 * (1 + R431 / R432) - 2.1e-6 * R431


GND = 'GND'


def _helpers(sh):
    def cap(ref, key, net, place=None):
        sh.two(ref, key, net, GND, fields={'Place': place} if place else None)

    def tp(ref, net, key='pwr_tp_1mm5', place=None):
        sh.part(ref, key, fields={'Net': net, **({'Place': place} if place else {})}).pin(1, net)
    return cap, tp


def build(design):
    """Entry point: create the power sheet (and its two child pages) in ``design`` and return it."""
    sh = design.sheet('power', 'Power entry, BUCK1, hub LDO', paper='A2')
    cap, tp = _helpers(sh)

    # ------------------------------------------------------------------------------------------ input
    sh.block('DC input 9-20 V: jack, common-mode choke, fuse, reverse-polarity FET, TVS, bead')
    j401 = sh.part('J401', 'pwr_jack_pj102ah', fields={'Silk': '12 V DC (9-20 V), centre +'})
    j401.pins({'1/CENTER': 'VIN_JACK', '2/SLEEVE': 'GND_JACK', '3/SWITCH': 'GND_JACK'})
    sh.pwr_flag('VIN_JACK')                              # connector-fed net
    sh.two('C401', 'pwr_c_100n_50v_0603', 'VIN_JACK', 'GND_JACK', fields={'Place': 'at J401 pins'})
    sh.two('C402', 'pwr_c_1n_50v_0603', 'VIN_JACK', 'GND_JACK', fields={'Place': 'at J401 pins'})
    l403 = sh.part('L403', 'pwr_cmc_acm7060')
    l403.pins({'1/1A': 'VIN_JACK', '4/1B': 'VIN_CM',     # winding 1: positive conductor
               '2/2A': 'GND_JACK', '3/2B': GND})         # winding 2: return; the ONLY join of GND_JACK and GND
    sh.pwr_flag(GND)                                     # board ground is fed through L403
    sh.two('F401', 'pwr_fuse_3a', 'VIN_CM', 'VIN_FUSED')
    q401 = sh.part('Q401', 'pwr_q_aod4185')
    q401.pins({'2/D': 'VIN_FUSED', '3/S': 'VIN_RP', '1/G': 'RP_GATE'})        # drain towards the jack
    sh.two('R401', 'pwr_r_100k', 'RP_GATE', GND)
    sh.part('D402', 'pwr_zener_12v').pins({'1/K': 'VIN_RP', '2/A': 'RP_GATE'})          # limits VGS to 12 V
    sh.part('D401', 'pwr_tvs_smbj20a').pins({'1/K': 'VIN_RP', '2/A': GND})
    sh.two('C403', 'pwr_c_100n_50v_0603', 'VIN_RP', GND, fields={'Place': 'at D401'})
    sh.two('FB401', 'pwr_fb_mpz2012', 'VIN_RP', 'VIN_PROT')
    sh.pwr_flag('VIN_PROT')                              # rail behind a bead
    c404 = sh.part('C404', 'pwr_c_220u_35v')
    c404.pins({1: 'VIN_PROT', 2: GND})                   # pin 1 = +
    sh.note('Input 9-20 V DC, 12 V nominal, centre positive (ruling P5). 24 V is NOT allowed:\n'
            'D401 breaks down at 22.2-24.5 V. No over-voltage cut-off (P5).\n'
            'Reverse polarity: Q401 blocks (-40 V), D401 sits behind it.\n'
            'GND_JACK (jack sleeve, C401, C402, L403.2) is a small island; it meets GND only\n'
            'through L403 winding 2-3. Do not pour GND under the jack-side half of L403 on L1.\n'
            'Silkscreen at J401: "12 V DC (9-20 V), centre +".\n'
            'Surge path J401 - L403 - F401 - Q401 - D401 - GND: short, wide, own via group to L2.')

    sh.block('Power LED and fan header (on VIN_PROT)')
    sh.two('R402', 'pwr_r_4k7_0603', 'VIN_PROT', 'LED_A')
    sh.part('D403', 'pwr_led_green').pins({'2/A': 'LED_A', '1/K': GND})
    sh.two('R403', 'pwr_r_0r_0805', 'VIN_PROT', 'FAN_V')                      # S16: 0805 jumper, 2 A
    j402 = sh.part('J402', 'pwr_conn_xh2', fields={'Silk': 'FAN = VIN (9-20 V)  1 = +  2 = -'})
    j402.pins({'1/Pin_1': 'FAN_V', '2/Pin_2': GND})
    sh.note('D403 lit = input present and polarity correct (1.9 mA at 12 V).\n'
            'J402 = VIN, the adapter voltage (9-20 V), NOT a regulated 12 V: the fan\n'
            'must suit the adapter (12 V fan with a 12 V adapter only).\n'
            'Silkscreen at J402: "FAN = VIN (9-20 V)  1 = +  2 = -" (ruling S16).\n'
            'R403: 0805 jumper, < 50 mohm, rated 2 A (5 A overload); a short at the\n'
            'header is cleared by R403 or by F401 (3 A), whichever opens first.\n'
            'Remove R403 to disable the header. Place J402 near J401 (ruling M4).')

    # ------------------------------------------------------------------------------------------ BUCK1
    sh.block('BUCK1: U401 LM61460, VIN_PROT -> VMID')
    u401 = sh.part('U401', 'pwr_buck_lm61460')
    u401.pins({
        '8/VIN1': 'VIN_PROT', '12/VIN2': 'VIN_PROT',
        '9/PGND1': GND, '11/PGND2': GND, '3/AGND': GND,
        '7/EN/SYNC': 'B1_EN', '6/RT': 'B1_RT',
        '1/BIAS': 'B1_BIAS', '2/VCC': 'B1_VCC',
        '4/FB': 'B1_FB', '5/PGOOD': 'VMID_PG',
        '10/SW': 'B1_SW', '14/CBOOT': 'B1_CBOOT', '13/RBOOT': 'B1_RBOOT',
    })
    sh.two('L401', 'pwr_l_6u8_fxl1350', 'B1_SW', 'VMID')
    sh.pwr_flag('VMID')                                  # rail behind the inductor
    sh.two('C415', 'pwr_c_100n_50v_0603', 'B1_SW', 'B1_CBOOT', fields={'Place': 'at U401 pins 10/14'})
    sh.two('R411', 'pwr_r_100r_0603', 'B1_RBOOT', 'B1_CBOOT', fields={'Place': 'at U401 pins 13/14'})
    sh.two('R414', 'pwr_r_100k', 'VIN_PROT', 'B1_EN')
    sh.two('R415', 'pwr_r_20k', 'B1_EN', GND)
    sh.two('R413', 'pwr_r_33k', 'B1_RT', GND, fields={'Place': 'at U401 pin 6, return to pin 3'})
    sh.two('R412', 'pwr_r_10r', 'VMID', 'B1_BIAS')
    sh.pwr_flag('B1_BIAS')                               # supply pin fed through R412
    sh.two('C417', 'pwr_c_1u_50v_0603', 'B1_BIAS', GND, fields={'Place': 'at U401 pin 1'})
    sh.two('C416', 'pwr_c_1u_50v_0603', 'B1_VCC', GND, fields={'Place': 'at U401 pins 2/3'})
    sh.two('R416', 'pwr_r_100k', 'VMID', 'B1_FB', fields={'Place': 'at U401 pin 4; sense VMID at C421-C429'})
    sh.two('R417', 'pwr_r_33k', 'B1_FB', GND)
    sh.two('C418', 'pwr_c_22p', 'VMID', 'B1_FF')         # feed-forward: C418 + R418 in series across R416
    sh.two('R418', 'pwr_r_1k', 'B1_FF', 'B1_FB')
    sh.two('R419', 'pwr_r_100k', '+3V3', 'VMID_PG')
    sh.note(f'VMID = 1.000 V x (1 + 100k/33k) = {VMID_NOM:.3f} V ({VMID_MIN:.2f}-{VMID_MAX:.2f} V: reference +-1 %,\n'
            f'resistors 1 %). fsw = {F_B1:.0f} kHz (R413 33k, DS eq. 2).\n'
            f'UVLO by R414/R415: on {B1_ON:.2f} V, off {B1_OFF:.2f} V (DS eq. 14, 28 % hysteresis).\n'
            'R411 100R = slow switch-node edge (DS 8.3.8); bench option 0R.\n'
            'C418 22p + R418 1k = feed-forward, tuning element 10-33 pF (ruling P3).\n'
            'VMID_PG: open drain, R419 to +3V3, test point TP405 ONLY (ruling P4, no R420).\n'
            'U401 has no exposed pad: heat leaves through PGND1/PGND2/VIN pins; >= 6 ground vias\n'
            'within 2 mm of each PGND land, none in a land. B1_SW pour as small as possible.')

    sh.block('BUCK1 input capacitors (one pair at each VIN/PGND pin pair)', strip_width=110)
    cap('C411', 'pwr_c_10u_50v_1210', 'VIN_PROT', 'behind C413, U401 pins 8-9')
    cap('C413', 'pwr_c_100n_50v_0603', 'VIN_PROT', 'directly at U401 pins 8-9, same layer, no via in the loop')
    cap('C412', 'pwr_c_10u_50v_1210', 'VIN_PROT', 'behind C414, U401 pins 12-11')
    cap('C414', 'pwr_c_100n_50v_0603', 'VIN_PROT', 'directly at U401 pins 12-11, same layer, no via in the loop')

    sh.block('VMID output capacitors: 8 x 22 uF (ruling P3) + 100 nF', strip_width=150)
    for ref in ('C421', 'C422', 'C423', 'C424', 'C425', 'C426', 'C428', 'C429'):
        cap(ref, 'pwr_c_22u_1206', 'VMID', 'at L401 output, return to U401 PGND on L1')
    cap('C427', 'pwr_c_100n_50v_0603', 'VMID', 'at L401')
    sh.note('8 x 22 uF 25 V X5R 1206: -28.4 % at 4.03 V (Samsung curve, spec 04 app. C)\n'
            '= 126 uF effective. Ripple 0.98 A / (8 x 402 kHz x 126 uF) = 2.4 mVpp at 12 V in.\n'
            'VMID leaves this sheet as the L3 trunk to the eight cell LDOs (in the tuner cells).')

    # ------------------------------------------------------------------------------------------ hub LDO
    sh.block('Hub regulator: U404 TLV75733P, VMID -> +3V3 (always on)')
    sh.two('FB403', 'pwr_fb_220r_0603', 'VMID', 'VMID_H')
    sh.pwr_flag('VMID_H')                                # LDO input behind FB403
    sh.two('C451', 'pwr_c_10u_0805', 'VMID_H', GND, fields={'Place': 'at U404 pin 6'})
    sh.two('C452', 'pwr_c_100n', 'VMID_H', GND, fields={'Place': 'at U404 pin 6'})
    u404 = sh.part('U404', 'pwr_ldo_tlv75733')
    u404.pins({'6/IN': 'VMID_H', '4/EN': 'VMID_H', '1/OUT': '+3V3', '3/GND': GND,
               '2/NC': GND, '5/NC': GND,                 # no internal connection: grounded for copper area
               '7/EP': GND})                             # thermal pad
    cap('C453', 'pwr_c_10u_0805', '+3V3', 'at U404 pin 1')
    cap('C454', 'pwr_c_100n', '+3V3', 'at U404 pin 1')
    sh.note('+3V3 = hub rail (3 x USB2514BI, supervisor, VBUS buffer, hub LEDs): 3.30 V +-1.5 %.\n'
            'Load: three hubs 385 mA typ / 430 mA max (docs/footprints/usb.md 6.8) plus < 10 mA for LEDs,\n'
            'U305, U306.  U404 dissipation at the maximum: (4.13 V - 3.30 V) x 0.44 A = 0.37 W.\n'
            'Thermal pad: masked-street footprint, 2 vias in the street (field EP_VIAS).')

    # ------------------------------------------------------------------------------------------ test points
    sh.block('Test points (bare pads, top side, labelled in silkscreen)')
    tp('TP401', 'VIN_JACK')
    tp('TP402', 'VIN_RP')
    tp('TP403', 'VIN_PROT')
    tp('TP404', 'VMID')
    tp('TP405', 'VMID_PG')
    tp('TP408', '+3V3')
    tp('TP409', 'B1_SW', key='pwr_tp_1mm0')              # small: frequency measurement only
    tp('TP410', GND)
    tp('TP411', GND)
    tp('TP413', GND, key='pwr_tp_1mm0_gnd', place='about (219, 62), near TP403 / TP405 / TP409')     # V10
    tp('TP414', GND, key='pwr_tp_1mm0_gnd', place='about (215, 40), between TP402 and TP404')       # V10
    sh.note('1.5 mm pads (spec 04 section 8 item 10); TP409 on the switch node is 1.0 mm\n'
            'and sits on the B1_SW pour itself (no stub). TP410/TP411: ground pads within\n'
            '10 mm of the rail pads. TP406/TP407 (+5V5_PRE, +5V_RF) are on page RF5V.\n'
            'TP413/TP414: 1.0 mm GND pads (ruling V10) so that every power test pad\n'
            'has GND within 10 mm. The cell rails +3V3_T1..T8 have their own\n'
            'test pads inside the tuner cells (TP1101..TP1801, ruling V10).')

    sh.block('Further pages of the power subsystem')
    sh.add(_rf5v(design), 'RF5V')
    sh.add(_mech(design), 'Mech')
    return sh


def _rf5v(design):
    """Page 2: BUCK2 pre-regulator and the 5 V LDO of the LNA rail."""
    sh = design.sheet('power_rf5v', 'RF rail: BUCK2 and 5 V LDO', paper='A3')
    cap, tp = _helpers(sh)

    # ------------------------------------------------------------------------------------------ BUCK2
    sh.block('BUCK2: U402 TPS62933F, VIN_PROT -> +5V5_PRE (ruling S15)')
    u402 = sh.part('U402', 'pwr_buck_tps62933f')
    u402.pins({'3/VIN': 'VIN_PROT', '4/GND': GND, '2/EN': 'B2_EN',
               '1/RT': NC,                               # floating = 500 kHz (DS 9.3.5)
               '7/SS': 'B2_SS', '8/FB': 'B2_FB', '5/SW': 'B2_SW', '6/BST': 'B2_BST'})
    cap('C431', 'pwr_c_10u_50v_1210', 'VIN_PROT', 'at U402 pins 3-4')
    cap('C432', 'pwr_c_100n_50v_0603', 'VIN_PROT', 'directly at U402 pins 3-4')
    sh.two('R431', 'pwr_r_510k', 'VIN_PROT', 'B2_EN')
    sh.two('R432', 'pwr_r_100k', 'B2_EN', GND)
    sh.two('C434', 'pwr_c_33n_50v_0603', 'B2_SS', GND)
    sh.two('C433', 'pwr_c_100n_50v_0603', 'B2_SW', 'B2_BSTC', fields={'Place': 'at U402 pins 5/6'})
    sh.two('R435', 'pwr_r_0r', 'B2_BSTC', 'B2_BST')      # boot resistor, 0-10 ohm tuning element
    sh.two('L402', 'pwr_l_10u_fxl0630', 'B2_SW', '+5V5_PRE')
    # feedback, ruling S15: +5V5_PRE - R433 47k - B2_FBT - R436 12k - B2_FB - R434 10k - GND
    sh.two('R433', 'pwr_r_47k', '+5V5_PRE', 'B2_FBT', fields={'Place': 'next to R436, node B2_FBT as short as possible'})
    sh.two('R436', 'pwr_r_12k', 'B2_FBT', 'B2_FB', fields={'Place': 'at U402 pin 8'})
    sh.two('R434', 'pwr_r_10k', 'B2_FB', GND, fields={'Place': 'at U402 pin 8'})
    sh.two('C435', 'pwr_c_10p_dnp', '+5V5_PRE', 'B2_FB')                      # optional feed-forward, not fitted
    sh.two('C436', 'pwr_c_22u_1206', '+5V5_PRE', GND)
    sh.two('C437', 'pwr_c_22u_1206', '+5V5_PRE', GND)
    sh.two('C438', 'pwr_c_100n_50v_0603', '+5V5_PRE', GND)
    sh.note(f'+5V5_PRE = 0.800 V x (1 + (47k + 12k) / 10k) = {PRE_NOM:.2f} V (ruling S15: 5.50 V +-0.05 V\n'
            'nominal; R433 + R436 / R434, Basic 1 % 0402; lower leg 10k as DS 9.3.4 recommends).\n'
            f'Tolerance: {PRE_MIN:.2f}-{PRE_MAX:.2f} V (VFB 784-816 mV at -40..150 C, resistors 1 %);\n'
            f'{PRE_MIN85:.2f}-{PRE_MAX85:.2f} V at 0..85 C; FB leakage 0.15 uA x 59k adds at most {PRE_LEAK * 1e3:.0f} mV:\n'
            f'worst case {PRE_MAX + PRE_LEAK:.2f} V, below the 5.8 V of S15 and the 6.0 V absolute maximum of the LNA.\n'
            'fsw = 500 kHz (RT open). Soft start 33 nF x 0.8 V / 5.5 uA = 4.8 ms.\n'
            f'UVLO by R431/R432: on {B2_ON:.2f} V, off {B2_OFF:.2f} V (DS eq. 3-5).\n'
            'C435 10p: optional feed-forward across R433 + R436, not fitted.\n'
            'R435: 0R, up to 10R against switch-node ringing.\n'
            'Spec 04 calls this net +6V2_PRE, the first capture +5V8_PRE (5.76 V, ruling P2, superseded).')

    sh.block('RF regulator: U403 TLV76750, +5V5_PRE -> +5V_RF')
    sh.two('FB402', 'pwr_fb_220r_0603', '+5V5_PRE', '+5V5_F')
    sh.pwr_flag('+5V5_F')                                # LDO input behind FB402
    sh.two('C441', 'pwr_c_10u_0805', '+5V5_F', GND, fields={'Place': 'at U403 pin 6'})
    sh.two('C442', 'pwr_c_100n', '+5V5_F', GND, fields={'Place': 'at U403 pin 6'})
    u403 = sh.part('U403', 'pwr_ldo_tlv76750')
    u403.pins({'6/IN': '+5V5_F', '4/EN': '+5V5_F', '1/OUT': '+5V_RF',
               '2/SNS': '+5V_RF',                        # sense at C443
               '3/GND': GND, '5/GND': GND, '7/EP': GND})
    cap('C443', 'pwr_c_10u_0805', '+5V_RF', 'at U403 pins 1/2')
    cap('C444', 'pwr_c_100n', '+5V_RF', 'at U403 pin 1')
    sh.note('+5V_RF = 5.00 V +-1 % (ruling R6), load = PGA-103+ 97 mA typ / 120 mA max\n'
            '(antenna feed deleted, ruling R2).\n'
            f'Headroom (IN - OUT) after ruling S15: nominal {PRE_NOM:.2f} V - 12 mV (FB402) - 5.00 V = {HEAD_NOM:.2f} V.\n'
            f'Pre-regulator at its minimum {PRE_MIN:.2f} V: {HEAD_MIN:.2f} V with the output at 5.00 V,\n'
            f'{HEAD_MIN_HI:.2f} V with the output at +1 % (5.05 V); {HEAD_MIN85:.2f} V at 0..85 C.\n'
            'Typical dropout at 120 mA: 0.22 V (25 C), 0.27 V (125 C), DS-767 Fig. 7-17; no maximum\n'
            'is specified below 1 A. In the worst corner U403 is therefore at the edge of dropout:\n'
            'the output stays near 5.0 V but the ripple rejection is lost. PROTO-GATE: noise and\n'
            'PSRR at this headroom, +5V5_PRE measured at TP406.\n'
            'Place U403 next to the RF section, not next to U402.')

    sh.block('Test points')
    tp('TP406', '+5V5_PRE')
    tp('TP407', '+5V_RF')
    tp('TP412', GND)
    return sh


def _mech(design):
    """Page 3: board-level mechanical and production items."""
    sh = design.sheet('power_mech', 'Board mechanics and test loops', paper='A3')

    # ------------------------------------------------------------------------------------------ mechanics
    sh.block('Board mechanics and production items (not in the BOM except the 4 ground loops)')
    for n in range(1, 7):
        sh.part(f'H{400 + n}', 'pwr_hole_m3').pin(1, GND)
    for n in range(1, 4):
        sh.part(f'FID{400 + n}', 'pwr_fiducial')
    for n, where in zip(range(1, 5), ('RF front end', 'converter area', 'cell bank T1-T4', 'cell bank T5-T8')):
        sh.part(f'TP{420 + n}', 'pwr_tp_loop_rh5019', fields={'Place': where}).pin(1, GND)
    sh.note('H401-H406: M3, plated 3.2 mm hole, 6.0 mm pad on all layers, no mask, 7 mm keep-out\n'
            '(ruling M5, spec 05 6.2). Connected DIRECTLY to GND, no 0 ohm link:\n'
            ' - the F connector shell is soldered to GND and bolted to the panel, so chassis and\n'
            '   board ground are joined anyway; a link in the screws could not isolate them;\n'
            ' - the screws are the low-inductance RF bond of the L2 plane to a metal case and the\n'
            '   heat path of spec 04 7.2 (3); a 0402 link would put about 1 nH in each;\n'
            ' - the input common-mode choke works on the jack sleeve (GND_JACK), which the plastic\n'
            '   jack body keeps off the chassis, so grounded holes do not bypass it.\n'
            'FID401-FID403: 1 mm copper, 2 mm mask opening, L-shaped arrangement, >= 3.35 mm from\n'
            'the board edge, clear of the M3 pads (spec 05 4.3).\n'
            'TP421-TP424: SMD ground loops for scope clips, one per area (spec 05 7.1).')
    return sh
