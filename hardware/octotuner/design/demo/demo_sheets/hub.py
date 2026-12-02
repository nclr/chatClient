"""Demo sub-sheet (instantiated once): a USB2514B hub with support parts.

TOOLCHAIN DEMO ONLY - plausible-looking but NOT a reviewed circuit and NOT the OctoTuner hub.
"""
from octo import NC


def build(design):
    """Entry point: create the sheet in ``design`` and return it."""
    sh = design.sheet('demo_hub', 'Demo hub (ordinary sub-sheet)')
    for n in ('DN1_P', 'DN1_N', 'DN2_P', 'DN2_N'):
        sh.port(n, 'bidirectional')
    sh.port('PWR_EN1', 'output')
    sh.port('PWR_EN2', 'output')

    sh.block('Hub controller', col_height=150)
    u1 = sh.part('U1', 'usb2514bi')
    u1.all('VDDA33', '+3V3').all('VDD33', '+3V3')            # pins 5,10,29,36 and 15,23
    u1.pins({
        '37/VSS': 'GND',
        '30/USBDM_UP': 'USB_UP_N', '31/USBDP_UP': 'USB_UP_P',
        '1/USBDM_DN1/PRT_DIS_M1': 'DN1_N', '2/USBDP_DN1/PRT_DIS_P1': 'DN1_P',
        '3/USBDM_DN2/PRT_DIS_M2': 'DN2_N', '4/USBDP_DN2/PRT_DIS_P2': 'DN2_P',
        12: 'PWR_EN1', 16: 'PWR_EN2',
        13: 'OCS_PU', 17: 'OCS_PU', 19: 'OCS_PU', 21: 'OCS_PU',
        '33/XTALIN/CLKIN': 'XI', '32/XTALOUT': 'XO',
        '35/RBIAS': 'RBIAS', '34/PLLFILT': 'PLLFILT', '14/CRFILT': 'CRFILT',
        '27/VBUS_DET': 'VBUS_DET', '26/RESET_N': '~{HUB_RESET}', '11/TEST': 'GND',
        22: 'SDA', 24: 'SCL', 28: 'SUSP_IND',
        '25/HS_IND/CFG_SEL1': NC,                            # NC works in a pin map too
    })
    u1.nc(6, 7, 8, 9, 18, 20)                                # unused downstream ports 3 and 4

    sh.block('Clock, bias, straps')
    y1 = sh.part('Y1', 'xtal_24m_3225')
    y1.pins({1: 'XI', 3: 'XO', '2/G': 'GND'})                # pin 4 is stacked on pin 2
    sh.two('R1', 'r0402_12k', 'RBIAS', 'GND')
    sh.two('C1', 'c0402_1u', 'PLLFILT', 'GND')
    sh.two('C2', 'c0402_1u', 'CRFILT', 'GND')
    sh.two('R2', 'r0402_10k', '+3V3', 'OCS_PU')
    sh.two('R3', 'r0402_10k', '+3V3', '~{HUB_RESET}')
    sh.two('C3', 'c0402_100n', '~{HUB_RESET}', 'GND')
    sh.two('R4', 'r0402_10k', 'VBUS', 'VBUS_DET')
    sh.two('R5', 'r0402_10k', 'VBUS_DET', 'GND')
    sh.two('R6', 'r0402_10k', 'SUSP_IND', 'GND')
    sh.note('Notes are free text inside a block.\nSecond line of the note.')

    sh.block('Configuration EEPROM (not fitted)')
    u2 = sh.part('U2', 'eeprom_m24c02')                      # dnp_default: true in the catalogue
    u2.pins({'8/VCC': '+3V3', '4/VSS': 'GND', 1: 'GND', 2: 'GND', 3: 'GND',
             '5/SDA': 'SDA', '6/SCL': 'SCL', '7/~{WC}': 'GND'})
    sh.two('R7', 'r0402_10k', '+3V3', 'SDA', dnp=True)
    sh.two('R8', 'r0402_10k', '+3V3', 'SCL', dnp=True)

    sh.block('3.3 V regulator and decoupling')
    u3 = sh.part('U3', 'ldo_tlv75533')
    u3.pins({'6/IN': 'VMID', '4/EN': 'VMID', '1/OUT': '+3V3', '3/GND': 'GND'})   # 2, 5 are NC-type pins
    for n in range(4, 10):
        sh.two(f'C{n}', 'c0402_100n', '+3V3', 'GND')
    sh.two('C10', 'c0402_1u', 'VMID', 'GND')
    sh.two('C11', 'c0402_1u', '+3V3', 'GND')

    sh.block('Status LED (multi-unit symbol)')
    u4 = sh.part('U4', 'buf_74lvc2g17')
    u4.pins({1: 'SUSP_IND', 6: 'LED_A', 3: 'GND', 5: '+3V3', 2: 'GND'})
    u4.nc(4)
    sh.two('R9', 'r0402_1k', 'LED_A', 'LED_K')
    sh.two('D1', 'led_0603_red', 'GND', 'LED_K')             # pin 1 = K, pin 2 = A
    return sh
