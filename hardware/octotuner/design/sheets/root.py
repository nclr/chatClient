"""Top sheet of the OctoTuner schematic: block diagram made of the real hierarchical sheets, plus notes.

The root sheet holds no components.  It places the eleven top-level sheet symbols (RF, T1..T8, USB, Power) as
a block diagram that follows the signal flow from the antenna (left) to the USB host (right), and carries the
notes a reader needs first: the first-article gates of docs/ARCHITECTURE.md section 5, the sheet index with
the reference ranges, and the table of nets that cross sheet boundaries.

Called by design/octotuner.py:   build(design, subsystems, cell, cell_ports, cell_offset)
    subsystems   {'RF': Sheet, 'USB': Sheet, 'Power': Sheet}   (built by sheets/rf_frontend.py, usb.py, power.py)
    cell         the tuner-cell Sheet (sheets/tuner_cell.py), instantiated here eight times as T1..T8
    cell_ports   k -> {cell port: root net}      cell_offset   k -> reference offset of cell k

All connections between the sheets are global nets (ARCHITECTURE section 4): the cell symbols show them as
global labels on their pins, the arrows are graphics only.  INTERFACE below is the list of those nets with the
sheets that are allowed to touch them; octotuner.py checks the flattened design against it on every build, so
the diagram and the table cannot drift away from the circuit.  The reference designators quoted in the box
texts are checked against the design as well (check_texts).
"""
import re

CELLS = range(1, 9)
ALL_CELLS = frozenset(f'T{k}' for k in CELLS)

# ---------------------------------------------------------------------------------------------------------
# Nets that cross sheet boundaries: net -> set of top-level sheet instances that use it.
# Every other global net must stay inside one sheet instance (cell nets NAME_Tk stay inside Tk).
# ---------------------------------------------------------------------------------------------------------
INTERFACE = {
    'GND': frozenset({'RF', 'USB', 'Power'}) | ALL_CELLS,
    'VIN_JACK': frozenset({'Power'}),
    'VIN_PROT': frozenset({'Power'}),
    'VMID': frozenset({'Power'}) | ALL_CELLS,
    '+3V3': frozenset({'Power', 'USB'}),
    '+5V_RF': frozenset({'Power', 'RF'}),
    'VBUS_UP': frozenset({'USB'}),
}
for _k in CELLS:
    INTERFACE[f'RF_T{_k}'] = frozenset({'RF', f'T{_k}'})
    INTERFACE[f'USB_T{_k}_P'] = frozenset({'USB', f'T{_k}'})
    INTERFACE[f'USB_T{_k}_N'] = frozenset({'USB', f'T{_k}'})
    INTERFACE[f'PWR_EN_{_k}'] = frozenset({'USB', f'T{_k}'})

# ---------------------------------------------------------------------------------------------------------
# Texts.  Reference designators written here are verified against the design by check_texts().
# ---------------------------------------------------------------------------------------------------------
RF_TEXT = (
    'J1   F connector, 75 ohm\n'
    'GDT1 R1 C1 L9 D1 R2   protection, match\n'
    'C2 L2 C3 L3 C4   high-pass (VU)\n'
    'R3 R4 R5   pi-pad site, 0 dB\n'
    'U1   PGA-103+ LNA, L5 bias feed\n'
    'C9 -> RF_LINK50   50 ohm line\n'
    'C10 L6 C11 L7 C12 L8   low-pass\n'
    '     and 50 -> 18.75 ohm step\n'
    'RF_STAR   star node, R19 bleed\n'
    'R11..R18   8 x 75 ohm series\n'
    '     -> RF_T1 .. RF_T8\n'
    '\n'
    'Supply: +5V_RF (97 mA typ)\n'
    'References 1-99')

USB_TEXT = (
    'J301   USB-C receptacle, data only\n'
    'U304 ESD array (clamp rail on its own\n'
    '   net, C306), L301 CM choke\n'
    'VBUS sense -> U305, U306 reset chain\n'
    'U301   root hub USB2514BI\n'
    '   port 1 -> U302 leaf hub A\n'
    '             ports 1-4 = T1-T4\n'
    '   port 2 -> U303 leaf hub B\n'
    '             ports 1-4 = T5-T8\n'
    'Root PRTPWR1/2 -> 22k -> leaf reset\n'
    '   2.2k strap pull-down at hub pin\n'
    'Leaf PRTPWRn -> 100k -> PWR_EN_n\n'
    '   10k strap pull-down at hub pin, stagger\n'
    '   none / 100n / 220n / 470n\n'
    '   + 1n at each cell LDO EN pin\n'
    'Test pads TP301..TP305, TP381, TP384,\n'
    '   TP385, TP388 (1.0 mm)\n'
    '\n'
    'Supply: +3V3 (430 mA max)\n'
    'VBUS_UP is sensed, never a supply\n'
    'References 300-399\n'
    'Pages: USB, Root, LeafA, LeafB')

POWER_TEXT = (
    'J401 DC jack -> L403 common-mode choke -> F401 fuse 3 A -> Q401 reverse-polarity FET -> D401 TVS -> FB401 -> VIN_PROT'
    '   (D403 power LED, J402 fan header = VIN through R403)\n'
    'U401 LM61460 BUCK1:  VIN_PROT -> VMID 4.03 V, 8 x 22 uF  -> the eight cell LDOs (TLV75533P, inside T1..T8)'
    ' and U404 TLV75733P -> +3V3 (hub rail)\n'
    'U402 TPS62933F BUCK2:  VIN_PROT -> +5V5_PRE 5.52 V (R433 + R436 / R434) -> U403 TLV76750 -> +5V_RF 5.0 V (LNA only)\n'
    'Board mechanics: H401..H406 M3 holes on GND, FID401..FID403, test points TP401..TP412, ground loops TP421..TP424\n'
    'References 400-499.   Pages: Power, RF5V, Mech')

CELL_TEXT = (
    'T1..T8 = ONE file, tuner_cell.kicad_sch, eight instances.\n'
    'Each: R860 tuner (alt. R820T2) + RTL2832U + 28.8 MHz\n'
    'crystal + own 3.3 V LDO from VMID, EN = PWR_EN_k.\n'
    'Cell k references: 1000 + 100 k + n  (U1101 .. U1804).\n'
    'Nets inside cell k end in _Tk  (+3V3_T1, IF_P_T1 ...).')

GATES_NOTE = (
    'FIRST-ARTICLE GATES  (docs/ARCHITECTURE.md 5, 8, 9)\n'
    'What cannot be closed on paper; measure on the first board:\n'
    '1. R860 behaves as an R820T2 under the mainline Linux\n'
    '   driver (chip ID 0x69 at I2C 0x1A, ruling T10).\n'
    '2. Tuner oscillator start-up with the chosen crystal,\n'
    '   over voltage (3.0 V) and temperature (cold).\n'
    '3. Front-end gain, noise figure, return loss; spurs from\n'
    '   the bucks, the hub crystals and USB.\n'
    '4. Eight simultaneous full multiplexes over one\n'
    '   High-Speed bus for 24 h.\n'
    '5. Thermal soak; four-cell power-on transient on VMID\n'
    '   while four cells stream.\n'
    '6. Sourcing: RTL2832U (C5151452) and R860 (C52043392)\n'
    '   are at zero stock at JLCPCB: pre-order, global\n'
    '   sourcing or consignment.\n'
    '7. The RTL2832U demodulates DVB-T only, not DVB-T2.')

INDEX_NOTE = (
    'SHEETS AND REFERENCE DESIGNATORS\n'
    'RF:  rf_frontend.kicad_sch,  references 1-99\n'
    'T1..T8:  tuner_cell.kicad_sch (one file, 8 instances),\n'
    '   references 1101-1199 (T1) .. 1801-1899 (T8)\n'
    'USB:  usb.kicad_sch,  references 300-399;  child pages\n'
    '   Root, LeafA, LeafB = usb_root, usb_leaf_a, usb_leaf_b\n'
    'Power:  power.kicad_sch,  references 400-499;  child pages\n'
    '   RF5V, Mech = power_rf5v, power_mech\n'
    'Every symbol carries Value, Footprint, LCSC (C-number),\n'
    'MPN and the DNP flag.  Default BOM: RF variant VU;\n'
    'cell EEPROM, TCXO option and pad shunts not fitted.')

NETS_NOTE = (
    'NETS THAT CROSS SHEETS  (all global; checked on every build)\n'
    'RF_T1..RF_T8:  RF -> T1..T8,  class RF75 (0.14 mm)\n'
    'USB_Tk_P / USB_Tk_N:  USB <-> Tk,  class USB90 (0.28 / 0.20 mm)\n'
    'PWR_EN_1..PWR_EN_8:  USB -> Tk,  cell LDO enable, staggered\n'
    'VMID 4.03 V:  Power -> T1..T8,  class Power\n'
    '+3V3 3.30 V:  Power -> USB,  class Power\n'
    '+5V_RF 5.00 V:  Power -> RF,  class Power\n'
    'GND:  all sheets\n'
    'VIN_JACK, VIN_PROT stay inside Power;  VBUS_UP inside USB.\n'
    'Port map (ruling U5):  leaf A ports 1-4 = T1-T4,\n'
    'leaf B ports 1-4 = T5-T8.   _P = D+,  _N = D-.\n'
    'Class RF50 (0.35 mm) exists only inside RF: LNA_OUT .. RF_STAR.')

_REF = re.compile(r'\b(GDT|FID|FB|TP|[JULFQDRCHY])(\d+)\b')


def check_texts(flat):
    """Every reference designator quoted in the diagram texts must exist in the flattened design."""
    missing = []
    for name, text in (('RF_TEXT', RF_TEXT), ('USB_TEXT', USB_TEXT), ('POWER_TEXT', POWER_TEXT),
                       ('CELL_TEXT', CELL_TEXT), ('GATES_NOTE', GATES_NOTE)):
        for m in _REF.finditer(text):
            ref = m.group(1) + m.group(2)
            if ref == 'R860' or len(m.group(2)) > 4:
                continue                                    # the tuner IC's name; JLCPCB C-numbers
            if ref not in flat.comps:
                missing.append(f'{name}: {ref}')
    return missing


def check_interface(flat):
    """Compare the global nets of the flattened design with INTERFACE.  Returns a list of error strings."""
    errs, users = [], {}
    for net, pins in flat.nets.items():
        if net.startswith('/'):
            continue                                        # local net of one sheet instance
        users[net] = {flat.comps[ref][1].names[0] for ref, _ in pins}
    for net, want in INTERFACE.items():
        got = users.pop(net, set())
        if got != set(want):
            errs.append(f'interface net {net}: used by {sorted(got)}, expected {sorted(want)}')
    for net, got in sorted(users.items()):
        m = re.search(r'_(T[1-8])$', net)
        if not m or got != {m.group(1)}:
            errs.append(f'global net {net} is not an interface net and is used by {sorted(got)}')
    return errs


def build(design, subsystems, cell, cell_ports, cell_offset):
    """Draw the root sheet and instantiate all top-level sheets.  Page order: RF, T1..T8, USB, Power."""
    root = design.root
    G = 2.54

    root.block('Block diagram: the boxes are the hierarchical sheets, the arrows are the global nets between them')
    d = root.drawing(287.0, 191.0)

    # ---- geometry (mm, multiples of 2.54 for everything a sheet symbol touches)
    y0 = 5 * G                                  # top of RF / T1 / USB
    pitch = 7 * G                               # cell pitch
    cell_h = 4 * G
    col_h = 7 * pitch + cell_h + G              # height of the RF and USB boxes
    rf_x, rf_w = 11 * G, 23 * G
    cell_x, cell_w = 49 * G, 14 * G
    usb_x, usb_w = 79 * G, 23 * G
    pw_x, pw_y, pw_w, pw_h = rf_x, y0 + col_h + 6 * G, usb_x + usb_w - rf_x, 9 * G
    lab_rf = G + 5 * 1.15 + 3.6 + 1.2           # stub + global label "RF_Tk" + clearance
    lab_usb = G + 8 * 1.15 + 3.6 + 1.2          # stub + global label "USB_Tk_P" / "PWR_EN_k"

    # ---- column headings
    d.text(rf_x, 2.0, 'RF front end', 1.8, bold=True)
    d.text(cell_x - 12, 2.0, 'Tuner cells T1..T8', 1.8, bold=True)
    d.text(usb_x, 2.0, 'USB hub tree', 1.8, bold=True)

    # ---- real sheets, in page order
    if 'RF' in subsystems:
        root.add(subsystems['RF'], 'RF', at=(d, rf_x, y0), size=(rf_w, col_h))
        d.text(rf_x + 2.0, y0 + 3.0, RF_TEXT)
    else:
        d.text(rf_x, y0, 'RF: design/sheets/rf_frontend.py\nnot present yet')
    if cell is not None:
        for k in CELLS:
            root.add(cell, f'T{k}', ref_offset=cell_offset(k), ports=cell_ports(k),
                     at=(d, cell_x, y0 + (k - 1) * pitch), size=(cell_w, cell_h))
    else:
        d.text(cell_x, y0, 'T1..T8: design/sheets/tuner_cell.py\nnot present yet')
    if 'USB' in subsystems:
        root.add(subsystems['USB'], 'USB', at=(d, usb_x, y0), size=(usb_w, col_h))
        d.text(usb_x + 2.0, y0 + 3.0, USB_TEXT)
    else:
        d.text(usb_x, y0, 'USB: design/sheets/usb.py\nnot present yet')
    if 'Power' in subsystems:
        root.add(subsystems['Power'], 'Power', at=(d, pw_x, pw_y), size=(pw_w, pw_h))
        d.text(pw_x + 2.0, pw_y + 3.0, POWER_TEXT)
    else:
        d.text(pw_x, pw_y, 'Power: design/sheets/power.py not present yet')

    # ---- arrows between the sheets (graphics; the nets themselves are the global labels on the cell pins)
    for k in CELLS:
        y = y0 + (k - 1) * pitch
        d.arrow((rf_x + rf_w, y + G), (cell_x - lab_rf, y + G))                             # RF_Tk
        d.arrow((cell_x + cell_w + lab_usb, y + 1.5 * G), (usb_x, y + 1.5 * G), both=True)   # USB_Tk_P / _N
        d.arrow((usb_x, y + 3 * G), (cell_x + cell_w + lab_usb, y + 3 * G))                  # PWR_EN_k
    mid_rf = (rf_x + rf_w + cell_x - lab_rf) / 2
    mid_usb = (cell_x + cell_w + lab_usb + usb_x) / 2
    d.text(mid_rf, y0 - 6.2, '8 x 75 ohm line\nRF75, <= 100 mm', justify='center')
    d.text(mid_usb, y0 - 6.2, 'USB 2.0 HS pair (USB90)\nand LDO enable', justify='center')
    d.text(cell_x - 12, y0 + 7 * pitch + cell_h + 4.2, CELL_TEXT)

    # ---- external connections
    ya = y0 + 2 * G
    d.arrow((0.5, ya), (rf_x, ya), width=0.5)
    d.text(0.5, ya - 9.0, 'Antenna\n75 ohm, F\nfemale (J1)')
    d.text(0.5, ya + 2.0, 'VHF III +\nUHF IV/V')
    yu = y0 + 2 * G
    d.arrow((usb_x + usb_w, yu), (286.5, yu), both=True, width=0.5)
    d.text(usb_x + usb_w + 2.0, yu - 9.0, 'USB-C (J301)\nto Linux host,\ndata only')
    d.text(usb_x + usb_w + 2.0, yu + 2.0, 'USB 2.0\nHigh-Speed')
    yp = pw_y + 5 * G
    d.arrow((286.5, yp), (pw_x + pw_w, yp), width=0.5)
    d.text(pw_x + pw_w + 2.0, yp - 9.0, 'DC jack (J401)\n12 V (9-20 V),\ncentre +')
    d.text(pw_x + pw_w + 2.0, yp + 2.0, '12 W typ at 12 V,\nadapter >= 2 A\n(spec 04 sect. 1)')

    # ---- supply rails from the power sheet
    yb = y0 + col_h
    xr = rf_x + 16 * G
    d.arrow((xr, pw_y), (xr, yb), width=0.5)
    d.text(xr + 2.0, yb + 5.0, '+5V_RF  5.0 V\nto the LNA')
    xu = usb_x + 16 * G
    d.arrow((xu, pw_y), (xu, yb), width=0.5)
    d.text(xu + 2.0, yb + 5.0, '+3V3  3.3 V\nto the three hubs')
    xc = cell_x + cell_w + lab_usb + 4.0
    d.arrow((xc, pw_y), (xc, yb - 2 * G), width=0.5)
    d.text(xc + 2.0, yb + 5.0, 'VMID  4.03 V\nto 8 cell LDOs')

    # ---- notes
    root.block('Notes')
    root.note(GATES_NOTE)
    root.note(NETS_NOTE)
    root.note(INDEX_NOTE)
    return root
