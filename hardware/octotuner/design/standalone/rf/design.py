"""Standalone build of the RF front-end sheet (design/sheets/rf_frontend.py) on a private root.

    cd design && python3 -m octo.build --design standalone/rf/design.py all

The root instantiates only the RF sheet, under the same instance name ("RF") as the real board, so
the net names in the netlist are the ones the board will have.  Each interface net gets one stand-in
test pad (the tuner cells / the 5 V regulator of the real board) and GND gets a PWR_FLAG.
Private directories (so that work in progress by the other subsystems cannot break this build):
  parts/  rf.json (link to design/parts/rf.json) + stand-in parts
  lib/    octo_rf.kicad_sym, octo_rf.pretty (links to lib/); octo_pwr.kicad_sym is generated here
  kicad/  generated schematic, tables, project;  kicad/out/ reports
"""
from pathlib import Path

from octo import Design
from sheets import rf_frontend

HERE = Path(__file__).resolve().parent


def build():
    d = Design('rf_standalone', 'OctoTuner RF standalone', rev='A', date='2026-12-01',
               out_dir=HERE / 'kicad', lib_dir=HERE / 'lib', parts_dirs=[HERE / 'parts'],
               power=['GND', '+5V_RF'], globals=[f'RF_T{k}' for k in range(1, 9)])
    root = d.root
    root.block('RF sheet under test')
    root.add(rf_frontend.build(d), 'RF')
    root.block('Stand-ins for the rest of the board (not in the BOM)')
    for k in range(1, 9):
        root.part(f'TP{100 + k}', 'sa_stub_tp').pin(1, f'RF_T{k}')      # tuner cell k, RF_IN
    root.part('TP109', 'sa_stub_tp').pin(1, '+5V_RF')                   # power sheet, 5 V LDO output
    root.pwr_flag('GND')
    root.pwr_flag('+5V_RF')
    return d
