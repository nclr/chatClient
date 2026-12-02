"""Standalone build of the tuner cell (private root; NOT the OctoTuner board).

    cd design && python3 -m octo.build --design standalone/tuner all
    cd design && TUNER_CELLS=8 python3 -m octo.build --design standalone/tuner gen erc netlist parity   (8 instances)

The root holds only test-fixture connectors and instantiates sheets/tuner_cell.py TWICE (T1, T2) exactly the
way design/octotuner.py does it for T1..T8: same port map, same reference offsets (1000 + 100*k), same
reference-range check, same global nets.  Two instances prove per-instance annotation and net naming.

Isolation from the other subsystem authors:
  * parts/ here holds a symlink to design/parts/tuner.json plus fixture.json, so only the tuner catalogue is
    loaded (proves the cell needs no other subsystem's catalogue);
  * the power-net list is the one of octotuner.py, so the generated lib/octo_pwr.kicad_sym is byte-identical
    to what the real root writes.
"""
import os
import re
import sys
from pathlib import Path

from octo import Design, ModelError

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1]
PROJECT = DESIGN.parent
if str(DESIGN) not in sys.path:
    sys.path.insert(0, str(DESIGN))
from sheets import tuner_cell                       # noqa: E402

POWER_NETS = ['GND', 'VIN_JACK', 'VIN_PROT', 'VMID', '+3V3', '+5V_RF', 'VBUS_UP']     # = octotuner.py
# 2 instances by default; TUNER_CELLS=8 builds all eight exactly like the real root (integration check).
CELLS = tuple(range(1, int(os.environ.get('TUNER_CELLS', '2')) + 1))
CELL_REFS = (1, 99)                                  # = octotuner.py CELL_REFS


def cell_ports(k):                                   # = octotuner.py cell_ports
    return {'RF_IN': f'RF_T{k}', 'USB_DP': f'USB_T{k}_P', 'USB_DM': f'USB_T{k}_N', 'PWR_EN': f'PWR_EN_{k}'}


def build():
    glob = [f'RF_T{k}' for k in CELLS] + [f'USB_T{k}_{s}' for k in CELLS for s in 'PN'] + [f'PWR_EN_{k}' for k in CELLS]
    d = Design('tuner_standalone', 'OctoTuner tuner cell - standalone build (2 instances + fixture)', rev='A',
               date='2026-12-01', out_dir=HERE / 'kicad', lib_dir=PROJECT / 'lib', parts_dirs=[HERE / 'parts'],
               power=POWER_NETS, globals=glob)
    root = d.root
    root.block('Fixture (stands in for RF star, hub ports, PWR_EN drivers, VMID trunk)')
    for k in CELLS:
        j = root.part(f'J{k}', 'fix_conn_1x06')
        j.pins({1: f'RF_T{k}', 2: f'USB_T{k}_P', 3: f'USB_T{k}_N', 4: f'PWR_EN_{k}', 5: 'VMID', 6: 'GND'})
    root.pwr_flag('VMID')
    root.pwr_flag('GND')
    root.note('Fixture parts have "bom": false.\nThe real root is design/octotuner.py.')

    root.block('Tuner cells: tuner_cell.kicad_sch instantiated twice', new_row=True)
    cell = tuner_cell.build(d)
    bad = [r for r in cell.parts if not r.startswith('#')
           and not CELL_REFS[0] <= int(re.search(r'\d+$', r).group()) <= CELL_REFS[1]]
    if bad:
        raise ModelError(f'tuner_cell: reference number(s) outside {CELL_REFS}: {", ".join(bad)}')
    for k in CELLS:
        root.add(cell, f'T{k}', ref_offset=1000 + 100 * k, ports=cell_ports(k))
    return d
