#!/usr/bin/env python3
"""Net-class hints of the RF sheet (RF75 / RF50 / Power), and the proof that KiCad resolves them.

    cd design
    python3 standalone/rf/netclasses.py print    # pattern list for the board project (kicad/octotuner.kicad_pro)
    python3 standalone/rf/netclasses.py apply    # write net_settings into standalone/rf/kicad/rf_standalone.kicad_pro
    python3 standalone/rf/netclasses.py check    # throw-away board + kicad-cli pcb drc: class of every net

The schematic tool does not write net classes ("gen" keeps whatever net_settings the project file
holds), so for the real board the PCB step merges the output of "print" into its own net_settings.
Class values: docs/research/05_jlcpcb_dfm.md section 3.2 plus RF50 = 0.35 mm (ARCHITECTURE M2).

"check" builds a board that has one track per net name of the RF sheet (plus look-alike names that
must stay Default), a project file with the classes and patterns, and a rule file in which each
class has its own impossible minimum track width; the DRC report then shows which class KiCad
gave to each net.  Finding (KiCad 9.0.9): the board editor resolves the exact-name patterns for
hierarchical nets ("/RF/RF_ANT"); the schematic netlist export reports the class only for global
nets (RF_T1.., +5V_RF) and "Default" for hierarchical ones, whatever the pattern.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from sheets import rf_frontend                           # noqa: E402

PRO = HERE / 'kicad' / 'rf_standalone.kicad_pro'
BASE = {'clearance': 0.15, 'track_width': 0.2, 'via_diameter': 0.6, 'via_drill': 0.3, 'microvia_diameter': 0.3,
        'microvia_drill': 0.1, 'diff_pair_width': 0.2, 'diff_pair_gap': 0.2, 'diff_pair_via_gap': 0.25,
        'bus_width': 12, 'wire_width': 6, 'line_style': 0, 'pcb_color': 'rgba(0, 0, 0, 0.000)',
        'schematic_color': 'rgba(0, 0, 0, 0.000)'}
CLASSES = [dict(BASE, name='Default', priority=2147483647),
           dict(BASE, name='RF75', priority=0, track_width=0.14),
           dict(BASE, name='RF50', priority=1, track_width=0.35),
           dict(BASE, name='Power', priority=3, clearance=0.2, track_width=0.5, via_diameter=0.8, via_drill=0.4)]


def patterns():
    return [{'netclass': c, 'pattern': n} for c, n in rf_frontend.netclass_patterns('RF')]


def main(cmd):
    if cmd == 'print':
        print(json.dumps(patterns(), indent=2))
    elif cmd == 'apply':
        pro = json.loads(PRO.read_text())
        pro['net_settings'] = {'classes': CLASSES, 'meta': {'version': 4}, 'netclass_patterns': patterns()}
        PRO.write_text(json.dumps(pro, indent=2, sort_keys=True) + '\n')
        print(f'{PRO.name}: {len(CLASSES)} classes, {len(patterns())} patterns written')
    elif cmd == 'check':
        import subprocess
        import tempfile
        import pcbnew
        want = {p['pattern']: p['netclass'] for p in patterns()}
        controls = ['/RF/STAB_A', '/RF/STAB_B', 'GND', 'RF_T1x', '/RF/RF_ANT2', '/USB/RF_ANT', '/T1/RF_STAR']
        names = list(want) + controls
        width = {'RF75': 5, 'RF50': 6, 'Power': 7}                 # impossible minimum width per class, mm
        with tempfile.TemporaryDirectory() as tmp:
            b = pcbnew.BOARD()
            for i, n in enumerate(names):
                ni = pcbnew.NETINFO_ITEM(b, n)
                b.Add(ni)
                tr = pcbnew.PCB_TRACK(b)
                tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(10), pcbnew.FromMM(10 + i)))
                tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(20), pcbnew.FromMM(10 + i)))
                tr.SetLayer(pcbnew.F_Cu)
                tr.SetNet(ni)
                b.Add(tr)
            pcbnew.SaveBoard(f'{tmp}/t.kicad_pcb', b)
            Path(f'{tmp}/t.kicad_pro').write_text(json.dumps({
                'meta': {'filename': 't.kicad_pro', 'version': 3},
                'net_settings': {'classes': CLASSES, 'meta': {'version': 4}, 'netclass_patterns': patterns()}}))
            Path(f'{tmp}/t.kicad_dru').write_text('(version 1)\n' + ''.join(
                f'(rule "is_{c}"\n\t(condition "A.NetClass == \'{c}\' && A.Type == \'track\'")\n'
                f'\t(constraint track_width (min {w}mm)))\n' for c, w in width.items()))
            r = subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '-o',
                                f'{tmp}/drc.json', f'{tmp}/t.kicad_pcb'], capture_output=True, text=True)
            rep = json.loads(Path(f'{tmp}/drc.json').read_text())
        got = {}
        for v in rep.get('violations', []):
            m = re.search(r'min width (\d+)', v['description'])
            if v['type'] != 'track_width' or not m:
                continue
            cls = {w: c for c, w in width.items()}.get(int(m.group(1)))
            for it in v['items']:
                got[re.search(r'\[(.+?)\]', it['description']).group(1)] = cls
        bad = 0
        for n in names:
            g, e = got.get(n, 'Default'), want.get(n, 'Default')
            bad += g != e
            print(f'  {"ok " if g == e else "BAD"} {n:18s} class {g}' + ('' if g == e else f' (expected {e})'))
        print(f'net classes (kicad-cli pcb drc, exit {r.returncode}): {len(names)} nets, {bad} wrong')
        return 1 if bad else 0
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ''))
