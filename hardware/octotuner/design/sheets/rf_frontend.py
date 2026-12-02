"""RF front end: F connector -> protection -> high-pass -> pi-pad -> PGA-103+ LNA -> 50 ohm link ->
low-pass / impedance step -> star node -> eight 75 ohm series resistors -> RF_T1..RF_T8.

Source: docs/research/02_rf_frontend.md section 8.1 (variant VU values), amended by
docs/ARCHITECTURE.md rulings R1-R8:
  R1  variant VU is built (variant U values are in a note on the sheet and in docs/footprints/rf.md)
  R2  antenna DC feed deleted: JP1, L1, C13-C16, R7, D2, D4, U2 of spec 8.2 do not exist
  R3  branch DC-block capacitors C21-C28 deleted; R19 10 k bleeds RF_STAR to GND; C9 stays
  R4  the net between C9 and the low-pass input is the 50 ohm line (RF_LINK50, spec name LPF_0)
  R5  pi-pad ATT1: R4 = 0 ohm fitted, R3/R5 not fitted
  R7  PGA-103+ pin 2 includes the tab (three pad numbers)
Reference designators keep the numbers of spec 02 section 8; the deleted ones stay unused.

Interface (ARCHITECTURE section 4): global nets RF_T1..RF_T8, power nets +5V_RF and GND.  No ports.
"""

# Net-class hints for the PCB step (the schematic tool does not write net classes; README section 9).
# Keys are net names as written on this sheet; in the netlist the local ones are "/RF/<name>".
# Geometry: ARCHITECTURE M2 (RF75 = 0.14 mm, RF50 = 0.35 mm, both on L1 over L2).
NET_CLASSES = {
    'RF75': ['RF_ANT', 'RF_B', 'HPF_N1', 'HPF_N2', 'ATT_N', 'LNA_IN'] + [f'RF_T{k}' for k in range(1, 9)],
    'RF50': ['LNA_OUT', 'RF_LINK50', 'LPF_1', 'LPF_2', 'RF_STAR'],
    'Power': ['+5V_RF', '+5V_LNA'],
    'Default': ['STAB_A', 'STAB_B'],
}
GLOBAL_OR_POWER = {f'RF_T{k}' for k in range(1, 9)} | {'+5V_RF', 'GND'}


def netclass_patterns(instance='RF'):
    """[(net class, KiCad net name)] for the .kicad_pro "netclass_patterns" list of the board project."""
    out = []
    for cls, nets in NET_CLASSES.items():
        if cls == 'Default':
            continue
        out += [(cls, n if n in GLOBAL_OR_POWER else f'/{instance}/{n}') for n in nets]
    return out


VARIANT_NOTE = (
    'BOM VARIANTS (same footprints).  Built: VU = 174-230 MHz + 470-862 MHz (ARCHITECTURE R1).\n'
    'Variant U (470-862 MHz only, FM/band III rejected) changes four values:\n'
    '  C2      22p  -> 12p   CL05C120JB5NNNC  C26406\n'
    '  L2, L3  30nH -> 13nH  LQW15AN13NG00D   C341684\n'
    '  C3      10p  -> 3.3p  0402CG3R3C500NT  C1565\n'
    '  C4      47p  -> 6.8p  CL05C6R8CB5NNNC  C318598\n'
    'Catalogue keys rf_u_c0402_12p, rf_u_l0402_13n, rf_u_c0402_3p3, rf_c0402_6p8.')

PAD_NOTE = (
    'ATT1 = 75 ohm pi-pad R3 (shunt) - R4 (series) - R5 (shunt).  Default 0 dB: R4 = 0R, R3/R5 not fitted.\n'
    '   3 dB: R3 = R5 = 430R, R4 = 27R       6 dB: 220R, 56R\n'
    '  10 dB: R3 = R5 = 150R, R4 = 110R     15 dB: 110R, 200R\n'
    'D3 = reserve ESD diode, fitted only if the ESD test fails (spec 02 section 11 item 7).')

CIRCUIT_NOTE = (
    'U1: pin 2 and the tab are one pad (pad 2).  Pin 1 carries the gate bias: no DC path to ground\n'
    'on LNA_IN (C4 and C5 block it).  Pin 3: +5 V through L5, absolute maximum 6 V.\n'
    'Vd = 5.00 V - 97 mA x (0.70 + 0.10) ohm = 4.92 V (datasheet range 4.8-5.2 V).\n'
    'RF_LINK50 (spec 02 name LPF_0) is the 50 ohm line of ruling R4: C9 at the LNA end, C10 / L6 at\n'
    'the star end.  RF_T1..RF_T8 are DC-connected to RF_STAR through 75R; the tuner cell provides\n'
    'the DC block (its own 10 nF).  Antenna DC feed and branch capacitors C21-C28: deleted (R2, R3).')

LAYOUT_NOTE = (
    'NET CLASSES (ARCHITECTURE M2; the list is also sheets/rf_frontend.py NET_CLASSES):\n'
    '  RF75 0.14 mm: RF_ANT RF_B HPF_N1 HPF_N2 ATT_N LNA_IN RF_T1..RF_T8\n'
    '  RF50 0.35 mm: LNA_OUT RF_LINK50 LPF_1 LPF_2 RF_STAR\n'
    '  Power: +5V_RF +5V_LNA\n'
    'PROTECTION ORDER on the board = order on the sheet: J1 pin -> GDT1 -> C1 -> D1; GDT1 ground pad\n'
    'straight to the J1 leg copper with >= 4 vias to layer 2.\n'
    'PLACEMENT (ARCHITECTURE R4): J1 .. U1, L5, FB1, C6-C9 at the antenna edge.  RF_LINK50 is the\n'
    '50 ohm line from C9 to C10/L6; C10 .. L8, R19, the star node and R11-R18 sit at the centroid\n'
    'of the eight cells.  Branch lines RF_T1..8: 75 ohm, <= 100 mm each.\n'
    'Two ground vias at the pad of every shunt part in the RF path (L2 L3 C5 C6 C10 C11 C12 D1 GDT1).\n'
    'RF_STAR is one copper island <= 3 mm; R11-R18 have one pad on it; L8 and R19 land on it.\n'
    'RF_ANT: >= 1.0 mm to everything except GND copper (600 V impulse before GDT1 fires).\n'
    'Layer-2 ground cut-out under the RF_ANT lands of GDT1, R1, C1 (1.8 pF otherwise):\n'
    'docs/footprints/rf.md section 7.')


def build(design):
    """Entry point: create the RF front-end sheet in ``design`` and return it."""
    sh = design.sheet('rf_frontend', 'RF front end')

    # ------------------------------------------------------------------ antenna input, protection
    sh.block('Antenna input and protection (75 ohm)')
    j1 = sh.part('J1', 'rf_conn_f')
    j1.pins({'1/SIG': 'RF_ANT', '2/SHIELD': 'GND'})            # pins 3, 4, 5 (legs) are stacked on pin 2
    gdt = sh.part('GDT1', 'rf_gdt_90v')
    gdt.pins({1: 'RF_ANT', 2: 'GND'})                          # slow, energetic transients
    sh.two('R1', 'rf_r1206_1m', 'RF_ANT', 'GND')               # static bleed of a DC-open antenna
    sh.two('C1', 'rf_c0805_1n_1kv', 'RF_ANT', 'RF_B')          # DC block, survives until GDT1 fires
    d1 = sh.part('D1', 'rf_tvs_pesd5v0f1bl')
    d1.pins({'1/A1': 'RF_B', '2/A2': 'GND'})                   # symmetrical: K1 / K2 of the datasheet
    sh.two('R2', 'rf_r0402_100k', 'RF_B', 'GND')               # DC potential of the node C1 / C2

    # ------------------------------------------------------------------ high-pass and pad
    sh.block('High-pass C-L-C-L-C (variant VU) and pi-pad ATT1')
    sh.two('C2', 'rf_c0402_22p', 'RF_B', 'HPF_N1')
    sh.two('L2', 'rf_l0402_30n', 'HPF_N1', 'GND')
    sh.two('C3', 'rf_c0402_10p', 'HPF_N1', 'HPF_N2')
    sh.two('L3', 'rf_l0402_30n', 'HPF_N2', 'GND')
    d3 = sh.part('D3', 'rf_tvs_pesd5v0f1bl', dnp=True)         # reserve footprint
    d3.pins({'1/A1': 'HPF_N2', '2/A2': 'GND'})
    sh.two('R3', 'rf_r0402_pad_shunt', 'HPF_N2', 'GND')        # DNP (catalogue default)
    sh.two('R4', 'rf_r0402_0r', 'HPF_N2', 'ATT_N')             # series link, fitted
    sh.two('R5', 'rf_r0402_pad_shunt', 'ATT_N', 'GND')         # DNP
    sh.two('C4', 'rf_c0402_47p', 'ATT_N', 'LNA_IN')            # last high-pass element = LNA input DC block

    # ------------------------------------------------------------------ LNA
    sh.block('LNA PGA-103+ with low-frequency stabiliser and 5 V bias feed', col_height=75)
    sh.two('L4', 'rf_l0603_390n', 'LNA_IN', 'STAB_A')          # stabiliser L-R-C to ground (AN-60-064)
    sh.two('R6', 'rf_r0402_100r', 'STAB_A', 'STAB_B')
    sh.two('C5', 'rf_c0402_1n_c0g', 'STAB_B', 'GND')
    u1 = sh.part('U1', 'rf_lna_pga103')
    u1.pins({'1/RF-IN': 'LNA_IN', '2/GND': 'GND', '3/RF-OUT&DC-IN': 'LNA_OUT'})
    sh.two('L5', 'rf_l0805_220n', 'LNA_OUT', '+5V_LNA')        # bias choke, 97 mA typ / 120 mA max
    sh.two('FB1', 'rf_fb0603_220r', '+5V_RF', '+5V_LNA')
    sh.two('C6', 'rf_c0402_100p', '+5V_LNA', 'GND')            # closest to L5
    sh.two('C7', 'rf_c0402_100n', '+5V_LNA', 'GND')
    sh.two('C8', 'rf_c0805_10u', '+5V_LNA', 'GND')
    sh.two('C9', 'rf_c0402_1n_c0g', 'LNA_OUT', 'RF_LINK50')    # output DC block, at the LNA

    # ------------------------------------------------------------------ link, low-pass, star
    sh.block('50 ohm link -> low-pass / 50 to 18.75 ohm step -> star node -> 8 x 75 ohm', col_height=75,
             new_row=True)
    sh.two('C10', 'rf_c0402_5p6', 'RF_LINK50', 'GND')          # Ca
    sh.two('L6', 'rf_l0402_8n2', 'RF_LINK50', 'LPF_1')         # La
    sh.two('C11', 'rf_c0402_6p8', 'LPF_1', 'GND')              # Cb
    sh.two('L7', 'rf_l0402_8n2', 'LPF_1', 'LPF_2')             # Lb
    sh.two('C12', 'rf_c0402_8p2', 'LPF_2', 'GND')              # Cc
    sh.two('L8', 'rf_l0402_4n3', 'LPF_2', 'RF_STAR')           # Lm
    sh.two('R19', 'rf_r0402_10k', 'RF_STAR', 'GND')            # DC bleed of the star (ruling R3)
    for k in range(1, 9):
        sh.two(f'R{10 + k}', 'rf_r0402_75r', 'RF_STAR', f'RF_T{k}')

    sh.block('Variants, pad values, circuit notes', new_row=True)
    sh.note(VARIANT_NOTE)
    sh.note(PAD_NOTE)
    sh.note(CIRCUIT_NOTE)
    sh.block('Layout rules and net classes')
    sh.note(LAYOUT_NOTE)
    return sh
