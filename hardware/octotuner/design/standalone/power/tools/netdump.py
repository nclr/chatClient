#!/usr/bin/env python3
"""Print the power subsystem's connections as KiCad extracted them (kicad/out/power_standalone.net):
pin -> net for the multi-pin parts, and the members of every net.  Source of the tables in
docs/footprints/power.md section 2 (nothing there is copied from the Python model).

    python3 design/standalone/power/tools/netdump.py [REF ...]
"""
import re
import sys
from pathlib import Path

NET = Path(__file__).resolve().parents[1] / 'kicad' / 'out' / 'power_standalone.net'
text = NET.read_text(encoding='utf-8')
nets = {}
for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\n\s*\(net \(code|\Z)', text, re.S):
    nets[m.group(1)] = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)(?: \(pinfunction "([^"]*)"\))?', m.group(2))
want = sys.argv[1:] or ['J401', 'L403', 'Q401', 'D401', 'D402', 'D403', 'C404', 'J402', 'U401', 'U402', 'U403', 'U404']
key = lambda s: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]
for ref in want:
    rows = sorted(((pin, fn or '', name) for name, nodes in nets.items() for r, pin, fn in nodes if r == ref), key=lambda r: key(r[0]))
    print(ref + ': ' + '; '.join(f'{p} {f} -> {n}' for p, f, n in rows))
if not sys.argv[1:]:
    print()
    for name in sorted(nets, key=key):
        print(f'{name}: ' + ' '.join(sorted((f'{r}.{p}' for r, p, _ in nets[name]), key=key)))
