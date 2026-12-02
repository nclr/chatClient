"""OctoTuner top level: root sheet, global nets, and the hierarchy.

    cd design && python3 -m octo.build all          (this file is the default --design)

The root sheet holds no circuitry.  It instantiates
  sheets/power.py        -> sheet "Power"   (references 400-499)
  sheets/usb.py          -> sheet "USB"     (references 300-399)
  sheets/rf_frontend.py  -> sheet "RF"      (references 1-99)
  sheets/tuner_cell.py   -> sheets "T1".."T8", ONE file used 8 times (references 1000+100*k+n)
Each module exposes  build(design) -> octo.Sheet .  A module that does not exist yet is skipped
with a note on the root sheet, so the subsystems can be brought up one at a time.
"""
import importlib
import importlib.util
import re
from pathlib import Path

from octo import Design, ModelError

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent

# ARCHITECTURE.md section 4
POWER_NETS = ['GND', 'VIN_JACK', 'VIN_PROT', 'VMID', '+3V3', '+5V_RF', 'VBUS_UP']
CELLS = range(1, 9)
GLOBAL_NETS = ([f'RF_T{k}' for k in CELLS] + [f'USB_T{k}_{s}' for k in CELLS for s in 'PN'] +
               [f'PWR_EN_{k}' for k in CELLS])
#               module         instance  reference range
SUBSYSTEMS = [('power',       'Power',  (400, 499)),
              ('usb',         'USB',    (300, 399)),
              ('rf_frontend', 'RF',     (1, 99))]
CELL_MODULE, CELL_REFS = 'tuner_cell', (1, 99)


def cell_ports(k):
    """Root-side nets for the ports of tuner cell k (ARCHITECTURE T8; VMID and GND are global
    power nets, used directly inside the cell, so they are not ports)."""
    return {'RF_IN': f'RF_T{k}', 'USB_DP': f'USB_T{k}_P', 'USB_DM': f'USB_T{k}_N', 'PWR_EN': f'PWR_EN_{k}'}


def _module(name):
    if importlib.util.find_spec(f'sheets.{name}') is None:
        return None
    return importlib.import_module(f'sheets.{name}')


def _check_refs(sheet, lo, hi):
    bad = [r for r in sheet.parts if not r.startswith('#') and not lo <= int(re.search(r'\d+$', r).group()) <= hi]
    if bad:
        raise ModelError(f'sheet "{sheet.name}": reference number(s) outside {lo}-{hi}: {", ".join(bad)}')


def build():
    d = Design('octotuner', 'OctoTuner - 8 x RTL2832U + R860 DVB-T tuner board', rev='A', date='2026-12-01',
               out_dir=PROJECT / 'kicad', lib_dir=PROJECT / 'lib', parts_dirs=[HERE / 'parts'],
               power=POWER_NETS, globals=GLOBAL_NETS)
    root = d.root
    root.block('Subsystems (all connections by global nets)')
    for mod, inst, (lo, hi) in SUBSYSTEMS:
        m = _module(mod)
        if m is None:
            root.note(f'{inst}: design/sheets/{mod}.py not present yet')
            continue
        sheet = m.build(d)
        _check_refs(sheet, lo, hi)
        root.add(sheet, inst)                       # subsystem sheets have no ports

    root.block('Tuner cells: tuner_cell.kicad_sch instantiated 8 times', new_row=True)
    m = _module(CELL_MODULE)
    if m is None:
        root.note(f'T1..T8: design/sheets/{CELL_MODULE}.py not present yet')
    else:
        cell = m.build(d)
        _check_refs(cell, *CELL_REFS)
        for k in CELLS:
            root.add(cell, f'T{k}', ref_offset=1000 + 100 * k, ports=cell_ports(k))
    return d
