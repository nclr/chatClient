"""kicad-cli DRC with schematic parity, in a staging directory.

Why a staging directory (two facts about KiCad 9.0.9 found while building this):

1. ``kicad-cli pcb drc --schematic-parity`` SEGFAULTS when the schematic contains ``${SHEETNAME}``
   in a net label (the tuner cell sheet uses it for its per-instance net names; back-trace:
   ExpandTextVars inside _eeschema.kiface with no current sheet).  The stage therefore holds a
   mechanically expanded copy of the schematic: every sheet file that contains ``${SHEETNAME}`` is
   written once per instance with the variable replaced by the instance name, and the parent's
   "Sheetfile" properties point at the copies.  Symbol UUIDs and sheet UUIDs are untouched, so
   the parity test compares exactly the same symbol paths and the same net names as the netlist
   exported by ``kicad-cli sch export netlist`` (which does not crash).
2. Parity needs ``<board name>.kicad_sch`` next to the board; standalone and demo boards live
   elsewhere, so they are staged under the project name as well.

Nothing is written into kicad/ except the report.
"""
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter, OrderedDict
from pathlib import Path

from . import rules

PARITY_TYPES = ('missing_footprint', 'extra_footprint', 'duplicate_footprints', 'net_conflict',
                'footprint_symbol_mismatch')


def _expand_sheetname(stage, sch_dir):
    files = {p.name: p.read_text() for p in sorted(sch_dir.glob('*.kicad_sch'))}
    templated = [n for n, t in files.items() if '${SHEETNAME}' in t]
    made = {}
    for child in templated:
        pat = re.compile(r'(\(property "Sheetname" "([^"]+)".*?\(property "Sheetfile" ")'
                         + re.escape(child) + '"', re.S)
        for parent in list(files):
            def sub(m, child=child):
                inst = m.group(2)
                new = f'{Path(child).stem}__{inst}.kicad_sch'
                made[new] = files[child].replace('${SHEETNAME}', inst)
                return m.group(1) + new + '"'
            # a sheet block is short; keep the non-greedy match inside one (sheet ...) block
            files[parent] = _sub_per_sheet(files[parent], pat, sub)
    for n in templated:
        files.pop(n)
    files.update(made)
    for n, t in files.items():
        (stage / n).write_text(t)
    return sorted(made)


def _sub_per_sheet(text, pat, sub):
    out, pos = [], 0
    for m in re.finditer(r'\n\t\(sheet\n', text):
        start = m.start()
        nxt = text.find('\n\t(sheet\n', start + 1)
        end = nxt if nxt >= 0 else len(text)
        out.append(text[pos:start])
        out.append(pat.sub(sub, text[start:end], count=1))
        pos = end
    out.append(text[pos:])
    return ''.join(out)


def stage_board(board_path, stage):
    """Copy board + project + rule file into ``stage`` under the project name, with the expanded
    schematic and library tables that resolve from there."""
    board_path = Path(board_path)
    stage = Path(stage)
    name = rules.PROJECT
    shutil.copy(board_path, stage / f'{name}.kicad_pcb')
    dru = board_path.with_suffix('.kicad_dru')
    if not dru.exists():
        raise FileNotFoundError(f'{dru}: rule file missing (run "new"/"layout" first)')
    shutil.copy(dru, stage / f'{name}.kicad_dru')
    pro = json.loads(board_path.with_suffix('.kicad_pro').read_text())
    main = json.loads((rules.KICAD / f'{name}.kicad_pro').read_text())
    pro['sheets'] = main.get('sheets', [])
    pro.setdefault('meta', {})['filename'] = f'{name}.kicad_pro'
    (stage / f'{name}.kicad_pro').write_text(json.dumps(pro, indent=2, sort_keys=True))
    for tab in ('fp-lib-table', 'sym-lib-table'):
        t = (rules.KICAD / tab).read_text().replace('${KIPRJMOD}/../lib', str(rules.LIB))
        (stage / tab).write_text(t)
    return _expand_sheetname(stage, rules.KICAD)


def run(board_path, out_json=None, parity=True, expect_refs=None, quiet=False):
    """Run kicad-cli DRC (all severities, JSON).  Returns the report dict with three extra keys:
    'parity_ignored' (parity entries dropped because the board is a deliberate subset),
    'summary' and 'ok'."""
    board_path = Path(board_path)
    out_json = Path(out_json) if out_json else board_path.with_name(board_path.stem + '_drc.json')
    with tempfile.TemporaryDirectory(prefix='octopcb_drc_') as tmp:
        stage = Path(tmp)
        stage_board(board_path, stage)
        cmd = ['kicad-cli', 'pcb', 'drc', '--severity-all', '--format', 'json', '--units', 'mm',
               '-o', str(stage / 'drc.json')]
        if parity:
            cmd.append('--schematic-parity')
        cmd.append(str(stage / f'{rules.PROJECT}.kicad_pcb'))
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not (stage / 'drc.json').exists():
            raise RuntimeError(f'kicad-cli pcb drc failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}')
        rep = json.loads((stage / 'drc.json').read_text())
    rep['source'] = board_path.name
    rep.pop('date', None)
    rep.setdefault('schematic_parity', [])
    ignored = []
    if expect_refs is not None:
        keep = []
        expect = set(expect_refs)
        for v in rep['schematic_parity']:
            m = re.match(r'Missing footprint (\S+)', v.get('description', '')) or \
                re.match(r'Missing footprint (\S+)', ' '.join(i.get('description', '') for i in v.get('items', [])))
            ref = None
            for it in v.get('items', []):
                mm_ = re.search(r'Missing footprint (\S+)', it.get('description', ''))
                if mm_:
                    ref = mm_.group(1)
            if m and ref is None:
                ref = m.group(1)
            if v.get('type') == 'missing_footprint' and ref is not None and ref not in expect:
                ignored.append(v)
            else:
                keep.append(v)
        rep['schematic_parity'] = keep
    rep['parity_ignored'] = len(ignored)
    rep['parity_run'] = bool(parity)
    rep['summary'] = summarise(rep, board_path)
    rep['ok'] = rep['summary']['errors'] == 0 and rep['summary']['unconnected'] == 0 and \
        rep['summary']['parity'] == 0
    out_json.write_text(json.dumps(rep, indent=1, sort_keys=True) + '\n')
    if not quiet:
        print_summary(rep, out_json)
    return rep


# ---------------------------------------------------------------------- summary
def _regions(board_path):
    meta = Path(board_path).with_suffix('.layout.json')
    if meta.exists():
        return json.loads(meta.read_text()).get('regions', [])
    return []


def _inside(poly, x, y):
    n, c = len(poly), False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def region_of(regions, x, y):
    for r in regions:                       # first match wins: list blocks before floorplan zones
        if _inside(r['polygon'], x, y):
            return r['name']
    return '(outside any region)'


def _pos(v):
    for it in v.get('items', []):
        p = it.get('pos')
        if p:
            return p['x'], p['y']
    return None


def summarise(rep, board_path=None):
    regions = _regions(board_path) if board_path else []
    by_type, by_region = OrderedDict(), Counter()
    errors = warnings = 0
    for v in rep.get('violations', []):
        key = (v['type'], v['severity'])
        by_type[key] = by_type.get(key, 0) + 1
        if v['severity'] == 'error':
            errors += 1
        elif v['severity'] == 'warning':
            warnings += 1
        p = _pos(v)
        by_region[(region_of(regions, *p) if p else '(no position)', v['severity'])] += 1
    unc_region = Counter()
    for v in rep.get('unconnected_items', []):
        p = _pos(v)
        unc_region[region_of(regions, *p) if p else '(no position)'] += 1
    par = Counter(v['type'] for v in rep.get('schematic_parity', []))
    return {
        'errors': errors, 'warnings': warnings,
        'unconnected': len(rep.get('unconnected_items', [])),
        'parity': len(rep.get('schematic_parity', [])),
        'by_type': [[t, s, n] for (t, s), n in sorted(by_type.items(), key=lambda kv: (-kv[1], kv[0]))],
        'by_region': [[r, s, n] for (r, s), n in sorted(by_region.items())],
        'unconnected_by_region': sorted(unc_region.items()),
        'parity_by_type': sorted(par.items()),
    }


def print_summary(rep, out_json=None):
    s = rep['summary']
    print(f"DRC {rep.get('source', '')}: {s['errors']} error(s), {s['warnings']} warning(s), "
          f"{s['unconnected']} unconnected item(s), {s['parity']} parity difference(s)"
          + (f" ({rep['parity_ignored']} 'missing footprint' entries ignored: parts deliberately "
             f"not on this board)" if rep.get('parity_ignored') else '')
          + ('' if rep.get('parity_run', True) else '  [parity NOT run]'))
    if s['by_type']:
        print('  by violation type:')
        for t, sev, n in s['by_type']:
            print(f'    {n:5d}  {sev:8s} {t}')
    if s['by_region']:
        print('  by region:')
        for r, sev, n in s['by_region']:
            print(f'    {n:5d}  {sev:8s} {r}')
    if s['unconnected_by_region']:
        print('  unconnected by region:')
        for r, n in s['unconnected_by_region']:
            print(f'    {n:5d}  {r}')
    if s['parity_by_type']:
        print('  parity:')
        for t, n in s['parity_by_type']:
            print(f'    {n:5d}  {t}')
    if out_json:
        print(f'  report: {out_json}')
    print('  RESULT:', 'PASS' if rep['ok'] else 'FAIL')


def details(rep, kinds=('error',), limit=40, types=None):
    """Printable lines for violations (for humans reading the console)."""
    lines = []
    for v in rep.get('violations', []):
        if v['severity'] not in kinds or (types and v['type'] not in types):
            continue
        its = '; '.join(f"{i.get('description', '')} @({i['pos']['x']:.3f},{i['pos']['y']:.3f})"
                        for i in v.get('items', []) if i.get('pos'))
        lines.append(f"[{v['severity']}] {v['type']}: {v.get('description', '')} :: {its}")
    for v in rep.get('unconnected_items', []):
        its = '; '.join(f"{i.get('description', '')} @({i['pos']['x']:.3f},{i['pos']['y']:.3f})"
                        for i in v.get('items', []) if i.get('pos'))
        lines.append(f"[unconnected] {v.get('description', '')} :: {its}")
    for v in rep.get('schematic_parity', []):
        its = '; '.join(i.get('description', '') for i in v.get('items', []))
        lines.append(f"[parity] {v['type']}: {v.get('description', '')} :: {its}")
    return lines[:limit] + ([f'... {len(lines) - limit} more'] if len(lines) > limit else [])
