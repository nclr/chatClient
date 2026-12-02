"""OctoTuner top level: project, global nets, and the hierarchy.

    cd design && python3 -m octo.build all          (this file is the default --design)

The root sheet holds no circuitry.  It instantiates
  sheets/rf_frontend.py  -> sheet "RF"      (references 1-99)
  sheets/tuner_cell.py   -> sheets "T1".."T8", ONE file used 8 times (references 1000+100*k+n)
  sheets/usb.py          -> sheet "USB"     (references 300-399; child pages Root, LeafA, LeafB)
  sheets/power.py        -> sheet "Power"   (references 400-499; child pages RF5V, Mech)
Each module exposes  build(design) -> octo.Sheet .  A module that does not exist is skipped with a note on
the root sheet, so a subsystem can be brought up alone.  The drawing of the root sheet (block diagram, notes)
is sheets/root.py.

Checks made here on every build, before anything is written:
  - reference numbers of every subsystem, INCLUDING its child pages, lie in its range (ARCHITECTURE section 4);
  - the nets that cross sheet boundaries are exactly those of sheets/root.py INTERFACE, each used by exactly
    the sheets listed there; every other global net stays inside one sheet instance;
  - the reference designators quoted on the root sheet exist.
"""
import importlib
import importlib.util
import re
from pathlib import Path

from octo import Design, ModelError
from sheets import root as root_sheet

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent

# ARCHITECTURE.md section 4
POWER_NETS = ['GND', 'VIN_JACK', 'VIN_PROT', 'VMID', '+3V3', '+5V_RF', 'VBUS_UP']
CELLS = range(1, 9)
GLOBAL_NETS = ([f'RF_T{k}' for k in CELLS] + [f'USB_T{k}_{s}' for k in CELLS for s in 'PN'] +
               [f'PWR_EN_{k}' for k in CELLS])
#               module         instance  reference range
SUBSYSTEMS = [('rf_frontend', 'RF',     (1, 99)),
              ('usb',         'USB',    (300, 399)),
              ('power',       'Power',  (400, 499))]
CELL_MODULE, CELL_REFS = 'tuner_cell', (1, 99)


def cell_ports(k):
    """Root-side nets for the ports of tuner cell k (ARCHITECTURE T8; VMID and GND are global power nets,
    used directly inside the cell, so they are not ports).  Ruling U5: leaf A ports 1-4 = T1-T4, leaf B
    ports 1-4 = T5-T8, which the USB sheet implements by driving USB_Tk_P/N and PWR_EN_k."""
    return {'RF_IN': f'RF_T{k}', 'USB_DP': f'USB_T{k}_P', 'USB_DM': f'USB_T{k}_N', 'PWR_EN': f'PWR_EN_{k}'}


def cell_offset(k):
    """Reference offset of tuner cell k: cell 1 = 1101.., cell 8 = 1801.."""
    return 1000 + 100 * k


def _module(name):
    if importlib.util.find_spec(f'sheets.{name}') is None:
        return None
    return importlib.import_module(f'sheets.{name}')


def _check_refs(sheet, lo, hi, _seen=None):
    """References of ``sheet`` and of all its child pages must lie in lo..hi."""
    seen = set() if _seen is None else _seen
    if sheet in seen:
        return
    seen.add(sheet)
    bad = [r for r in sheet.parts if not r.startswith('#') and not lo <= int(re.search(r'\d+$', r).group()) <= hi]
    if bad:
        raise ModelError(f'sheet "{sheet.name}": reference number(s) outside {lo}-{hi}: {", ".join(bad)}')
    for c in sheet.children:
        if c.ref_offset:
            raise ModelError(f'sheet "{sheet.name}": child "{c.name}" uses a reference offset; subsystem pages '
                             f'must number their parts directly in {lo}-{hi}')
        _check_refs(c.sheet, lo, hi, seen)


def build():
    d = Design('octotuner', 'OctoTuner', rev='A', date='2026-12-02',
               description='8 x RTL2832U + R860 DVB-T tuner board, one antenna input, one USB 2.0 port',
               out_dir=PROJECT / 'kicad', lib_dir=PROJECT / 'lib', parts_dirs=[HERE / 'parts'],
               power=POWER_NETS, globals=GLOBAL_NETS)
    subs = {}
    for mod, inst, (lo, hi) in SUBSYSTEMS:
        m = _module(mod)
        if m is None:
            continue
        subs[inst] = m.build(d)
        _check_refs(subs[inst], lo, hi)
    m = _module(CELL_MODULE)
    cell = m.build(d) if m is not None else None
    if cell is not None:
        _check_refs(cell, *CELL_REFS)
    root_sheet.build(d, subs, cell, cell_ports, cell_offset)

    if cell is not None and len(subs) == len(SUBSYSTEMS):          # complete board: check the interfaces
        flat = d.flatten()
        errs = root_sheet.check_interface(flat)
        errs += [f'root sheet text quotes a part that does not exist: {e}' for e in root_sheet.check_texts(flat)]
        if errs:
            raise ModelError('integration errors:\n  ' + '\n  '.join(errs))
    return d
