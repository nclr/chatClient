#!/usr/bin/env python3
"""Whole-BOM verification against the live JLCPCB assembly catalogue.

    cd design && python3 tools/bom_verify.py            # query every C-number, write the report
    cd design && python3 tools/bom_verify.py --offline  # rebuild the report from the cached answers

Inputs   ../kicad/out/octotuner.net        the netlist KiCad exported (Value, Footprint, LCSC, MPN, DNP per symbol)
         ../kicad/out/octotuner_bom.csv    the JLCPCB BOM written by "octo.build bom" (cross-checked line by line)
Outputs  ../kicad/out/octotuner_jlc.json   the catalogue answers used (trimmed; query time inside)
         ../docs/BOM_VERIFICATION.md       the report

For every distinct C-number one query is made through tools/jlc.py (the project's catalogue tool) and the
record whose componentCode equals the C-number is taken.  Checked per BOM line:
  - MPN field of the symbols == MPN of the catalogue record (exact string);
  - catalogue package vs KiCad footprint name (rule table PACKAGE_RULES: a size code that appears in both, or an
    explicitly listed equivalence with its reason);
  - library class (basic / preferred extended / extended), stock, boards covered by stock, price.
For every generic resistor or capacitor that is not Basic, the catalogue is searched for a Basic part of the
same value and package (candidates are listed with their description; the verdict column is DECISIONS below,
written by a person after reading both descriptions).
"""
import argparse
import collections
import csv
import datetime
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(PROJECT / 'tools'))
from octo.sexpr import find, find_all, parse          # noqa: E402

OUT = PROJECT / 'kicad' / 'out'
BOARDS_MIN = 20                 # flag stock that covers fewer boards than this
RUNS = (5, 20)                  # board quantities for the cost estimate
EXT_FEE = 3.0                   # USD per unique extended (non-preferred) line per order: ASSUMPTION, see report

# catalogue package (regex) -> footprint name (regex) -> why they are the same thing
PACKAGE_RULES = [
    (r'(0402|0603|0805|1206|1210)$', r'(?<![0-9])\1(?![0-9])', 'chip size code'),
    (r'SOT-23$', r'^SOT-23$', 'same name'),
    (r'SOT-23-6L?$', r'^SOT-23-6$', 'same name'),
    (r'SOD-123$', r'SOD-123', 'same name'),
    (r'DFN1006-2$', r'SOD-882', 'SOD-882 is the JEDEC name of DFN1006-2 (Nexperia PESD5V0F1BL data sheet)'),
    (r'DO-214AA$', r'D_SMB', 'SMB is DO-214AA'),
    (r'TSSOP-5$', r'SOT-353_SC-70-5', 'Nexperia 74LVC1G17GW: package SOT353-1 = TSSOP5 = SC-88A'),
    (r'TO-252', r'TO-252-2', 'DPAK'),
    (r'VQFN-14-HR\(3\.5x4\)', r'VQFN-HR-14_3\.5x4mm', 'TI RJR0014A'),
    (r'SOT-583$', r'SOT-583-8', 'TI DRL, 8 pins'),
    (r'WSON-6(-EP)?\(2x2\)', r'WSON-6-1EP_2x2mm', 'TI DRV'),
    (r'TQFN-36-EP\(6x6\)', r'QFN-36-1EP_6x6mm', 'Microchip 36-pin QFN (Legacy) 6 x 6 mm, the package of the -AEZG order '
     'code (DS00001692E p.55, Fig. 9-2); the SQFN is the /M2 order code, not this part'),
    (r'QFN-?24$', r'QFN-24-1EP_4x4mm', 'R860: no package drawing exists, see docs/footprints/tuner.md (UNVERIFIED)'),
    (r'QFN-48$', r'QFN-48-1EP_6x6mm', 'RTL2832U QFN-48 6 x 6'),
    (r'SMD3225-4P$', r'Crystal_SMD_3225-4Pin', '3.2 x 2.5 mm, 4 pads'),
    (r'SOT-89-4$', r'SOT-89-3', 'SOT-89: 3 leads, the tab is the 4th terminal in the catalogue name'),
    (r'1812$', r'GDT_Bourns_2051-SM_4\.5x3\.2mm', '1812 inch = 4.5 x 3.2 mm'),
    (r'Plugin', r'F_Amphenol|BarrelJack|JST_XH', 'through-hole part'),
    (r'SMD$', r'USB_C_Receptacle', 'catalogue gives no package; footprint from the HRO drawing (docs/footprints/usb.md)'),
    (r'SMD,D8xL10mm', r'CP_Elec_8x10', '8 x 10 mm can'),
    (r'SMD,2x1\.2mm', r'ACM2012', '2.0 x 1.2 mm'),
    (r'SMD,13\.5x12\.6mm', r'FXL1350', 'series name = size'),
    (r'SMD,7x6\.6mm', r'FXL0630', 'series name = size'),
    (r'SMD,7x6mm', r'ACM7060', '7.0 x 6.0 mm'),
    (r'SMD,3x3mm', r'SWPA3015', '3.0 x 3.0 x 1.5 mm'),
    (r'-$', r'Keystone_5019', 'catalogue gives no package; RH-5019 is a clone of Keystone 5019 (docs/footprints/power.md)'),
]

# Basic-alternative search: verdicts written after reading both catalogue descriptions.
#   (C-number in the BOM, Basic candidate) -> verdict
DECISIONS = {
    ('C326606', 'C12530'): 'NOT switched: candidate is 6.3 V +-20 %, the BOM part 10 V +-10 %, and ruling T5 names '
                           'C326606. Electrically adequate on the 1.2 V rails; a lead decision (saves one extended line)',
    ('C307441', 'C1523'): 'not equivalent: candidate is X7R; C5 / C9 are in the RF path and specified C0G',
    ('C309495', 'C46653'): 'not equivalent: candidate is rated 50 V; C1 is the 1 kV antenna DC block',
}
SWITCHED = [                    # done during integration, kept here so that the report can show it
    ('C2 (RF high-pass)', '22p', 'C70464 CL05C220JB5NNNC (extended)', 'C1555 0402CG220J500NT (basic)',
     'same 22 pF / C0G / +-5 % / 50 V / 0402; also merges with C418 of the power sheet into one line'),
    ('C4 (RF high-pass)', '47p', 'C84706 CL05C470JB5NNNC (extended)', 'C1567 0402CG470J500NT (basic)',
     'same 47 pF / C0G / +-5 % / 50 V / 0402'),
    ('C6 (LNA supply)', '100p', 'C26409 CL05C101JB5NNNC (extended)', 'C1546 0402CG101J500NT (basic)',
     'same 100 pF / C0G / +-5 % / 50 V / 0402'),
]


# --------------------------------------------------------------------------------------------- inputs
def read_netlist(path):
    tree = parse(Path(path).read_text(encoding='utf-8'))
    comps = {}
    for c in find_all(find(tree, 'components'), 'comp'):
        props = {find(p, 'name')[1]: (find(p, 'value') or [0, ''])[1] for p in find_all(c, 'property')}
        fields = {find(f, 'name')[1]: (f[2] if len(f) > 2 else '') for f in find_all(find(c, 'fields') or [], 'field')}
        comps[find(c, 'ref')[1]] = {
            'value': find(c, 'value')[1], 'footprint': (find(c, 'footprint') or [0, ''])[1].split(':')[-1],
            'lcsc': fields.get('LCSC', ''), 'mpn': fields.get('MPN', ''), 'dnp': 'dnp' in props,
            'nobom': 'exclude_from_bom' in props, 'desc': (find(c, 'description') or [0, ''])[1]}
    return comps


def natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]


def ranges(refs):
    """R11,R12,R13 -> R11-R13 (compact designator list)."""
    refs = sorted(refs, key=natural)
    out, i = [], 0
    while i < len(refs):
        j = i
        pre, num = re.match(r'([A-Z]+)(\d+)', refs[i]).groups()
        while j + 1 < len(refs) and refs[j + 1] == f'{pre}{int(num) + (j + 1 - i)}':
            j += 1
        out.append(refs[i] if j == i else f'{refs[i]}-{refs[j]}' if j > i + 1 else f'{refs[i]},{refs[j]}')
        i = j + 1
    return ','.join(out)


# --------------------------------------------------------------------------------------------- catalogue
KEEP = ('componentCode', 'componentModelEn', 'componentBrandEn', 'componentSpecificationEn', 'componentLibraryType',
        'preferredComponentFlag', 'stockCount', 'componentPrices', 'noBuyReason', 'describe', 'componentTypeEn',
        'leastPatchNumber', 'lossNumber')


def trim(rec):
    return {k: rec.get(k) for k in KEEP}


def query(keyword, n=10, tries=4):
    import jlc
    for attempt in range(tries):
        try:
            return jlc.search(keyword, n)[1]
        except Exception as e:                              # network hiccup: retry
            if attempt == tries - 1:
                raise RuntimeError(f'catalogue query "{keyword}" failed: {e}')
            time.sleep(2 + 2 * attempt)


def search_term(value, footprint):
    """BOM value + footprint of a generic R / C -> (catalogue keyword, value token that must be in the description)."""
    m = re.search(r'_(0402|0603|0805|1206|1210)_', footprint)
    if not m:
        return None
    pkg, v = m.group(1), value.split()[0]
    if footprint.startswith('R_'):
        mm = re.fullmatch(r'(\d+)([RkM])(\d*)', v)
        if not mm:
            return None
        num = mm.group(1) + ('.' + mm.group(3) if mm.group(3) else '')
        tok = num + {'R': 'Ω', 'k': 'kΩ', 'M': 'MΩ'}[mm.group(2)]
    elif footprint.startswith('C_'):
        mm = re.fullmatch(r'(\d+(?:\.\d+)?)([pnu])(\d*)', v)
        if not mm:
            return None
        num = mm.group(1) + ('.' + mm.group(3) if mm.group(3) else '')
        tok = num + {'p': 'pF', 'n': 'nF', 'u': 'uF'}[mm.group(2)]
    else:
        return None
    return f'{tok} {pkg}', tok, pkg


def fetch(comps):
    """One catalogue query per distinct C-number, plus the Basic-alternative searches."""
    cs = sorted({c['lcsc'] for c in comps.values() if c['lcsc'] and not c['nobom']}, key=natural)
    data = {'queried_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M'), 'parts': {}, 'basic': {}}
    for i, c in enumerate(cs, 1):
        hit = [r for r in query(c) if r.get('componentCode') == c]
        data['parts'][c] = trim(hit[0]) if hit else None
        print(f'\r{i}/{len(cs)} {c}        ', end='', file=sys.stderr, flush=True)
    print(file=sys.stderr)
    # Basic alternatives for generic R / C lines that are not Basic
    done = set()
    for comp in comps.values():
        c = comp['lcsc']
        rec = data['parts'].get(c)
        if not c or c in done or comp['dnp'] or comp['nobom'] or rec is None or rec['componentLibraryType'] == 'base':
            continue
        term = search_term(comp['value'], comp['footprint'])
        if term is None:
            continue
        done.add(c)
        kw, tok, pkg = term
        cands = {}
        for r in query(kw, 100):
            desc = r.get('describe') or ''
            if (r.get('componentLibraryType') == 'base' and r.get('componentSpecificationEn') == pkg
                    and re.search(r'(?<![\d.])' + re.escape(tok) + r'(?![A-Za-z])', desc) and (r.get('stockCount') or 0) > 0):
                cands[r['componentCode']] = trim(r)
        data['basic'][c] = {'keyword': kw, 'candidates': cands}
        print(f'basic search "{kw}": {len(cands)} candidate(s)', file=sys.stderr)
    return data


def price_at(rec, qty):
    tiers = rec.get('componentPrices') or []
    if not tiers:
        return None
    for t in sorted(tiers, key=lambda t: t['startNumber']):
        if t['startNumber'] <= qty and (t['endNumber'] == -1 or qty <= t['endNumber']):
            return t['productPrice']
    return sorted(tiers, key=lambda t: t['startNumber'])[0 if qty < tiers[0]['startNumber'] else -1]['productPrice']


def lib_class(rec):
    if rec['componentLibraryType'] == 'base':
        return 'basic'
    return 'preferred' if rec.get('preferredComponentFlag') else 'extended'


def package_verdict(pkg, fp):
    for pat, fpat, why in PACKAGE_RULES:
        m = re.search(pat, pkg or '')
        if m:
            want = m.expand(fpat) if '\\1' in fpat else fpat
            if re.search(want, fp):
                return ('ok', why)
    return ('MISMATCH', f'no rule joins catalogue package "{pkg}" and footprint "{fp}"')


# --------------------------------------------------------------------------------------------- report
def report(comps, data):
    lines_by_c = collections.defaultdict(list)
    for ref, c in comps.items():
        if not c['nobom'] and not c['dnp']:
            lines_by_c[c['lcsc']].append(ref)
    dnp_by_c = collections.defaultdict(list)
    for ref, c in comps.items():
        if c['dnp'] and not c['nobom']:
            dnp_by_c[(c['lcsc'], c['value'])].append(ref)
    problems, rows, low, counts = [], [], [], collections.Counter()
    cost = {n: 0.0 for n in RUNS}
    cost_excl = []
    if '' in lines_by_c:
        problems.append(f'fitted parts without a C-number: {ranges(lines_by_c.pop(""))}')
    # cross-check with the BOM csv that goes to JLCPCB
    csv_rows = list(csv.DictReader(open(OUT / 'octotuner_bom.csv', newline='')))
    csv_map = {r['JLCPCB Part #']: r for r in csv_rows}
    if len(csv_map) != len(csv_rows):
        problems.append('BOM csv: a C-number appears on two lines')
    if set(csv_map) != set(lines_by_c):
        problems.append(f'BOM csv and netlist disagree on the C-numbers: {sorted(set(csv_map) ^ set(lines_by_c))}')
    for c, refs in sorted(lines_by_c.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0])):
        rec = data['parts'].get(c)
        parts = [comps[r] for r in refs]
        vals = {(p['value'], p['footprint'], p['mpn']) for p in parts}
        if len(vals) != 1:
            problems.append(f'{c}: symbols disagree on value / footprint / MPN: {sorted(vals)}')
        value, fp, mpn = sorted(vals)[0]
        if c in csv_map:
            r = csv_map[c]
            if (set(r['Designator'].split(',')) != set(refs) or r['Comment'] != value or r['Footprint'] != fp):
                problems.append(f'{c}: BOM csv line differs from the netlist (designators, comment or footprint)')
        qty = len(refs)
        if rec is None:
            problems.append(f'{c} ({value}, {ranges(refs)}): NOT FOUND in the JLCPCB catalogue')
            rows.append((c, value, qty, ranges(refs), fp, mpn, 'NOT FOUND', '-', '-', '-', '-', '-', '-', '-', 'NOT FOUND'))
            continue
        mpn_ok = rec['componentModelEn'] == mpn
        if not mpn_ok:
            problems.append(f'{c} ({ranges(refs)}): MPN in the BOM "{mpn}" != catalogue "{rec["componentModelEn"]}"')
        pv, why = package_verdict(rec['componentSpecificationEn'], fp)
        if pv != 'ok':
            problems.append(f'{c} ({ranges(refs)}): {why}')
        cls = lib_class(rec)
        counts[cls] += 1
        stock = rec['stockCount'] or 0
        boards = stock // qty
        note = []
        if rec.get('noBuyReason'):
            note.append(f'catalogue flag: {rec["noBuyReason"]}')
        placeholder = stock == 0
        if boards < BOARDS_MIN:
            low.append((c, value, mpn, qty, stock, boards, rec.get('noBuyReason') or ''))
            note.append(f'STOCK covers {boards} board(s)')
        p1 = price_at(rec, qty * RUNS[0])
        if placeholder:
            cost_excl.append((c, mpn, qty, p1))
            note.append('price is a placeholder of a zero-stock entry, not used')
        else:
            for n in RUNS:
                cost[n] += qty * (price_at(rec, qty * n) or 0.0)
        rows.append((c, value, qty, ranges(refs), fp, mpn, rec['componentModelEn'], 'yes' if mpn_ok else 'NO',
                     rec['componentSpecificationEn'], pv if pv != 'ok' else f'ok ({why})', cls, stock, boards,
                     p1, '; '.join(note)))
    return rows, problems, low, counts, cost, cost_excl, dnp_by_c


def write_md(comps, data, path):
    rows, problems, low, counts, cost, cost_excl, dnp_by_c = report(comps, data)
    fitted = sum(r[2] for r in rows)
    n_ext = counts['extended']
    L = []
    A = L.append
    A('# OctoTuner - BOM verification against the JLCPCB catalogue')
    A('')
    A('Generated by `design/tools/bom_verify.py` from the netlist KiCad exported (`kicad/out/octotuner.net`), the')
    A('JLCPCB BOM (`kicad/out/octotuner_bom.csv`) and one live catalogue query per C-number made through')
    A(f'`tools/jlc.py`.  Catalogue queried: **{data["queried_utc"]} UTC**.  The answers used are stored in')
    A('`kicad/out/octotuner_jlc.json`.  Do not edit this file by hand; re-run the tool.')
    A('')
    A('## 1. Result')
    A('')
    A(f'- **{len(rows)} unique BOM lines**, {fitted} fitted parts per board; {sum(len(v) for v in dnp_by_c.values())} '
      f'positions are not fitted (DNP list `kicad/out/octotuner_dnp.csv`).')
    A(f'- Library class of the lines: **{counts["basic"]} basic, {counts["preferred"]} preferred extended, '
      f'{n_ext} extended**.  Unique extended lines (basic excluded): **{counts["preferred"] + n_ext}**; '
      f'of these {n_ext} are plain extended (the class that carries the per-line loading fee).')
    A(f'- C-numbers found in the catalogue: {sum(1 for r in rows if r[6] != "NOT FOUND")} of {len(rows)}.  '
      f'MPN of the symbols equal to the catalogue MPN: {sum(1 for r in rows if r[7] == "yes")} of {len(rows)}.  '
      f'Catalogue package consistent with the footprint: {sum(1 for r in rows if str(r[9]).startswith("ok"))} of {len(rows)}.')
    A(f'- Mismatches and errors: **{len(problems)}**.')
    for p in problems:
        A(f'  - {p}')
    A(f'- Lines whose stock covers fewer than {BOARDS_MIN} boards: **{len(low)}**.')
    for c, value, mpn, qty, stock, boards, why in low:
        A(f'  - **{c} {mpn}** ({value}): {qty} per board, stock {stock}, covers {boards} boards'
          + (f'; catalogue flag "{why}"' if why else '')
          + '.  Needs pre-order, global sourcing or consignment (ARCHITECTURE section 5 item 6).')
    A('')
    A('')
    A('Lowest stock coverage among the other lines (boards = stock / quantity per board):')
    A('')
    A('| C-number | MPN | Qty | Stock | Boards |')
    A('|---|---|---|---|---|')
    for r in sorted((r for r in rows if isinstance(r[12], int) and r[12] >= BOARDS_MIN), key=lambda r: r[12])[:8]:
        A(f'| {r[0]} | {r[5]} | {r[2]} | {r[11]} | {r[12]} |')
    A('')
    A('## 2. Cost estimate (components only)')
    A('')
    A('Sum over the BOM lines of quantity x catalogue unit price, taking for each line the price break that')
    A('applies to the quantity needed for the run.  USD, catalogue prices at the query time.')
    A('')
    A('| Run | Components per board | Extended-line fee per board (assumption) | Sum per board |')
    A('|---|---|---|---|')
    for n in RUNS:
        fee = EXT_FEE * n_ext / n
        A(f'| {n} boards | {cost[n]:.2f} | {fee:.2f} | {cost[n] + fee:.2f} |')
    A('')
    A('Not in these figures:')
    for c, mpn, qty, p in cost_excl:
        A(f'- **{c} {mpn}**, {qty} per board: zero stock; the catalogue price ({p}) is a placeholder and is not used. '
          f'The real cost of these parts is unknown here and will dominate the board cost.')
    A(f'- The extended-line fee is computed as USD {EXT_FEE:.0f} x {n_ext} plain extended lines per order. '
      f'That fee value is an ASSUMPTION (not verified in this session); preferred extended parts are taken as fee-free '
      f'as `tools/jlc.py` documents.')
    A('- PCB fabrication (4 layers, impedance control, ENIG), assembly and set-up fees, stencil, through-hole / manual')
    A('  soldering of J1, J401, J402, attrition parts, shipping and taxes.')
    A('- Minimum order quantities per line (the catalogue field `leastPatchNumber`) are not applied.')
    A('')
    A('## 3. Generic parts: Basic alternatives')
    A('')
    A('Switched to Basic during integration (catalogue `design/parts/rf.json`, schematic regenerated):')
    A('')
    A('| Position | Value | Was | Now | Why equivalent |')
    A('|---|---|---|---|---|')
    for row in SWITCHED:
        A('| ' + ' | '.join(row) + ' |')
    A('')
    A('Search made for every resistor / capacitor line that is not Basic (keyword = value + package, 100 hits,')
    A('kept: Basic, same package, same value in the description, in stock):')
    A('')
    A('| BOM line | Value / footprint | Class | Keyword | Basic candidates | Verdict |')
    A('|---|---|---|---|---|---|')
    by_c = {r[0]: r for r in rows}
    open_alt = 0
    for c, s in sorted(data['basic'].items(), key=lambda kv: natural(kv[0])):
        if c not in by_c:
            continue
        r = by_c[c]
        own = data['parts'][c]
        if not s['candidates']:
            A(f'| {c} {r[5]} | {r[1]} / {r[4]} | {r[10]} | {s["keyword"]} | none | keep |')
            continue
        for cc, cr in s['candidates'].items():
            verdict = DECISIONS.get((c, cc))
            if verdict is None:
                verdict = '**UNREVIEWED candidate**'
                open_alt += 1
            A(f'| {c} {r[5]}: {own["describe"][:60]} | {r[1]} / {r[4]} | {r[10]} | {s["keyword"]} | '
              f'{cc} {cr["componentModelEn"]}: {(cr["describe"] or "")[:60]} | {verdict} |')
    A('')
    A(f'Candidates without a recorded verdict: **{open_alt}**.')
    A('')
    A('Limit of this search: only the first 100 catalogue hits of each keyword are looked at.')
    A('Not generic, therefore not searched: ferrite beads (impedance curve chosen), RF inductors (Q), the')
    A('electrolytic capacitor, diodes, fuse, connectors, ICs, crystals.')
    A('')
    A('Further saving that is not a Basic part: 6.8 pF C318598 (extended, stock 12 k) has a preferred-extended')
    A('equivalent C1576 0402CG6R8C500NT (same 6.8 pF +-0.25 pF C0G 50 V, queried 2026-12-02, stock 151 k).  Not')
    A('switched: the value sits in the RF low-pass and the change is not required by the Basic rule.')
    A('')
    A('## 4. All BOM lines')
    A('')
    A(f'Price = catalogue price break for the quantity of {RUNS[0]} boards.  Boards = stock / quantity per board.')
    A('')
    A('| # | C-number | Value | Qty | Designators | Footprint | MPN in BOM | Catalogue MPN | MPN = | Catalogue package | '
      'Package vs footprint | Class | Stock | Boards | Unit price | Line per board | Flags |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for i, r in enumerate(rows, 1):
        c, value, qty, refs, fp, mpn, jmpn, ok, pkg, pv, cls, stock, boards, p1, note = r
        line = f'{qty * p1:.4f}' if isinstance(p1, (int, float)) else '-'
        A(f'| {i} | {c} | {value} | {qty} | {refs} | {fp} | {mpn} | {jmpn} | {ok} | {pkg} | {pv} | {cls} | {stock} | '
          f'{boards} | {p1} | {line} | {note} |')
    A('')
    A('## 5. Not-fitted positions that carry a C-number')
    A('')
    A('These are not ordered.  Listed so that a later decision to fit them starts from a checked part.')
    A('')
    A('| C-number | Value | Positions | Qty | MPN in schematic | Catalogue MPN | Class | Stock |')
    A('|---|---|---|---|---|---|---|---|')
    for (c, _), refs in sorted(dnp_by_c.items(), key=lambda kv: natural(kv[0][0])):
        p = comps[refs[0]]
        if not c:
            A(f'| (none) | {p["value"]} | {ranges(refs)} | {len(refs)} | - | - | - | - |')
            continue
        rec = data['parts'].get(c)
        if rec is None:
            A(f'| {c} | {p["value"]} | {ranges(refs)} | {len(refs)} | {p["mpn"]} | NOT FOUND | - | - |')
        else:
            A(f'| {c} | {p["value"]} | {ranges(refs)} | {len(refs)} | {p["mpn"]} | {rec["componentModelEn"]}'
              f'{"" if rec["componentModelEn"] == p["mpn"] else " (DIFFERS)"} | {lib_class(rec)} | {rec["stockCount"]} |')
    A('')
    Path(path).write_text('\n'.join(L), encoding='utf-8')
    return rows, problems, low, counts, cost, open_alt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--offline', action='store_true', help='use kicad/out/octotuner_jlc.json instead of querying')
    a = ap.parse_args(argv)
    comps = read_netlist(OUT / 'octotuner.net')
    cache = OUT / 'octotuner_jlc.json'
    if a.offline:
        data = json.loads(cache.read_text())
    else:
        data = fetch(comps)
        cache.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')
    rows, problems, low, counts, cost, open_alt = write_md(comps, data, PROJECT / 'docs' / 'BOM_VERIFICATION.md')
    print(f'bom_verify: {len(rows)} lines ({counts["basic"]} basic, {counts["preferred"]} preferred extended, '
          f'{counts["extended"]} extended), {len(problems)} mismatch(es), {len(low)} line(s) with stock for fewer than '
          f'{BOARDS_MIN} boards, {open_alt} unreviewed Basic candidate(s); components per board '
          + ', '.join(f'{cost[n]:.2f} USD at {n}' for n in RUNS))
    for p in problems:
        print('  MISMATCH:', p)
    return 1 if problems or open_alt else 0


if __name__ == '__main__':
    sys.exit(main())
