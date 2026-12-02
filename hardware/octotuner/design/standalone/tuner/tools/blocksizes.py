#!/usr/bin/env python3
"""Print the size of every layout block of the tuner-cell sheet (helper for choosing col_height / paper).
Run from design/:  python3 standalone/tuner/tools/blocksizes.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from octo.build import load_design
from octo.emit import Emitter
from octo import ModelError

d = load_design('standalone/tuner')
try:
    em = Emitter(d)
except ModelError as e:
    print('Emitter:', e)
    raise SystemExit(1)
for sh in d.sheets.values():
    print(sh.name, sh.paper)
    for b in sh.blocks:
        if b.items:
            w, h, placed = em._layout_block(sh, b)
            print(f'  {w:6.0f} x {h:5.0f}  {b.title}')
