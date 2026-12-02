"""Build steps that run KiCad and cross-check its output against the Python model."""
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .model import natural
from .sexpr import find, find_all, parse
from .symlib import STOCK_FP, STOCK_SYM


def _env():
    env = dict(os.environ)
    env.setdefault('KICAD9_SYMBOL_DIR', str(STOCK_SYM))
    env.setdefault('KICAD9_FOOTPRINT_DIR', str(STOCK_FP))
    return env


def _kicad(*args):
    cmd = ['kicad-cli', *map(str, args)]
    print('$', ' '.join(cmd))
    r = subprocess.run(cmd, env=_env(), capture_output=True, text=True)
    msg = (r.stdout + r.stderr).strip()
    if msg:
        print(msg)
    return r.returncode, msg


def _root(design):
    return design.out_dir / design.root.filename


def _out(design):
    p = design.out_dir / 'out'
    p.mkdir(parents=True, exist_ok=True)
    return p


def erc(design, strict=False):
    """kicad-cli sch erc -> out/<name>_erc.json; returns 1 if there are errors (warnings if strict)."""
    rpt = _out(design) / f'{design.name}_erc.json'
    rc, _ = _kicad('sch', 'erc', '--format', 'json', '--severity-all', '-o', rpt, _root(design))
    if rc != 0 or not rpt.exists():
        print('ERC: kicad-cli failed')
        return 2
    data = json.loads(rpt.read_text())
    counts = {'error': 0, 'warning': 0}
    for sh in data.get('sheets', []):
        for v in sh.get('violations', []):
            sev = v.get('severity', 'error')
            counts[sev] = counts.get(sev, 0) + 1
            items = '; '.join(i.get('description', '') for i in v.get('items', []))
            print(f'  {sev.upper():7s} {sh.get("path", "?")} [{v.get("type")}] {v.get("description")}: {items}')
    print(f'ERC: {counts["error"]} error(s), {counts["warning"]} warning(s)  ({rpt})')
    return 1 if counts['error'] or (strict and counts['warning']) else 0


def netlist(design):
    """kicad-cli sch export netlist -> out/<name>.net"""
    out = _out(design) / f'{design.name}.net'
    rc, _ = _kicad('sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', out, _root(design))
    if rc != 0 or not out.exists():
        return 2
    # KiCad writes the absolute path of the schematic into the header: keep machine paths out of the outputs
    text = out.read_text(encoding='utf-8')
    fixed = re.sub(r'\(source "[^"]*[/\\]([^"/\\]+\.kicad_sch)"\)', r'(source "\1")', text, count=1)
    if fixed != text:
        out.write_text(fixed, encoding='utf-8')
    return 0


def pdf(design):
    """kicad-cli sch export pdf -> out/<name>_schematic.pdf (all pages)"""
    out = _out(design) / f'{design.name}_schematic.pdf'
    rc, _ = _kicad('sch', 'export', 'pdf', '-o', out, _root(design))
    return 0 if rc == 0 and out.exists() else 2


def read_netlist(path):
    """-> (components {ref: dict}, nets {name: set((ref, pin))}) from a KiCad s-expr netlist."""
    tree = parse(Path(path).read_text(encoding='utf-8'))
    comps = {}
    for c in find_all(find(tree, 'components'), 'comp'):
        fields = {}
        for f in find_all(find(c, 'fields') or [], 'field'):
            fields[find(f, 'name')[1]] = f[2] if len(f) > 2 else ''
        props = {find(p, 'name')[1] for p in find_all(c, 'property')}
        comps[find(c, 'ref')[1]] = {
            'value': find(c, 'value')[1], 'footprint': (find(c, 'footprint') or [0, ''])[1],
            'fields': fields, 'dnp': 'dnp' in props,
            'sheet': find(find(c, 'sheetpath'), 'names')[1]}
    nets = {}
    for n in find_all(find(tree, 'nets'), 'net'):
        nets[find(n, 'name')[1]] = {(find(nd, 'ref')[1], find(nd, 'pin')[1]) for nd in find_all(n, 'node')}
    return comps, nets


def parity(design, flat):
    """Compare the model's flattened netlist with the netlist KiCad exported (run 'netlist' first)."""
    path = _out(design) / f'{design.name}.net'
    if not path.exists():
        print(f'parity: {path} missing - run the "netlist" target first')
        return 2
    comps, knets = read_netlist(path)
    errs = []
    # components and their fields
    for ref in sorted(set(flat.comps) - set(comps), key=natural):
        errs.append(f'component {ref} is in the model but not in the KiCad netlist')
    for ref in sorted(set(comps) - set(flat.comps), key=natural):
        errs.append(f'component {ref} is in the KiCad netlist but not in the model')
    for ref, (p, inst) in flat.comps.items():
        k = comps.get(ref)
        if not k:
            continue
        want = {'value': p.value, 'footprint': p.footprint, 'dnp': p.dnp, 'sheet': '/' + ''.join(n + '/' for n in inst.names)}
        for key, val in want.items():
            if k[key] != val:
                errs.append(f'{ref}: {key} is {k[key]!r} in KiCad, model says {val!r}')
        for key, val in p.fields.items():
            if k['fields'].get(key, '') != val:
                errs.append(f'{ref}: field {key} is {k["fields"].get(key)!r} in KiCad, model says {val!r}')
    # connectivity, pin by pin
    pin2net = {pin: name for name, pins in knets.items() for pin in pins}
    seen = set()
    npins = 0
    for name in sorted(flat.nets, key=natural):
        pins = flat.nets[name]
        npins += len(pins)
        seen |= pins
        missing = sorted(p for p in pins if p not in pin2net)
        if missing:
            errs.append(f'net {name}: pins absent from the KiCad netlist: {_fmt(missing)}')
        where = {}
        for p in pins:
            if p in pin2net:
                where.setdefault(pin2net[p], set()).add(p)
        if len(where) > 1 or (where and name not in where):
            for kname, kp in sorted(where.items()):
                if kname != name:
                    errs.append(f'net {name}: {_fmt(sorted(kp))} ended up on KiCad net "{kname}" '
                                f'(label not attached, or net renamed)')
        extra = knets.get(name, set()) - pins
        if extra:
            errs.append(f'net {name}: KiCad net has extra pins {_fmt(sorted(extra))}')
    for p in sorted(flat.nc):
        seen.add(p)
        kname = pin2net.get(p)
        if kname is None:
            errs.append(f'no-connect pin {p[0]}.{p[1]} is absent from the KiCad netlist')
        elif len(knets[kname]) != 1 or not kname.startswith('unconnected-'):
            errs.append(f'no-connect pin {p[0]}.{p[1]} is on KiCad net "{kname}" with {len(knets[kname])} pins')
    for p in sorted(set(pin2net) - seen):
        errs.append(f'KiCad pin {p[0]}.{p[1]} (net "{pin2net[p]}") is not in the model')
    for name in sorted(set(knets) - set(flat.nets)):
        if not (name.startswith('unconnected-') and len(knets[name]) == 1):
            errs.append(f'KiCad net "{name}" does not exist in the model')
    for e in errs:
        print('  PARITY', e)
    print(f'parity: {len(flat.comps)} components, {len(flat.nets)} nets, {npins} connected pins, '
          f'{len(flat.nc)} no-connects compared: {"FAIL, %d difference(s)" % len(errs) if errs else "PASS"}')
    return 1 if errs else 0


def _fmt(pins):
    return ', '.join(f'{r}.{p}' for r, p in pins)


def fpcheck(design, flat):
    """Every footprint resolves to a real .kicad_mod and its pads cover the symbol's pin numbers."""
    errs, warns, seen = [], [], {}
    for ref in sorted(flat.comps, key=natural):
        p, _ = flat.comps[ref]
        seen.setdefault((p.sym.lib_id, p.footprint), []).append((ref, p))
    for (sym_id, fp), users in sorted(seen.items()):
        refs = ','.join(r for r, _ in users[:4]) + ('...' if len(users) > 4 else '')
        if not fp:
            errs.append(f'{refs}: no footprint assigned (symbol {sym_id})')
            continue
        path = design.libs.fp_file(fp)
        if path is None:
            errs.append(f'{refs}: footprint "{fp}" not found in {design.lib_dir} or {STOCK_FP}')
            continue
        pads = _pads(path, design.libs, fp)
        part = users[0][1]
        pins = dict(part.flat_pins())
        missing = sorted(set(pins) - pads, key=natural)
        if missing:
            errs.append(f'{refs}: symbol {sym_id} pin(s) {",".join(missing)} have no pad in {fp} '
                        f'(pads: {",".join(sorted(pads, key=natural))})')
        unused = sorted(pads - set(pins), key=natural)
        if unused:
            warns.append(f'{refs}: pad(s) {",".join(unused)} of {fp} have no pin in symbol {sym_id} '
                         f'(they will be unconnected copper)')
    dup = _duplicate_footprints(design, errs)
    for w in warns:
        print('  FPCHECK warning:', w)
    for e in errs:
        print('  FPCHECK ERROR:', e)
    print(f'fpcheck: {len(seen)} symbol/footprint pair(s) over {len(flat.comps)} components: '
          f'{len(errs)} error(s), {len(warns)} warning(s)'
          + (f'; {dup} footprint name(s) exist in two project libraries with identical copper, mask and paste'
             if dup else ''))
    return 1 if errs else 0


def _fp_signature(path):
    """Everything of a footprint that reaches the fabrication data: pads (number, type, shape, position,
    size, drill, layers, mask / paste margins) and graphics on copper, mask and paste layers."""
    import pcbnew
    f = pcbnew.FootprintLoad(str(path.parent), path.stem)
    fab = [pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.F_Mask, pcbnew.B_Mask, pcbnew.F_Paste, pcbnew.B_Paste]
    sig = []
    for pad in f.Pads():
        layers = tuple(sorted(pad.GetLayerSet().Seq()))
        poly = pad.GetEffectivePolygon(pcbnew.F_Cu if pcbnew.F_Cu in layers else layers[0], pcbnew.ERROR_INSIDE)
        sig.append(('pad', pad.GetNumber(), pad.GetAttribute(), pad.GetShape(pcbnew.F_Cu),
                    pad.GetPosition().x, pad.GetPosition().y, pad.GetSize(pcbnew.F_Cu).x, pad.GetSize(pcbnew.F_Cu).y,
                    round(pad.GetOrientationDegrees(), 3), pad.GetDrillSize().x, pad.GetDrillSize().y, layers,
                    pad.GetLocalSolderMaskMargin(), pad.GetLocalSolderPasteMargin(),
                    pad.GetLocalSolderPasteMarginRatio(), round(poly.Area())))
    for g in f.GraphicalItems():
        if g.GetLayer() in fab and hasattr(g, 'GetShape'):
            bb = g.GetBoundingBox()
            sig.append(('gfx', g.GetLayer(), g.GetShape(), bb.GetX(), bb.GetY(), bb.GetWidth(), bb.GetHeight(),
                        g.GetWidth(), bool(g.IsFilled()) if hasattr(g, 'IsFilled') else None))
    for z in f.Zones():
        bb = z.GetBoundingBox()
        sig.append(('zone', tuple(sorted(z.GetLayerSet().Seq())), bb.GetX(), bb.GetY(), bb.GetWidth(),
                    bb.GetHeight(), z.GetIsRuleArea()))
    return sorted(sig, key=repr)


def _duplicate_footprints(design, errs):
    """A footprint name that exists in two project libraries (two authors drew the same land pattern) must be
    the same footprint in both, because the BOM merges parts by footprint name.  Returns the number of such
    names; differences are appended to ``errs``."""
    by_name = {}
    for f in sorted(design.lib_dir.glob('*.pretty/*.kicad_mod')):
        by_name.setdefault(f.stem, []).append(f)
    n = 0
    for name, files in sorted(by_name.items()):
        if len(files) < 2:
            continue
        n += 1
        try:
            sigs = [_fp_signature(f) for f in files]
        except Exception as e:                                # pragma: no cover
            errs.append(f'footprint {name}: cannot compare the copies in '
                        f'{", ".join(f.parent.stem for f in files)}: {e}')
            continue
        for f, sig in zip(files[1:], sigs[1:]):
            if sig != sigs[0]:
                diff = sorted(set(map(repr, sig)) ^ set(map(repr, sigs[0])))
                errs.append(f'footprint {name} differs between {files[0].parent.stem} and {f.parent.stem} '
                            f'({len(diff)} differing item(s), first: {diff[0][:160]})')
    return n


def _pads(path, libs, fp):
    """Pad numbers through KiCad's own footprint parser (pcbnew); regex fallback."""
    try:
        import pcbnew
        f = pcbnew.FootprintLoad(str(path.parent), path.stem)
        if f is not None:
            return {pad.GetNumber() for pad in f.Pads() if pad.GetNumber()}
    except Exception as e:                                    # pragma: no cover
        print(f'  (pcbnew unavailable for {fp}: {e}; using text scan)', file=sys.stderr)
    return libs.fp_pads(fp)


def bom(design, flat):
    """JLCPCB BOM: out/<name>_bom.csv (fitted parts) and out/<name>_dnp.csv (not fitted)."""
    groups, dnp, missing, by_lcsc, by_mpn, by_value = {}, [], [], {}, {}, {}
    for ref in sorted(flat.comps, key=natural):
        p, _ = flat.comps[ref]
        fp = p.footprint.split(':')[-1]
        if not p.bom:                       # catalogue "bom": false -> never ordered or placed
            continue
        if p.dnp:
            dnp.append((ref, p.value, fp, p.lcsc, p.mpn))
            continue
        if not p.lcsc:
            missing.append(ref)
        else:
            by_lcsc.setdefault(p.lcsc, {}).setdefault((p.value, fp), []).append(ref)
            by_mpn.setdefault(p.lcsc, {}).setdefault(p.mpn, []).append(ref)
            by_value.setdefault((p.value, fp), {}).setdefault(p.lcsc, []).append(ref)
        groups.setdefault((p.value, fp, p.lcsc), []).append(ref)
    out = _out(design)
    with open(out / f'{design.name}_bom.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'JLCPCB Part #'])
        for (value, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: natural(kv[1][0])):
            w.writerow([value, ','.join(refs), fp, lcsc])
    with open(out / f'{design.name}_dnp.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Comment', 'Footprint', 'JLCPCB Part #', 'MPN'])
        w.writerows(dnp)
    fitted = sum(len(r) for r in groups.values())
    print(f'bom: {fitted} fitted parts in {len(groups)} lines -> {out / (design.name + "_bom.csv")}; '
          f'{len(dnp)} DNP -> {out / (design.name + "_dnp.csv")}')
    rc = 0
    if missing:
        print(f'  BOM ERROR: fitted parts without an LCSC C-number: {", ".join(missing)}')
        rc = 1
    for lcsc, variants in sorted(by_lcsc.items()):
        if len(variants) > 1:           # one orderable part cannot be two different things
            desc = '; '.join(f'{v}/{fp}: {",".join(r[:3])}' for (v, fp), r in variants.items())
            print(f'  BOM ERROR: {lcsc} is used with different value/footprint ({desc}) - '
                  f'a value override needs its own catalogue entry and C-number')
            rc = 1
    for lcsc, mpns in sorted(by_mpn.items()):
        if len(mpns) > 1:               # two catalogue entries describe one C-number differently
            desc = '; '.join(f'"{m}": {",".join(r[:3])}' for m, r in mpns.items())
            print(f'  BOM ERROR: {lcsc} carries different MPN fields ({desc})')
            rc = 1
    for (value, fp), parts in sorted(by_value.items()):
        if len(parts) > 1:              # the same generic part ordered under two C-numbers: one line too many
            desc = '; '.join(f'{c}: {",".join(r[:3])}' for c, r in parts.items())
            print(f'  BOM warning: value "{value}" on {fp} is ordered under {len(parts)} C-numbers ({desc})')
    return rc
