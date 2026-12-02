"""Standalone build of the power subsystem (design/sheets/power.py) on a private root; NOT the OctoTuner board.

    cd design && python3 -m octo.build --design standalone/power/design.py all

The root instantiates only the power sheet, under the same instance name ("Power") and with the same power and
global net lists as design/octotuner.py, so every net name in the netlist is the one the board will have and the
generated lib/octo_pwr.kicad_sym equals the one the real root writes.  The power sheet has no ports and no global
signal nets; its interface is the power nets VIN_JACK, VIN_PROT, VMID, +3V3, +5V_RF, GND, all of which it sources
itself, so the root needs no stand-in parts.
Private directories, so that work in progress in the other subsystems cannot break this build:
  parts/  power.json (link to design/parts/power.json) - proves the sheet needs no other subsystem's catalogue
  lib/    octo_power.kicad_sym, octo_power.pretty (links to lib/); octo_pwr.kicad_sym is generated here
  kicad/  generated schematics, tables, project;  kicad/out/ reports
"""
import re
import sys
from pathlib import Path

from octo import Design, ModelError

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1]
if str(DESIGN) not in sys.path:
    sys.path.insert(0, str(DESIGN))
from sheets import power                                                                # noqa: E402

POWER_NETS = ['GND', 'VIN_JACK', 'VIN_PROT', 'VMID', '+3V3', '+5V_RF', 'VBUS_UP']      # = octotuner.py
CELLS = range(1, 9)
POWER_REFS = (400, 499)                                                                 # = octotuner.py


def _refs(sheet):
    """All references on a sheet and its child sheets."""
    out = [r for r in sheet.parts if not r.startswith('#')]
    for inst in sheet.children:
        out += _refs(inst.sheet)
    return out


def build():
    glob = ([f'RF_T{k}' for k in CELLS] + [f'USB_T{k}_{s}' for k in CELLS for s in 'PN']
            + [f'PWR_EN_{k}' for k in CELLS])                                           # = octotuner.py
    d = Design('power_standalone', 'OctoTuner power subsystem - standalone build', rev='A', date='2026-12-02',
               out_dir=HERE / 'kicad', lib_dir=HERE / 'lib', parts_dirs=[HERE / 'parts'],
               power=POWER_NETS, globals=glob)
    root = d.root
    root.block('Power sheet under test')
    sheet = power.build(d)
    bad = [r for r in _refs(sheet) if not POWER_REFS[0] <= int(re.search(r'\d+$', r).group()) <= POWER_REFS[1]]
    if bad:
        raise ModelError(f'power: reference number(s) outside {POWER_REFS}: {", ".join(bad)}')
    root.add(sheet, 'Power')
    root.note('The real root is design/octotuner.py.')
    return d
