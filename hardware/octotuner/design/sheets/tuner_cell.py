"""Tuner cell: R860 (alt. R820T2) + RTL2832U + 28.8 MHz crystal + own 3.3 V LDO.

ONE sheet (tuner_cell.kicad_sch), instantiated 8 times by the root as T1..T8 with
ref_offset = 1000 + 100*k (cell 1: U1101 tuner, U1102 RTL2832U, U1104 LDO ...).

Authority: docs/research/01_tuner_core.md (pin tables 1.1 / 1.2, component table 2.10) as amended by
docs/ARCHITECTURE.md rulings T1-T10, U2, U3, S14; cell LDO per docs/research/04_power.md 5.2.

Ports (hierarchical): RF_IN, USB_DP, USB_DM, PWR_EN.  VMID and GND are global power nets and are used
directly (design/README.md 5.2: they must not be ports).  Nothing else crosses the cell boundary.

Net names: every net inside the cell is declared as a per-instance GLOBAL net NAME_${SHEETNAME}, so the
netlist carries the ARCHITECTURE section 4 form (+3V3_T1, IF_P_T1, ...).  The cell's own 3.3 V rail is
+3V3_Tk; it is never the hub rail +3V3.

Changes against the component table of spec 01 (all from ARCHITECTURE):
  T2  L1 = LQW15AN8N2G00D (C84404)
  T3  R20: 0402 series site between crystal pad 3 and Xtal_I (0R fitted; 1 nF for a TCXO build)
  T4  R21: ENSWREG to +3V3_RTL through 0R (fitted); R22: 0402 site ENSWREG to GND (DNP)
  T5  C34, C37, C39 = 2.2 uF (C326606)
  T6  U3 (EEPROM) and its decoupling capacitor C22 are DNP; pull-ups R15/R16 stay fitted (spec 01 2.9:
      the boot-time probe then sees a clean NACK)
  T7  D2 / R19 LED on GPIO4 fitted
  T8  U4 TLV75533PDRVR from VMID through FB7, EN = PWR_EN; C42..C45.  The PWR_EN network (10 k strap pull-down
      at the hub pin, 100 k series resistor, stagger capacitor none / 100 n / 220 n / 470 n) lives on the USB sheet
      (rulings U3 as re-ruled by S2, S14), not here: it differs from cell to cell and all eight cells are one file
  S14 C46 = 1 nF from the LDO EN pin (the PWR_EN port net) to GND, at U4 pin 4, against edges coupled into the
      100 k enable line.  It is the only part on PWR_EN inside the cell; with the 100 k of the USB sheet it adds
      0.1 ms to the enable time constant (0.01 .. 0.04 ms turn-on delay on its own)
  V10 TP1 = 1.0 mm bare test pad (no BOM line, no paste; the S17 pad) on +3V3_Tk at the LDO output capacitor:
      TP1101 .. TP1801 on the board
"""
from octo import NC

SV = '${SHEETNAME}'
COLH = 100                            # layout: column height of every block (mm), sheet is A2

# Local signal / rail names; n(name) appends the per-instance suffix.
NETS = """
+3V3 +3V3_TUN +3V3_RTL +3V3_ADC +1V2 +1V2_ADC +1V2_PLL +1V2_USB VMID_C VDD_PLL TUN_VCC23
RF_A RF_B TUN_RFIN TF1P TF2P TF1N TF2N CP CP_RC DET1 DET2
XTAL_I XTAL_YI XTAL_O XTAL_Y Y_P4 TUN_CLK RTL_XI RTL_XO
IF_P IF_N IFP_F IFN_F ADC_IP ADC_IN VCMI R12K
AGC_OD TUN_VAGC T_SCL T_SDA TUN_SCL TUN_SDA EE_SCL EE_SDA
SW_LX ENSWREG IRRC LED_A LED_K
""".split()


def n(name):
    """Per-instance net name: IF_P -> IF_P_${SHEETNAME} -> IF_P_T1 .. IF_P_T8 in the netlist."""
    if name not in NETS:
        raise KeyError(f'tuner_cell: net "{name}" is not in NETS (typo?)')
    return f'{name}_{SV}'


def build(design):
    """Create the cell sheet in ``design`` and return it (the root instantiates it)."""
    sh = design.sheet('tuner_cell', 'Tuner cell (x8): R860 + RTL2832U + LDO', paper='A2')
    design.add_globals(*[n(x) for x in NETS])
    sh.port('RF_IN', 'input', side='left')            # 75 ohm, DC-blocked inside the cell by C1
    sh.port('USB_DP', 'bidirectional', side='right')
    sh.port('USB_DM', 'bidirectional', side='right')
    sh.port('PWR_EN', 'input', side='right')          # hub PRTPWR via the USB sheet's 100 k + stagger C; high = cell on
    #                                                   (drawn on the USB side of the cell symbol: it comes from the hub)
    GND, VMID = 'GND', 'VMID'
    V33, VTUN, VRTL, VADC = n('+3V3'), n('+3V3_TUN'), n('+3V3_RTL'), n('+3V3_ADC')
    V12, V12A, V12P, V12U = n('+1V2'), n('+1V2_ADC'), n('+1V2_PLL'), n('+1V2_USB')

    def cap(ref, key, net, **kw):                     # shunt capacitor: node on pin 1, GND on pin 2
        return sh.two(ref, key, net, GND, orient='v', **kw)

    # ------------------------------------------------------------------ cell regulator (T8, spec 04 5.2)
    sh.block('Cell regulator: VMID -> +3V3_Tk (TLV75533P, EN = PWR_EN)', col_height=COLH)
    sh.two('FB7', 'tun_fb_600r', VMID, n('VMID_C'))
    cap('C42', 'tun_c_10u_0805', n('VMID_C'))
    cap('C43', 'tun_c_100n', n('VMID_C'))
    u4 = sh.part('U4', 'tun_ldo_tlv75533')
    u4.pins({'6/IN': n('VMID_C'), '4/EN': 'PWR_EN', '1/OUT': V33, '3/GND': GND,
             '2/NC': GND, '5/NC': GND,                # NC = no internal connection; tied to GND (spec 04)
             '7/EP': GND})
    cap('C44', 'tun_c_10u_0805', V33)
    cap('C45', 'tun_c_100n', V33)
    cap('C46', 'tun_c_1n', 'PWR_EN', fields={'Place': 'at U4 pin 4'})         # S14: EN pin to GND, in the cell
    sh.part('TP1', 'tun_tp_1mm0', fields={'Net': '+3V3_Tk',                   # V10: 1.0 mm pad on the cell rail
                                          'Place': 'at U1x04 output capacitor (C1x44 / C1x45)'}).pin(1, V33)
    sh.pwr_flag(n('VMID_C'))                          # LDO input sits behind FB7
    sh.note('PWR_EN comes from the leaf hub PRTPWR pin through 100 k\n'
            '(USB sheet; 10 k strap pull-down at the hub pin and the\n'
            'stagger capacitor none / 100n / 220n / 470n are there too,\n'
            'ARCHITECTURE U3 as re-ruled by S2 and S14).\n'
            'C46 1 nF sits AT U4 PIN 4 (EN): the line is high-impedance,\n'
            'the capacitor shunts edges coupled into it (ruling S14).\n'
            'Nothing else may load PWR_EN: no pull-up, no pull-down.\n'
            'U4 pins 2, 5 (NC) and the thermal pad go to GND.\n'
            'TP1: 1.0 mm test pad on +3V3_Tk at the U4 output capacitor\n'
            '(ruling V10; bare pad, not in the BOM).')

    # ------------------------------------------------------------------ 3.3 V distribution
    sh.block('3.3 V distribution (one bead per domain)', col_height=COLH)
    sh.two('FB1', 'tun_fb_600r', V33, VTUN)
    cap('C7', 'tun_c_10u_0603', VTUN)
    sh.two('FB2', 'tun_fb_600r', V33, VRTL)
    sh.two('FB3', 'tun_fb_600r', V33, VADC)
    cap('C27', 'tun_c_1u', VADC)                      # U2 pin 43
    cap('C28', 'tun_c_100n', VADC)                    # U2 pin 43
    for net in (VTUN, VRTL, VADC):
        sh.pwr_flag(net)

    # ------------------------------------------------------------------ tuner
    sh.block('Tuner U1: R860 (alternates R820T2 / R820T)', col_height=COLH)
    u1 = sh.part('U1', 'tun_r860')
    u1.pins({                                         # RAF-DS Table 2-1 / Fig. 2-1; spec 01 table 1.2
        '1/NC': NC,
        '2/VCC': VTUN,
        '3/LT': NC,                                   # loop-through unused (driver powers it down)
        '4/Det1': n('DET1'),
        '5/Det2': n('DET2'),
        '6/SCL': n('TUN_SCL'),
        '7/SDA': n('TUN_SDA'),
        '8/Xtal_I': n('XTAL_I'),
        '9/Xtal_O': n('XTAL_O'),
        '10/CLK_Out': n('TUN_CLK'),
        '11/VCC': VTUN,                               # oscillator supply (RAF-DS note 8)
        '12/IF_N': n('IF_N'),
        '13/IF_P': n('IF_P'),
        '14/IF_AGC': n('TUN_VAGC'),
        '15/CP': n('CP'),
        '16/GND': GND,
        '17/VDD_PLL': n('VDD_PLL'),                   # internal 2 V LDO output: decoupling only
        '18/VCC': VTUN,
        '19/TF2N': n('TF2N'),
        '20/TF2P': n('TF2P'),
        '21/TF1N': n('TF1N'),
        '22/TF1P': n('TF1P'),
        '23/VCC': n('TUN_VCC23'),                     # through R1 5.6 R
        '24/RF_In': n('TUN_RFIN'),
        '25/EP': GND,
    })
    cap('C5', 'tun_c_100n', VTUN)                     # pin 2
    cap('C6', 'tun_c_100n', VTUN)                     # pin 11, directly at the pin
    cap('C4', 'tun_c_100n', VTUN)                     # pin 18
    sh.two('R1', 'tun_r_5r6', VTUN, n('TUN_VCC23'))
    cap('C3', 'tun_c_10n', n('TUN_VCC23'))            # pin 23
    cap('C8', 'tun_c_100n', n('VDD_PLL'))             # pin 17
    cap('C9', 'tun_c_1u', n('DET1'))                  # pin 4
    cap('C10', 'tun_c_100n', n('DET2'))               # pin 5
    sh.pwr_flag(n('TUN_VCC23'))

    sh.block('RF input (Rafael reference network, ARCHITECTURE T1)', col_height=COLH)
    sh.two('C1', 'tun_c_10n', 'RF_IN', n('RF_A'))     # DC block at the port
    d1 = sh.part('D1', 'tun_d_bav99')                 # Nexperia Table 2: 1 = A1, 2 = K2, 3 = K1/A2
    d1.pins({1: GND, 2: GND, 3: n('RF_A')})           # anti-parallel clamp to ground
    sh.two('C2', 'tun_c_330p', n('RF_A'), n('RF_B'))
    sh.two('L1', 'tun_l_8n2', n('RF_B'), n('TUN_RFIN'))
    sh.note('75 ohm line from the star node ends at C1.\nC1-D1-C2-L1-pin 24 in one straight line, < 10 mm.')

    sh.block('Tracking filter, PLL loop filter', col_height=COLH)
    sh.two('L2', 'tun_l_150n', n('TF1P'), n('TF2P'))  # pins 22 - 20
    sh.two('L3', 'tun_l_150n', n('TF1N'), n('TF2N'))  # pins 21 - 19
    cap('C11', 'tun_c_330p', n('CP'))
    sh.two('R2', 'tun_r_1k8', n('CP'), n('CP_RC'))
    cap('C12', 'tun_c_6n8', n('CP_RC'))

    sh.block('Clock: 28.8 MHz crystal on the tuner, TCXO option (ARCHITECTURE T3)', col_height=COLH)
    y1 = sh.part('Y1', 'tun_xtal_28m8')
    y1.pins({'1/X1': n('XTAL_Y'), '2/GND': GND, '3/X2_OUT': n('XTAL_YI'), '4/LID_VCC': n('Y_P4')})
    cap('C13', 'tun_c_27p', n('XTAL_YI'))             # crystal load (DNP for TCXO)
    cap('C14', 'tun_c_27p', n('XTAL_Y'))              # crystal load (DNP for TCXO)
    sh.two('R20', 'tun_r_0r', n('XTAL_YI'), n('XTAL_I'))      # T3 series site: 0R; 1 nF for TCXO
    sh.two('R3', 'tun_r_0r', n('XTAL_Y'), n('XTAL_O'))        # Xtal_O link: fitted for crystal, DNP for TCXO
    sh.two('R4', 'tun_r_0r_dnp', VTUN, n('Y_P4'))             # TCXO supply; NEVER with a crystal
    cap('C15', 'tun_c_100n_dnp', n('Y_P4'))                   # TCXO supply decoupling
    sh.two('C16', 'tun_c_10n', n('TUN_CLK'), n('RTL_XI'))     # CLK_Out -> RTL2832U XI
    sh.two('R5', 'tun_r_1m', n('RTL_XI'), n('RTL_XO'))        # bias across XI/XO
    sh.note('Crystal build (default): Y1 = C3034369, C13 = C14 = 27p, R3 = R20 = 0R, R4 and C15 not fitted.\n'
            'TCXO build: Y1 = C52954961, R4 = 0R, C15 = 100n, R20 = 1 nF, remove R3, C13, C14.\n'
            'R4 with a crystal shorts +3V3_TUN to ground through the crystal lid (pad 4 = pad 2).')

    sh.block('IF, AGC and tuner I2C', col_height=COLH)
    sh.two('R6', 'tun_r_220r', n('IF_P'), n('IFP_F'))
    sh.two('R7', 'tun_r_220r', n('IF_N'), n('IFN_F'))
    sh.two('R8', 'tun_site_0402', n('IFP_F'), n('IFN_F'))     # IF shunt site, DNP
    sh.two('C17', 'tun_c_100n', n('IFP_F'), n('ADC_IP'))
    sh.two('C18', 'tun_c_100n', n('IFN_F'), n('ADC_IN'))
    sh.two('R9', 'tun_r_4k7', VTUN, n('AGC_OD'))
    sh.two('R10', 'tun_r_10k', n('AGC_OD'), n('TUN_VAGC'))
    cap('C19', 'tun_c_100n', n('TUN_VAGC'))
    sh.two('R11', 'tun_r_220r', n('T_SCL'), n('TUN_SCL'))
    sh.two('R12', 'tun_r_220r', n('T_SDA'), n('TUN_SDA'))
    sh.two('R13', 'tun_r_4k7', VTUN, n('TUN_SCL'))
    sh.two('R14', 'tun_r_4k7', VTUN, n('TUN_SDA'))
    cap('C20', 'tun_c_33p', n('TUN_SCL'))
    cap('C21', 'tun_c_33p', n('TUN_SDA'))

    # ------------------------------------------------------------------ demodulator
    sh.block('Demodulator / USB bridge U2: RTL2832U', col_height=COLH)
    u2 = sh.part('U2', 'tun_rtl2832u')
    u2.pins({                                         # RTK-DS Table 1 / Fig. 2; spec 01 table 1.1
        '1/VIP': n('ADC_IP'),
        '2/VIN': n('ADC_IN'),
        '3/GNDA': GND,
        '4/VQP': NC,                                  # Q path unused (low-IF tuner)
        '5/VQN': NC,
        '6/VINR': NC,
        '7/VDDPLL': V12P,
        '8/GNDPLL': GND,
        '9/TP_CKO': NC,
        '10/XO': n('RTL_XO'),
        '11/XI': n('RTL_XI'),
        '12/VDD1': V12,
        '13/AGC_IF': n('AGC_OD'),
        '14/VDD3': VRTL,
        '15/AGC_RF': NC,                              # tuner has its own RF AGC
        '16/I2C_SCLT': n('T_SCL'),
        '17/I2C_SDAT': n('T_SDA'),
        '18/I2C_SCL': n('EE_SCL'),
        '19/I2C_SDA': n('EE_SDA'),
        '20/VDD1': V12,
        '21/GPIO7': NC,
        '22/GPIO6': NC,
        '23/FB': V12,                                 # Kelvin from C29
        '24/REG_OUT': n('SW_LX'),
        '25/SW_VDD3': VRTL,
        '26/SW_VDD3': VRTL,
        '27/ENSWREG': n('ENSWREG'),                   # T4: R21 to +3V3_RTL (fitted), R22 to GND (DNP)
        '28/VDD1': V12,
        '29/GPIO5': NC,                               # strap, internal pull-down: 28.8 MHz
        '30/GPIO4': n('LED_K'),
        '31/GPIO2': NC,                               # strap, never pull high
        '32/GPIO1': NC,                               # strap, internal pull-down: 28.8 MHz
        '33/VDD3': VRTL,
        '34/VDD1': V12,
        '35/M_ERR': NC,
        '36/GPIO3': NC,
        '37/GPIO0': NC,
        '38/IRRC': n('IRRC'),
        '39/SEGND': GND,
        '40/HSDP': 'USB_DP',
        '41/HSDM': 'USB_DM',
        '42/UVDDA': V12U,
        '43/VDDA33': VADC,
        '44/VDDA': V12A,
        '45/GNDA': GND,
        '46/VCMI': n('VCMI'),
        '47/VDDA': V12A,
        '48/R12K': n('R12K'),
        '49/EP': GND,                                 # the only digital / switcher ground return
    })
    cap('C41', 'tun_c_100n', n('VCMI'))               # pin 46
    sh.two('R17', 'tun_r_10k', n('R12K'), GND)        # pin 48, 10 k 1 %
    sh.two('R18', 'tun_r_10k', VRTL, n('IRRC'))       # IR input idle level
    sh.note('USB_DP / USB_DM go straight to the hub port: no series parts,\n'
            'no pull-ups, no ESD array (spec 01 2.7).\n'
            'Open pins 4, 5, 6, 9, 15, 21, 22, 29, 31, 32, 35, 36, 37: pad only, no stubs.')

    sh.block('Internal 3.3 -> 1.2 V switcher, ENSWREG option (ARCHITECTURE T4)', col_height=COLH)
    cap('C23', 'tun_c_10u_0603', VRTL)                # at pins 25/26
    cap('C24', 'tun_c_100n', VRTL)                    # at pins 25/26
    sh.two('L4', 'tun_l_4u7', n('SW_LX'), V12)
    cap('C29', 'tun_c_22u_0805', V12)                 # at L4
    sh.two('R21', 'tun_r_0r', VRTL, n('ENSWREG'))     # fitted: regulator on
    sh.two('R22', 'tun_r_0r_dnp', n('ENSWREG'), GND)  # DNP: option to force ENSWREG low
    sh.pwr_flag(V12)                                  # +1V2 is driven only through L4
    sh.note('Never fit R21 and R22 together (shorts +3V3_RTL to GND).')

    sh.block('RTL2832U 3.3 V and 1.2 V digital decoupling', col_height=COLH)
    cap('C25', 'tun_c_100n', VRTL)                    # pin 14
    cap('C26', 'tun_c_100n', VRTL)                    # pin 33
    cap('C30', 'tun_c_100n', V12)                     # pin 12
    cap('C31', 'tun_c_100n', V12)                     # pin 20
    cap('C32', 'tun_c_100n', V12)                     # pin 28
    cap('C33', 'tun_c_100n', V12)                     # pin 34

    sh.block('1.2 V analog rails: bead + 2.2 uF + 100 nF (ARCHITECTURE T5)', col_height=COLH)
    sh.two('FB4', 'tun_fb_600r', V12, V12A)
    cap('C34', 'tun_c_2u2', V12A)
    cap('C35', 'tun_c_100n', V12A)                    # pin 44
    cap('C36', 'tun_c_100n', V12A)                    # pin 47
    sh.two('FB5', 'tun_fb_600r', V12, V12P)
    cap('C37', 'tun_c_2u2', V12P)
    cap('C38', 'tun_c_100n', V12P)                    # pin 7
    sh.two('FB6', 'tun_fb_600r', V12, V12U)
    cap('C39', 'tun_c_2u2', V12U)
    cap('C40', 'tun_c_100n', V12U)                    # pin 42
    for net in (V12A, V12P, V12U):
        sh.pwr_flag(net)

    sh.block('EEPROM (DNP, ARCHITECTURE T6), in-use LED (T7)', col_height=COLH)
    u3 = sh.part('U3', 'tun_eeprom_m24c02')           # catalogue: dnp_default
    u3.pins({'1/E0': GND, '2/E1': GND, '3/E2': GND, '4/VSS': GND,
             '5/SDA': n('EE_SDA'), '6/SCL': n('EE_SCL'), '7/~{WC}': GND, '8/VCC': VRTL})
    cap('C22', 'tun_c_100n_dnp', VRTL)                # U3 pin 8, DNP with U3
    sh.two('R15', 'tun_r_4k7', VRTL, n('EE_SCL'))     # stay fitted: clean NACK without U3
    sh.two('R16', 'tun_r_4k7', VRTL, n('EE_SDA'))
    sh.two('R19', 'tun_r_1k', VRTL, n('LED_A'))
    d2 = sh.part('D2', 'tun_led_red')
    d2.pins({'1/K': n('LED_K'), '2/A': n('LED_A')})   # GPIO4 low = tuner in use
    sh.note('If U3 is fitted it must be a single-address 24C02\n(E0-E2 low: 0xA0) and C22 is fitted with it.')

    sh.block('Layout items without a schematic part', col_height=COLH)
    sh.note('Shield (ARCHITECTURE T9): continuous stitched ground ring, 1.0 mm wide, solder-mask opening,\n'
            'around each cell; no clips and no can in the BOM.\n'
            'Exposed pads of U1, U2, U4: real vias 0.45 / 0.20 mm, net GND, tented, ONLY at the positions in the\n'
            'footprint field EP_VIAS (masked streets); more ground vias outside the package corners.\n'
            'RF_IN to C1: RF75 (0.14 mm over L2).  USB_DP / USB_DM: USB90 (0.28 / 0.20 mm).  +1V2 never leaves the cell.\n'
            'Details: docs/research/01_tuner_core.md section 5, docs/research/05_jlcpcb_dfm.md 3.6,\n'
            'docs/footprints/tuner.md.')
    return sh
