"""Demo reusable sheet: instantiated twice from the root with different reference offsets.

TOOLCHAIN DEMO ONLY - the circuit is deliberately meaningless.
"""


def build(design):
    sh = design.sheet('demo_cell', 'Demo cell (one file, instantiated 2 times)')
    # per-instance GLOBAL net: appears in the netlist as LED_A_T1 / LED_A_T2
    design.add_globals('LED_A_${SHEETNAME}')
    sh.port('USB_DP', 'bidirectional', side='left')
    sh.port('USB_DM', 'bidirectional', side='left')
    sh.port('PWR_EN', 'input')

    sh.block('Cell regulator')
    u1 = sh.part('U1', 'ldo_tlv75533')
    u1.pins({'6/IN': 'VMID', '4/EN': 'PWR_EN', '1/OUT': '+3V3_CELL', '3/GND': 'GND'})
    sh.two('C1', 'c0402_1u', 'VMID', 'GND')
    sh.two('C2', 'c0402_1u', '+3V3_CELL', 'GND')
    sh.two('R5', 'r0402_0r', 'PWR_EN', 'VMID', dnp=True)     # DNP: always-on strap
    sh.note('+3V3_CELL is a local label: it becomes /T1/+3V3_CELL,\n/T2/+3V3_CELL in the netlist.')

    sh.block('Cell logic')
    u2 = sh.part('U2', 'eeprom_m24c02', dnp=False)
    u2.pins({8: '+3V3_CELL', 4: 'GND', 1: 'GND', 2: 'GND', 3: 'GND', 5: 'SDA', 6: 'SCL', 7: 'GND'})
    u3 = sh.part('U3', 'buf_74lvc2g17_easyeda')             # symbol from the project library
    u3.pins({'1/1A': 'USB_DP', '6/1Y': 'SCL', '3/2A': 'USB_DM', '4/2Y': 'LED_A_${SHEETNAME}',
             '5/VCC': '+3V3_CELL', '2/GND': 'GND'})
    sh.two('R1', 'r0402_10k', '+3V3_CELL', 'SDA')
    sh.two('R2', 'r0402_1k', 'LED_A_${SHEETNAME}', 'LED_K')
    sh.two('D1', 'led_0603_red', 'GND', 'LED_K')
    sh.two('C3', 'c0402_100n', '+3V3_CELL', 'GND')
    return sh
