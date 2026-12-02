"""Integration check: the REAL root (design/octotuner.py, all subsystems as they are on disk right now) built
into a private output directory, so that the shared kicad/ directory is not touched.

    cd design && python3 -m octo.build --design standalone/power/full.py gen erc netlist parity fpcheck bom

Only the output directory differs from the real build (standalone/power/kicad_full instead of kicad/); the
libraries are the project's lib/ (read; lib/octo_pwr.kicad_sym is rewritten only if its content changed, and
the power-net list is the real root's own).  The result depends on the state of the other subsystems' files at
the time of the run.
"""
from pathlib import Path

import octotuner

HERE = Path(__file__).resolve().parent


def build():
    d = octotuner.build()
    d.out_dir = HERE / 'kicad_full'
    return d
