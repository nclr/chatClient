"""Build CLI of the PCB layout-as-code toolkit.  Run from design/pcb:

    python3 -m octopcb.build TARGET [TARGET ...] [options]

    new          kicad/octotuner.kicad_pcb from the netlist: outline, every part parked off-board
    layout       regenerate the board from scratch and run design/pcb/layout.py
    fill         pour all zones
    drc          kicad-cli pcb drc --schematic-parity --severity-all --all-track-errors (JSON), summary, exit code
    render       PNG per layer + composites (+ 3D top view) into kicad/out/render/
    stats        track length per class, vias, RF / USB widths, layer-changing nets, Power neck-downs per pad
    netclasses   resolved net class of every net (as KiCad resolved it) and the pattern check
    floorplan    print the zones table, cell transforms and ports of ARCHITECTURE section 7
    dru          show the rule file's deviations (rulings L1-L4) from the verbatim text of spec 05 section 3.3
    all          layout fill drc stats render
    skeleton     all, with octopcb/skeleton.py as the layout: outline, holes, fiducials, planes, no blocks
    standalone BLOCK   private board with one block: design/pcb/standalone/<block>/ (build, fill,
                 drc, stats, render).  --instance N picks one of the block's instances (default 0)
    demo         the proof of design/pcb/demo/ (two instances, USB pair, RF line, negative test)
    determinism  build the selected layout twice and compare the board files byte for byte

Options: --board PATH (act on another board), --layout FILE (another layout module),
         --zoom x0,y0,x1,y1 (render a box in board mm), --no-route (blocks: skip the router),
         --details N (print up to N DRC items), --no-parity
Exit code: 0 only if every requested step passed (drc: no error, no unconnected item that is not
on the layout's ALLOW_UNCONNECTED list, no parity difference).
"""
import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

from . import blocks as blockmod
from . import drc, floorplan, geom, render, rules, stats
from .pcb import Board

PCB_DIR = Path(__file__).resolve().parents[1]                 # design/pcb
FULL_BOARD = rules.KICAD / f'{rules.PROJECT}.kicad_pcb'
OUT = rules.KICAD / 'out'
VOLATILE = ('seconds', 'time', 'cached')                      # report keys that differ run to run


# ---------------------------------------------------------------------- layout modules
def load_layout(path):
    path = Path(path)
    if str(PCB_DIR) not in sys.path:
        sys.path.insert(0, str(PCB_DIR))
    spec = importlib.util.spec_from_file_location(f'octopcb_layout_{path.stem}_{abs(hash(str(path)))}', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, 'build'):
        raise AttributeError(f'{path}: a layout module needs build(board)')
    return mod


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items() if k not in VOLATILE}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float):
        return round(o, 6)
    if isinstance(o, (str, int, bool)) or o is None:
        return o
    return repr(o)


def meta_path(board_path):
    return Path(board_path).with_suffix('.layout.json')


def read_meta(board_path):
    p = meta_path(board_path)
    return json.loads(p.read_text()) if p.exists() else {}


def finish(board, refs=None, allow_unconnected=(), extra=None, verbose=True):
    """Region checks of every block, the .layout.json side file (regions for the DRC summary,
    ports, reports), save.  Returns the list of region problems."""
    problems = []
    for blk in board.blocks:
        if blk.region:
            problems += blk.check_region()
    escapes = board.add_escape_areas()                # ruling L3: rule areas ESCAPE_<ref> = IC courtyards
    board.b.BuildConnectivity()                       # KiCad re-nets copper here (as on every save)
    net_problems = []
    for blk in board.blocks:
        net_problems += blk.check_nets()
    problems += net_problems
    regs = [{'name': blk.name, 'polygon': blk.region_board()} for blk in board.blocks
            if blk.region and blk.name not in ('planes', 'mech')]
    meta = {
        'board': board.path.name,
        'regions': regs + floorplan.regions(),
        'ports': [p for blk in board.blocks for p in blk.board_ports()],
        'blocks': [{'name': blk.name, 'origin': [blk.tf.ox, blk.tf.oy], 'rot': blk.tf.rot, 'parts': len(blk.refs),
                    'items': _count(blk)} for blk in board.blocks],
        'refs_on_board': sorted(board.fps) if refs is not None else None,
        'allow_unconnected': sorted(allow_unconnected),
        'unplaced': board.unplaced(),
        'escape_areas': escapes,
        'region_check': [p for p in problems if p not in net_problems],
        'net_check': net_problems,
        'reports': _clean([r for blk in board.blocks for r in blk.reports]),
        'log': list(board.log),
    }
    if extra:
        meta.update(_clean(extra))
    board.save()
    meta_path(board.path).write_text(json.dumps(meta, indent=1, sort_keys=True) + '\n')
    if verbose:
        print(f'  blocks: ' + ', '.join(f"{b['name']} ({b['parts']} parts)" for b in meta['blocks']))
        print(f"  placed {len(board.placed)} of {len(board.fps)} footprints, {len(meta['unplaced'])} still parked")
        print(f"  pin-escape zones (IC courtyard + 1.0 mm, rulings L3 / B1): {', '.join(escapes) or 'none'}")
        for line in board.log:
            print(f'  note: {line}')
        print(f"  region check: {'PASS' if len(problems) == len(net_problems) else 'FAIL'}")
        print(f"  net check (copper re-netted by KiCad): {'PASS' if not net_problems else 'FAIL'}")
        for p in problems:
            print(f'    {p}')
        print(f'  wrote {board.path}')
    return problems


def _count(blk):
    c = {}
    for kind, _ in blk.items:
        c[kind] = c.get(kind, 0) + 1
    return c


def router_summary(board):
    for blk in board.blocks:
        for r in blk.reports:
            if r.get('kind') == 'router':
                print(f"  router [{blk.name}]: {r['routed']} net(s) routed, {r['failed']} not complete, "
                      f"{r['length']} mm, {r['vias']} via(s), {r.get('seconds', '?')} s"
                      + (' (cached solution)' if r.get('cached') else ''))
                for n, nr in sorted(r['nets'].items()):
                    if nr['status'] != 'routed':
                        print(f"    {n}: {nr['status']}: " + '; '.join(nr['failed'][:3]))
                    for note in nr.get('notes', []):
                        print(f'    {n}: note: {note}')
            elif r.get('kind') == 'twist':
                print(f"  twist [{blk.name}] {r['net_p']}/{r['net_n']} at {tuple(r['at'])}: lines {r['len_p']} / "
                      f"{r['len_n']} mm inside the twist, L4 {r['l4_p']} / {r['l4_n']} mm, 2 vias per line, "
                      f"L3 GND island: {'yes' if r['island'] else 'NO'}, {'OK' if r['ok'] else 'CHECK'}")
            elif r.get('kind') == 'diffpair':
                print(f"  diff pair [{blk.name}] {r['net_p']}/{r['net_n']}: P {r['length_p']} mm, N {r['length_n']} mm, "
                      f"skew {r['skew']} mm, neck {r['neck_length']} mm, {'OK' if r['ok'] else 'CHECK'}")


# ---------------------------------------------------------------------- steps
def do_new(board_path):
    t = time.time()
    board = Board.create(board_path, seed='new')
    floorplan.outline(board)
    board.save()
    meta_path(board_path).write_text(json.dumps({'board': Path(board_path).name, 'regions': floorplan.regions(),
                                                 'unplaced': board.unplaced()}, indent=1, sort_keys=True) + '\n')
    nl = board.netlist
    print(f'new: {len(board.fps)} footprints from {rules.NETLIST.name} '
          f'({sum(c.dnp for c in nl.comps.values())} DNP, {sum(c.exclude_from_bom for c in nl.comps.values())} not in BOM), '
          f'{len(nl.named_nets())} named nets, parked below the outline; {time.time() - t:.1f} s')
    print(f'  wrote {board_path}, {Path(board_path).with_suffix(".kicad_pro").name}, '
          f'{Path(board_path).with_suffix(".kicad_dru").name}')
    return True


def do_layout(board_path, layout_file, no_route=False, verbose=True):
    t = time.time()
    mod = load_layout(layout_file)
    refs = list(mod.refs()) if hasattr(mod, 'refs') else None
    board = Board.create(board_path, refs=refs, park=refs is None, seed='layout')
    kw = {'route': False} if no_route else {}
    extra = mod.build(board, **kw)
    allow = list(getattr(mod, 'ALLOW_UNCONNECTED', []))
    if hasattr(mod, 'allow_unconnected'):
        allow = list(mod.allow_unconnected())
    if verbose:
        print(f'layout: {Path(layout_file).name} -> {Path(board_path).name}')
        router_summary(board)
    problems = finish(board, refs=refs, allow_unconnected=allow, extra={'layout_result': extra} if extra else None,
                      verbose=verbose)
    if verbose:
        print(f'  {time.time() - t:.1f} s')
    return not problems


def do_fill(board_path):
    t = time.time()
    board = Board.load(board_path, seed='fill')
    n = len([z for z in board.b.Zones() if not z.GetIsRuleArea()])
    ok = board.fill()
    board.save()
    print(f'fill: {n} zone(s) poured in {time.time() - t:.1f} s' + ('' if ok else '  (filler reported a problem)'))
    return bool(ok)


def do_drc(board_path, out_json=None, parity=True, details=0):
    meta = read_meta(board_path)
    rep = drc.run(board_path, out_json=out_json, parity=parity, expect_refs=meta.get('refs_on_board'),
                  allow_unconnected=meta.get('allow_unconnected') or ())
    if details:
        for line in drc.details(rep, kinds=('error', 'warning'), limit=details):
            print('   ', line[:400])
    return rep['ok']


def do_stats(board_path, out_txt=None):
    board = Board.load(board_path, seed='stats')
    st = stats.collect(board)
    txt = stats.text(st)
    print('stats:')
    print('  ' + txt.replace('\n', '\n  '))
    out_txt = Path(out_txt) if out_txt else Path(board_path).with_name(Path(board_path).stem + '_stats.txt')
    out_txt.write_text(txt + '\n')
    out_txt.with_suffix('.json').write_text(json.dumps(st, indent=1, sort_keys=True) + '\n')
    return not st['problems']


def do_render(board_path, outdir, zooms=None, three_d=True):
    t = time.time()
    files = render.render(board_path, outdir, three_d=three_d)
    for tag, box in (zooms or {}).items():
        files += render.render(board_path, outdir, box=box, tag=tag)
    print(f'render: {len(files)} image(s) in {outdir} ({time.time() - t:.1f} s)')
    for f in files:
        print(f'  {f}')
    return True


def do_netclasses(board_path, out_txt=None):
    """Resolved class of every net, as KiCad resolved it on the loaded board."""
    board = Board.load(board_path, seed='nc')
    pats = rules.netclass_patterns()
    rows, bad = [], []
    names = [str(n) for n in board.b.GetNetsByName().keys() if str(n)]
    for n in sorted(names):
        got = str(board.b.FindNet(n).GetNetClassName())
        want = rules.expected_class(n, pats)
        hits = [p['pattern'] for p in pats if rules._match(p['pattern'], n)]
        rows.append((n, got, ', '.join(hits)))
        if got != want or ',' in got:
            bad.append(f'{n}: KiCad resolved "{got}", patterns say "{want}"')
    # every named netlist net must be on the board (full board) and the S10 / S20 nets in their class
    expect = {'RF75': ['/RF/RF_ANT'] + [f'RF_T{k}' for k in range(1, 9)] + [f'RF_A_T{k}' for k in range(1, 9)] +
              [f'RF_B_T{k}' for k in range(1, 9)] + [f'TUN_RFIN_T{k}' for k in range(1, 9)],
              'RF50': ['/RF/LNA_OUT', '/RF/RF_LINK50', '/RF/LPF_1', '/RF/LPF_2', '/RF/RF_STAR'],
              'USB90': [f'USB_T{k}_{s}' for k in range(1, 9) for s in 'PN'] +
              [f'/USB/{p}_{s}' for p in ('HUBA', 'HUBB', 'USB_CONN', 'USB_UP') for s in 'PN'],
              'Power': ['VMID', 'VIN_JACK', 'VIN_PROT', '+3V3', '+5V_RF', '/Power/B1_SW', '/Power/RF5V/B2_SW',
                        '/Power/RF5V/+5V5_PRE', '/Power/RF5V/+5V5_F'] + [f'SW_LX_T{k}' for k in range(1, 9)] +
              [f'+1V2_T{k}' for k in range(1, 9)] + [f'+3V3_T{k}' for k in range(1, 9)],
              'Default': ['GND', 'VBUS_UP'] + [f'PWR_EN_{k}' for k in range(1, 9)]}
    got = dict((n, c) for n, c, _ in rows)
    for cls, nets in expect.items():
        for n in nets:
            if n in got and got[n] != cls:
                bad.append(f'{n}: expected class {cls} (ARCHITECTURE S10/S20, spec 05 3.2), KiCad resolved "{got[n]}"')
            if n not in got and board.netlist.nets.get(n) and len(board.fps) == len(board.netlist.comps):
                bad.append(f'{n}: net of the netlist is not on the board')
    lines = [f'{"net":34s} {"class":8s} matching pattern(s)']
    lines += [f'{n:34s} {c:8s} {h}' for n, c, h in rows]
    count = {}
    for _, c, _ in rows:
        count[c] = count.get(c, 0) + 1
    lines.append('')
    lines.append('nets per class: ' + ', '.join(f'{c}: {n}' for c, n in sorted(count.items())) +
                 f'  (total {len(rows)}, of which {sum(1 for n, _, _ in rows if n.startswith("unconnected-"))} '
                 f'single-pin "unconnected-" nets)')
    lines.append('patterns: ' + '; '.join(f"{p['netclass']}={p['pattern']}" for p in pats))
    lines.append('RESULT: ' + ('PASS' if not bad else 'FAIL'))
    lines += bad
    out_txt = Path(out_txt) if out_txt else Path(board_path).with_name(Path(board_path).stem + '_netclasses.txt')
    out_txt.write_text('\n'.join(lines) + '\n')
    print('netclasses (resolved by KiCad from the project patterns):')
    for n, c, h in rows:
        if c != 'Default':
            print(f'  {n:34s} {c:8s} {h}')
    print(f"  ... {count.get('Default', 0)} nets in class Default (full table: {out_txt})")
    print('  ' + lines[-3 - len(bad)])
    print('  RESULT: ' + ('PASS' if not bad else 'FAIL'))
    for b_ in bad:
        print(f'    {b_}')
    return not bad


def do_dru(board_path):
    """Compare the rule file next to the board with the verbatim text of spec 05 section 3.3."""
    import difflib
    dru = Path(board_path).with_suffix('.kicad_dru')
    verb = rules.dru_verbatim()
    want = rules.dru_text()
    have = dru.read_text() if dru.exists() else None
    print(f'dru: spec 05 section 3.3 has {len(verb.splitlines())} lines, {verb.count("(rule ")} rules; the rule file has '
          f'{want.count("(rule ")} rules: {len(rules.DRU_PATCHES)} changed line(s) / rule(s) and {len(rules.DRU_ADDITIONS)} '
          f'added rule(s), every one a ruling of ARCHITECTURE sections 10 and 11:')
    for line in difflib.unified_diff(verb.splitlines(), want.splitlines(), 'spec 05 section 3.3', dru.name, lineterm='', n=0):
        print('   ', line)
    for old_, new_, why in rules.DRU_PATCHES:
        print(f'    changed: {why}')
    for rule, why in rules.DRU_ADDITIONS:
        print(f'    added: {rule.splitlines()[0]}: {why}')
    ok = have == want
    print(f'  {dru}: ' + ('identical to spec text + listed deviations' if ok else 'MISSING or DIFFERENT - run "new" or "layout"'))
    return ok


def do_floorplan():
    print(floorplan.table())
    print('cell transforms (ARCHITECTURE 7.2):')
    for k in range(1, 9):
        o, r = floorplan.cell_transform(k)
        print(f'  cell {k}: origin {o}, rotation {r}')
    print('ports (board mm):')
    for p in floorplan.all_cell_ports() + [dict(floorplan.LINK50_PORT, block='rf')]:
        print(f"  {p['block']:6s} {p['name']:9s} {p['net']:14s} ({p['x']:7.2f}, {p['y']:6.2f}) {p['layer']} {p['dir']}")
    print('mounting holes:', floorplan.MOUNTING_HOLES)
    print('fiducials:', floorplan.FIDUCIALS)
    return True


# ---------------------------------------------------------------------- standalone
def standalone_layout(mod, inst, margin=3.0):
    """A layout (refs, build) with one block instance, its region and the planes under it."""
    tf = geom.Transform(inst.get('origin', (0.0, 0.0)), inst.get('rot', 0))
    bb = geom.bbox(tf.pts(mod.REGION))
    box = (max(0.0, bb[0] - margin), max(0.0, bb[1] - margin),
           min(floorplan.BOARD_W, bb[2] + margin), min(floorplan.BOARD_H, bb[3] + margin))
    refs = blockmod.board_refs(mod, inst)

    def build(board, **kw):
        floorplan.outline(board, box[0], box[1], box[2], box[3], radius=1.0)
        floorplan.planes(board, box=box)
        blk, res = blockmod.run(board, mod, inst, **kw)
        return res
    nm = inst.get('netmap')
    allow = [n if nm is None else (nm(n) if callable(nm) else nm.get(n, n)) for n in getattr(mod, 'ALLOW_UNCONNECTED', [])]
    return refs, build, allow, box


def do_standalone(name, instance=0, no_route=False, details=20, parity=True):
    mod = blockmod.load(name)
    insts = blockmod.instances(mod)
    inst = insts[instance] if isinstance(instance, int) else next(i for i in insts if i['name'] == instance)
    refs, build, allow, box = standalone_layout(mod, inst)
    d = PCB_DIR / 'standalone' / name
    path = d / f'{name}.kicad_pcb'
    t = time.time()
    board = Board.create(path, refs=refs, park=False, seed=f'standalone:{name}')
    res = build(board, **({'route': False} if no_route else {}))
    print(f"standalone {name} (instance {inst.get('name', name)}): {len(refs)} parts, box {box}")
    router_summary(board)
    ok = not finish(board, refs=refs, allow_unconnected=allow, extra={'layout_result': res} if res else None)
    print(f'  {time.time() - t:.1f} s')
    ok &= do_fill(path)
    ok &= do_drc(path, parity=parity, details=details)
    ok &= do_stats(path)
    do_render(path, d / 'render', three_d=False)
    return ok


# ---------------------------------------------------------------------- determinism
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def do_determinism(board_path, layout_file, fill=True):
    """Build twice (same file name, two scratch directories, two fresh processes) and compare the
    board files and the layout.json files byte for byte."""
    import shutil
    import subprocess
    out = []
    for i in (1, 2):
        d = Path(board_path).parent / f'.determinism{i}'
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        p = d / Path(board_path).name
        # a fresh interpreter per build, as in normal use (a second build inside one process
        # draws other UUIDs: pcbnew keeps library state between boards)
        cmd = [sys.executable, '-m', 'octopcb.build', '--board', str(p), '--layout', str(layout_file), 'layout']
        r = subprocess.run(cmd + (['fill'] if fill else []), cwd=str(PCB_DIR), capture_output=True, text=True)
        if not p.exists():
            print(r.stdout[-2000:], r.stderr[-2000:])
            return False
        out.append((d, sha(p), sha(meta_path(p)), p.stat().st_size))
    same = out[0][1] == out[1][1] and out[0][2] == out[1][2]
    print(f'determinism ({Path(board_path).name}, {out[0][3]} bytes, zones filled: {fill}): '
          f'run 1 sha256 {out[0][1][:16]}..., run 2 sha256 {out[1][1][:16]}...  ->  '
          + ('IDENTICAL board files' if out[0][1] == out[1][1] else 'DIFFERENT board files')
          + ('' if out[0][2] == out[1][2] else '; layout.json differs'))
    if same:
        for d, _, _, _ in out:
            shutil.rmtree(d)
    else:
        print(f'  kept for inspection: {out[0][0]} and {out[1][0]}')
    return same


# ---------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(prog='python3 -m octopcb.build', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('targets', nargs='+')
    ap.add_argument('--board')
    ap.add_argument('--layout')
    ap.add_argument('--instance', default='0')
    ap.add_argument('--zoom', action='append', default=[])
    ap.add_argument('--no-route', action='store_true')
    ap.add_argument('--no-parity', action='store_true')
    ap.add_argument('--details', type=int, default=0)
    a = ap.parse_args(argv)
    board = Path(a.board).resolve() if a.board else FULL_BOARD
    layout_file = Path(a.layout).resolve() if a.layout else PCB_DIR / 'layout.py'
    is_full = board == FULL_BOARD
    out_dir = OUT if is_full else board.parent
    stem = f'{rules.PROJECT}_pcb' if is_full else board.stem
    targets = list(a.targets)
    if targets == ['skeleton']:                       # the board without block modules (octopcb/skeleton.py)
        layout_file = Path(__file__).resolve().with_name('skeleton.py')
        targets = ['all']
    if targets == ['all']:
        targets = ['layout', 'fill', 'drc', 'stats', 'render']
    ok = True
    i = 0
    while i < len(targets):
        t = targets[i]
        i += 1
        if t == 'new':
            ok &= do_new(board)
        elif t == 'layout':
            ok &= do_layout(board, layout_file, no_route=a.no_route)
        elif t == 'fill':
            ok &= do_fill(board)
        elif t == 'drc':
            ok &= do_drc(board, out_json=out_dir / f'{stem}_drc.json', parity=not a.no_parity, details=a.details)
        elif t == 'stats':
            ok &= do_stats(board, out_txt=out_dir / f'{stem}_stats.txt')
        elif t == 'render':
            zooms = {}
            for n, z in enumerate(a.zoom):
                zooms[f'zoom{n + 1}'] = tuple(float(v) for v in z.split(','))
            lm = load_layout(layout_file) if layout_file.exists() else None
            if not a.zoom and lm is not None and hasattr(lm, 'ZOOMS') and (a.layout or is_full):
                zooms = dict(lm.ZOOMS)
            ok &= do_render(board, out_dir / 'render', zooms=zooms)
        elif t == 'netclasses':
            ok &= do_netclasses(board, out_txt=out_dir / f'{stem}_netclasses.txt')
        elif t == 'floorplan':
            ok &= do_floorplan()
        elif t == 'dru':
            ok &= do_dru(board)
        elif t == 'standalone':
            if i >= len(targets):
                ap.error('standalone needs a block name')
            name = targets[i]
            i += 1
            inst = int(a.instance) if a.instance.isdigit() else a.instance
            ok &= do_standalone(name, instance=inst, no_route=a.no_route, details=a.details or 20,
                                parity=not a.no_parity)
        elif t == 'demo':
            from demo import run_demo
            ok &= run_demo.main(details=a.details or 20)
        elif t == 'determinism':
            ok &= do_determinism(board, layout_file)
        else:
            ap.error(f'unknown target "{t}"')
    print('BUILD', 'OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if str(PCB_DIR) not in sys.path:
        sys.path.insert(0, str(PCB_DIR))
    sys.exit(main())
