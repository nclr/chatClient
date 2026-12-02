"""Toolchain proof design (NOT the OctoTuner circuit).

    cd design && python3 -m octo.build --design demo all

Root sheet + one ordinary sub-sheet (demo_hub) + one sheet instantiated twice (demo_cell).
"""
from pathlib import Path

from octo import Design
from demo_sheets import cell, hub

HERE = Path(__file__).resolve().parent


def build():
    d = Design('octodemo', 'octo toolchain demo', rev='0', date='2026-12-01',
               out_dir=HERE / 'kicad', lib_dir=HERE / 'lib', parts_dirs=[HERE / 'parts'],
               power=['GND', '+3V3', 'VMID', 'VBUS'],        # VMID has no stock symbol -> generated
               globals=['USB_UP_P', 'USB_UP_N'])
    root = d.root

    root.block('Connectors and power flags')
    j1 = root.part('J1', 'hdr_1x02')
    j1.pins({1: 'VMID', 2: 'GND'})
    j2 = root.part('J2', 'hdr_1x04')
    j2.pins({1: 'VBUS', 2: 'USB_UP_N', 3: 'USB_UP_P', 4: 'GND'})
    root.pwr_flag('VMID')
    root.pwr_flag('GND')
    root.pwr_flag('VBUS')
    root.part('H1', 'mounting_hole_m3')                      # zero-pin part, catalogue "bom": false
    root.part('TP1', 'testpoint_1mm').pin(1, 'PWR_EN_1')     # one-pin part

    root.block('Hierarchy')
    root.add(hub.build(d), 'Hub', ports={
        'DN1_P': 'USB_T1_P', 'DN1_N': 'USB_T1_N', 'DN2_P': 'USB_T2_P', 'DN2_N': 'USB_T2_N',
        'PWR_EN1': 'PWR_EN_1', 'PWR_EN2': 'PWR_EN_2'})
    c = cell.build(d)
    for k in (1, 2):
        root.add(c, f'T{k}', ref_offset=1000 + 100 * k, ports={
            'USB_DP': f'USB_T{k}_P', 'USB_DM': f'USB_T{k}_N', 'PWR_EN': f'PWR_EN_{k}'})
    return d
