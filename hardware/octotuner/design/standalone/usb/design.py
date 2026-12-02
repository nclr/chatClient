"""Standalone build of the USB subsystem (design/sheets/usb.py) on a private root; NOT the OctoTuner board.

    cd design && python3 -m octo.build --design standalone/usb/design.py all

The root instantiates only the USB sheet, under the same instance name ("USB") and with the same global
and power net lists as design/octotuner.py, so every net name in the netlist is the one the board will have.
Each interface net gets one stand-in test pad (the tuner cells of the real board); GND and +3V3 get a PWR_FLAG
here (on the board that is the power sheet's job; VBUS_UP is flagged inside the USB sheet, which sources it).
Private directories, so that work in progress in the other subsystems cannot break this build:
  parts/  usb.json (link to design/parts/usb.json) + standalone_stubs.json
  lib/    octo_usb.kicad_sym, octo_usb.pretty (links to lib/); octo_pwr.kicad_sym is generated here
  kicad/  generated schematics, tables, project;  kicad/out/ reports
"""
import re
from pathlib import Path

from octo import Design, ModelError
from sheets import usb

HERE = Path(__file__).resolve().parent
POWER_NETS = ['GND', 'VIN_JACK', 'VIN_PROT', 'VMID', '+3V3', '+5V_RF', 'VBUS_UP']      # = octotuner.py
CELLS = range(1, 9)
USB_REFS = (300, 399)                                                                   # = octotuner.py


def _refs(sheet, seen=None):
    """All references on a sheet and its child sheets (octotuner.py checks the top sheet only)."""
    out = [r for r in sheet.parts if not r.startswith('#')]
    for inst in sheet.children:
        out += _refs(inst.sheet)
    return out


def build():
    glob = ([f'RF_T{k}' for k in CELLS] + [f'USB_T{k}_{s}' for k in CELLS for s in 'PN']
            + [f'PWR_EN_{k}' for k in CELLS])                                           # = octotuner.py
    d = Design('usb_standalone', 'OctoTuner USB subsystem - standalone build', rev='A', date='2026-12-01',
               out_dir=HERE / 'kicad', lib_dir=HERE / 'lib', parts_dirs=[HERE / 'parts'],
               power=POWER_NETS, globals=glob)
    root = d.root
    root.block('USB sheet under test')
    sheet = usb.build(d)
    bad = [r for r in _refs(sheet) if not USB_REFS[0] <= int(re.search(r'\d+$', r).group()) <= USB_REFS[1]]
    if bad:
        raise ModelError(f'usb: reference number(s) outside {USB_REFS}: {", ".join(bad)}')
    root.add(sheet, 'USB')
    root.block('Stand-ins for the tuner cells and the power sheet (not in the BOM)')
    n = 100
    for k in CELLS:
        for net in (f'USB_T{k}_P', f'USB_T{k}_N', f'PWR_EN_{k}'):
            n += 1
            root.part(f'TP{n}', 'sa_usb_stub_tp').pin(1, net)
    root.pwr_flag('GND')
    root.pwr_flag('+3V3')
    return d
