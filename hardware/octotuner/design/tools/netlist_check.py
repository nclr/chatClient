#!/usr/bin/env python3
"""Sanity checks on the netlist KiCad exported for the whole OctoTuner board.

    cd design && python3 tools/netlist_check.py [NETLIST] [--report FILE] [--list]

NETLIST defaults to ../kicad/out/octotuner.net (written by "python3 -m octo.build netlist").
The checks read ONLY that file: component values, DNP flags, pin numbers, pin functions and pin types as
KiCad exported them.  Nothing is taken from the Python circuit model, so this is a second, independent look
at the result ("parity" proves drawing == model; this asks whether the result makes sense).  The
expectations below were typed from docs/ARCHITECTURE.md and the datasheet pin tables quoted in
docs/footprints/*.md, not copied from the sheet modules.

Checks
  1  every IC power pin is on the intended rail, every power-input pin of every IC is covered by the table,
     and every rail has a DC path (beads, inductors, fuse, 0R / 5R6 / 10R resistors, choke windings) to the
     regulator pin that is supposed to feed it
  2  single-pin nets: only pins that carry a no-connect flag, and only the pins listed in NC_ALLOWED;
     no named net with one pin; no net that is left with one FITTED pin once DNP parts are removed, except
     the listed ones; every test point sits on a net that has other pins
  3  every net with exactly two pins is classified; anything that is not one of the reviewed kinds fails
     (--list prints all of them, the eight cells collapsed)
  4  the four ports of every tuner cell are connected to the right partner on the root
  5  USB D+ / D- continuity from J301 to every RTL2832U, polarity preserved, no stubs
  6  each RF_Tk goes from exactly one star resistor to exactly one cell
  7  book-keeping: reference ranges per sheet, fields on every symbol, DNP list, eight identical cells
"""
import argparse
import collections
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from octo.sexpr import find, find_all, parse          # noqa: E402  (s-expression reader only)

CELLS = range(1, 9)


# --------------------------------------------------------------------------------------------- netlist
class Netlist:
    def __init__(self, path):
        tree = parse(Path(path).read_text(encoding='utf-8'))
        self.comp = {}
        for c in find_all(find(tree, 'components'), 'comp'):
            props = {find(p, 'name')[1]: (find(p, 'value') or [0, ''])[1] for p in find_all(c, 'property')}
            fields = {find(f, 'name')[1]: (f[2] if len(f) > 2 else '') for f in find_all(find(c, 'fields') or [], 'field')}
            self.comp[find(c, 'ref')[1]] = {
                'value': find(c, 'value')[1], 'footprint': (find(c, 'footprint') or [0, ''])[1],
                'dnp': 'dnp' in props, 'nobom': 'exclude_from_bom' in props, 'fields': fields,
                'sheet': find(find(c, 'sheetpath'), 'names')[1]}
        self.nets = {}                      # name -> [(ref, pin, function, type)]
        self.at = {}                        # (ref, pin) -> net name
        for n in find_all(find(tree, 'nets'), 'net'):
            name = find(n, 'name')[1]
            nodes = [(find(d, 'ref')[1], find(d, 'pin')[1], (find(d, 'pinfunction') or [0, ''])[1],
                      find(d, 'pintype')[1]) for d in find_all(n, 'node')]
            self.nets[name] = nodes
            for ref, pin, _, _ in nodes:
                self.at[(ref, pin)] = name

    def net(self, ref, pin):
        return self.at.get((ref, str(pin)))

    def pins(self, name):
        return {(r, p) for r, p, _, _ in self.nets.get(name, [])}

    def func(self, ref, pin):
        for r, p, f, _ in self.nets[self.at[(ref, str(pin))]]:
            if (r, p) == (ref, str(pin)):
                return f
        return ''


class Report:
    def __init__(self):
        self.lines, self.ok, self.failed = [], 0, 0

    def head(self, text):
        self.lines.append('')
        self.lines.append(text)

    def check(self, cond, text, detail=''):
        if cond:
            self.ok += 1
        else:
            self.failed += 1
            self.lines.append(f'  [FAIL] {text}{": " + detail if detail else ""}')
        return cond

    def info(self, text):
        self.lines.append(f'  {text}')


# --------------------------------------------------------------------------------------------- expectations
def cell(k, n):
    """Reference number of part n in cell k."""
    return 1000 + 100 * k + n


def power_table():
    """{(ref, pin): (expected net, source net or None)}  for every supply / ground pin of every IC.
    The source net is where the DC path of that rail must end (regulator output, or the net before it)."""
    t = {}

    def put(ref, pins, net, src=None):
        for p in pins:
            t[(ref, str(p))] = (net, src)
    for k in CELLS:
        tun, rtl, ldo, ee = (f'U{cell(k, n)}' for n in (1, 2, 4, 3))
        v33 = f'+3V3_T{k}'
        put(tun, (2, 11, 18), f'+3V3_TUN_T{k}', v33)          # R820T datasheet Table 2-1: VCC
        put(tun, (23,), f'TUN_VCC23_T{k}', v33)               # VCC through 5.6 ohm
        put(tun, (16, 25), 'GND')
        put(tun, (17,), f'VDD_PLL_T{k}')                      # internal 2 V regulator output: capacitor only
        put(rtl, (14, 33, 25, 26), f'+3V3_RTL_T{k}', v33)     # VDD3, SW_VDD3
        put(rtl, (43,), f'+3V3_ADC_T{k}', v33)                # VDDA33
        put(rtl, (12, 20, 28, 34), f'+1V2_T{k}', f'SW_LX_T{k}')   # VDD1
        put(rtl, (7,), f'+1V2_PLL_T{k}', f'SW_LX_T{k}')
        put(rtl, (42,), f'+1V2_USB_T{k}', f'SW_LX_T{k}')
        put(rtl, (44, 47), f'+1V2_ADC_T{k}', f'SW_LX_T{k}')
        put(rtl, (3, 8, 39, 45, 49), 'GND')
        put(ldo, (6,), f'VMID_C_T{k}', 'VMID')                # TLV755P DRV: 6 IN, 1 OUT, 3 GND, EP
        put(ldo, (1,), v33)
        put(ldo, (3, 2, 5, 7), 'GND')
        put(ee, (8,), f'+3V3_RTL_T{k}', v33)
        put(ee, (4,), 'GND')
    for ref, page, tag in (('U301', 'Root', 0), ('U302', 'LeafA', 1), ('U303', 'LeafB', 2)):
        put(ref, (5, 10, 29, 36, 15, 23), f'/USB/{page}/+3V3_HUB{tag}', '+3V3')      # VDDA33 x 4, VDD33 x 2
        put(ref, (37,), 'GND')
    put('U304', (5,), 'VBUS_UP')
    put('U304', (2,), 'GND')
    put('U305', (5,), '+3V3')
    put('U305', (3,), 'GND')
    put('U306', (3,), '+3V3')
    put('U306', (1,), 'GND')
    put('U401', (8, 12), 'VIN_PROT', '/Power/VIN_RP')
    put('U401', (9, 11, 3), 'GND')
    put('U401', (1,), '/Power/B1_BIAS', 'VMID')
    put('U401', (2,), '/Power/B1_VCC')
    put('U402', (3,), 'VIN_PROT', '/Power/VIN_RP')
    put('U402', (4,), 'GND')
    put('U403', (6,), '/Power/RF5V/+5V8_F', '/Power/RF5V/B2_SW')
    put('U403', (1, 2), '+5V_RF')
    put('U403', (3, 5, 7), 'GND')
    put('U404', (6, 4), '/Power/VMID_H', 'VMID')
    put('U404', (1,), '+3V3')
    put('U404', (3, 2, 5, 7), 'GND')
    put('U1', (2,), 'GND')
    put('U1', (3,), '/RF/LNA_OUT', '+5V_RF')                  # drain bias through L5 and FB1
    return t


# regulator / source pins that must sit on the source nets used above
SOURCES = {'+3V3': ('U404', '1'), '+5V_RF': ('U403', '1'), '/Power/B1_SW': ('U401', '10'),
           '/Power/RF5V/B2_SW': ('U402', '5'), '/Power/VIN_RP': ('Q401', '3'), 'VIN_JACK': ('J401', '1'),
           'VBUS_UP': ('J301', 'A4')}
SOURCES.update({f'+3V3_T{k}': (f'U{cell(k, 4)}', '1') for k in CELLS})
SOURCES.update({f'SW_LX_T{k}': (f'U{cell(k, 2)}', '24') for k in CELLS})
# further DC paths: (from net, to net)
PATHS = [('VMID', '/Power/B1_SW'), ('VIN_PROT', '/Power/VIN_RP'), ('/Power/VIN_FUSED', 'VIN_JACK'),
         ('/RF/+5V_LNA', '+5V_RF'), ('/Power/GND_JACK', 'GND'), ('/Power/FAN_V', 'VIN_PROT')]
SERIES_R = {'0R', '5R6', '10R'}

# pins that may be left open (no-connect flag), by component value: {pin: reason}
NC_ALLOWED = {
    'R860': {'1': 'NC pin', '3': 'LT loop-through output, unused'},
    'RTL2832U': {'4': 'VQP, Q path unused with a low-IF tuner', '5': 'VQN', '6': 'VINR', '9': 'TP_CKO test clock',
                 '15': 'AGC_RF, tuner has its own RF AGC', '21': 'GPIO7', '22': 'GPIO6',
                 '29': 'GPIO5 strap, internal pull-down', '31': 'GPIO2 strap', '32': 'GPIO1 strap',
                 '35': 'M_ERR', '36': 'GPIO3', '37': 'GPIO0'},
    'USB2514BI': {'13': 'root OCS_N1, internal pull-up', '17': 'root OCS_N2', '19': 'root OCS_N3',
                  '21': 'root OCS_N4', '18': 'root PRTPWR3, port disabled', '20': 'root PRTPWR4, port disabled'},
    'USB-C TYPE-C-31-M-12': {'A8': 'SBU1', 'B8': 'SBU2'},
    '74LVC1G17': {'1': 'n.c. pin'},
    'TPS62933F': {'1': 'RT open = 500 kHz'},
}
NC_ONLY_REFS = {'USB2514BI': {'U301'}}       # the leaf hubs must not have open OCS_N / PRTPWR pins
# nets that keep ONE fitted pin when the DNP parts are left out: {net pattern: reason}
ONE_FITTED_OK = {r'Y_P4_T[1-8]': 'crystal pad 4 (lid, joined to pad 2 inside the crystal); R4 / C15 are the TCXO option'}
DNP_EXPECTED = ({'D3', 'R3', 'R5', 'C435'} |
                {f'{p}{cell(k, n)}' for k in CELLS for p, n in (('C', 15), ('C', 22), ('R', 4), ('R', 8), ('R', 22), ('U', 3))})
RANGES = {'/RF/': (1, 99), '/USB/': (300, 399), '/Power/': (400, 499)}
RANGES.update({f'/T{k}/': (cell(k, 1), cell(k, 99)) for k in CELLS})
HUB_PORT = {1: ('1', '2'), 2: ('3', '4'), 3: ('6', '7'), 4: ('8', '9')}      # port -> (D- pin, D+ pin), DS00001692 Table 3-1
LEAF = {'U302': (1, 2, 3, 4), 'U303': (5, 6, 7, 8)}                         # ruling U5
ROOT_PORT = {'U302': 1, 'U303': 2}


def kind(ref):
    return re.match(r'[A-Z]+', ref).group()


PASSIVE = {'R', 'C', 'L', 'FB', 'D', 'F', 'TP', 'GDT'}


# --------------------------------------------------------------------------------------------- checks
def series_graph(nl):
    """Nets joined by fitted series elements that pass DC."""
    adj = collections.defaultdict(set)
    by_ref = collections.defaultdict(list)
    for name, nodes in nl.nets.items():
        for ref, pin, fn, _ in nodes:
            by_ref[ref].append((pin, fn, name))
    for ref, pins in by_ref.items():
        c = nl.comp[ref]
        if c['dnp']:
            continue
        k = kind(ref)
        pairs = []
        if len(pins) == 2 and (k in ('FB', 'F') or (k == 'L') or (k == 'R' and c['value'] in SERIES_R)):
            pairs = [(pins[0][2], pins[1][2])]
        elif k == 'L' and len(pins) == 4:                   # common-mode choke: a winding joins the two pins
            wind = collections.defaultdict(list)            # whose functions share the winding name
            for pin, fn, name in pins:
                wind[re.sub(r'[AB]$', '', fn) if re.match(r'\d[AB]$', fn) else fn].append(name)
            pairs = [tuple(v) for v in wind.values() if len(v) == 2]
        for a, b in pairs:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def reach(adj, a, b):
    seen, todo = {a}, [a]
    while todo:
        n = todo.pop()
        if n == b:
            return True
        for m in adj[n] - seen:
            seen.add(m)
            todo.append(m)
    return False


def check_power(nl, rp):
    rp.head('1  IC supply pins')
    table = power_table()
    adj = series_graph(nl)
    n_pins = 0
    for (ref, pin), (want, src) in sorted(table.items()):
        if not rp.check(ref in nl.comp, f'{ref} is not in the netlist'):
            continue
        got = nl.net(ref, pin)
        n_pins += 1
        rp.check(got == want, f'{ref}.{pin} ({nl.comp[ref]["value"]} {nl.func(ref, pin) if got else ""})',
                 f'on net {got}, expected {want}')
        if src and got == want:
            rp.check(reach(adj, want, src), f'{ref}.{pin}: rail {want} has no DC path to {src}')
    # coverage: every power_in / power_out pin of every IC must be in the table
    uncovered = [(r, p, f, n) for n, nodes in nl.nets.items() for r, p, f, t in nodes
                 if t.startswith('power') and kind(r) == 'U' and (r, p) not in table]
    rp.check(not uncovered, 'power pins of ICs that the table does not cover', str(uncovered[:8]))
    for net, (ref, pin) in sorted(SOURCES.items()):
        rp.check(nl.net(ref, pin) == net, f'source pin {ref}.{pin}', f'on {nl.net(ref, pin)}, expected {net}')
    for a, b in PATHS:
        rp.check(a in nl.nets and b in nl.nets and reach(adj, a, b), f'no DC path from {a} to {b}')
    # every decoupled rail really has capacitors to ground
    gnd = nl.pins('GND')
    rails = sorted({want for want, _ in table.values() if want != 'GND'})
    weak = []
    for r in rails:
        caps = [ref for ref, pin, _, _ in nl.nets[r] if kind(ref) == 'C' and not nl.comp[ref]['dnp']
                and any((ref, q) in gnd for q in ('1', '2'))]
        if not caps and r not in ('/RF/LNA_OUT', 'VBUS_UP'):
            weak.append(r)
    rp.check(not weak, 'supply nets without a fitted capacitor to GND', ', '.join(weak))
    rp.info(f'{n_pins} supply / ground pins of {len({r for r, _ in table})} ICs on the intended nets; '
            f'{len(rails)} distinct supply nets, each with a fitted capacitor to GND and a DC path to its source')


def check_single(nl, rp):
    rp.head('2  Single-pin nets')
    nc = collections.Counter()
    for name, nodes in nl.nets.items():
        if len(nodes) != 1:
            continue
        ref, pin, fn, typ = nodes[0]
        val = nl.comp[ref]['value']
        if not rp.check(name.startswith('unconnected-') and typ.endswith('no_connect'),
                        f'named net {name} has a single pin {ref}.{pin} ({fn}, {typ})'):
            continue
        ok = pin in NC_ALLOWED.get(val, {}) and (val not in NC_ONLY_REFS or ref in NC_ONLY_REFS[val])
        rp.check(ok, f'{ref}.{pin} ({val} {fn}) is left open but is not in the list of allowed open pins')
        nc[(val, pin, fn)] += 1
    for (val, pin, fn), n in sorted(nc.items(), key=lambda kv: (kv[0][0], int(re.sub(r'\D', '', kv[0][1]) or 0))):
        rp.info(f'{n} x {val} pin {pin} {fn}: {NC_ALLOWED.get(val, {}).get(pin, "?")}')
    rp.info(f'{sum(nc.values())} open pins, all flagged no-connect; no named single-pin net')
    # nets left with one fitted pin once the DNP parts are removed
    for name, nodes in sorted(nl.nets.items()):
        fitted = [n for n in nodes if not nl.comp[n[0]]['dnp']]
        if len(nodes) > 1 and len(fitted) == 1:
            why = next((w for pat, w in ONE_FITTED_OK.items() if re.fullmatch(pat, name)), None)
            rp.check(why is not None, f'net {name} keeps one fitted pin ({fitted[0][0]}.{fitted[0][1]}) in the default BOM')
    rp.info('nets with one FITTED pin in the default BOM: Y_P4_T1..T8 only (' + ONE_FITTED_OK[r'Y_P4_T[1-8]'] + ')')
    # test points: each on a net that has something else on it
    tps = sorted(r for r in nl.comp if kind(r) == 'TP')
    for r in tps:
        net = nl.net(r, '1')
        rp.check(net is not None and len(nl.nets[net]) >= 2, f'test point {r} is alone on net {net}')
    rp.info(f'{len(tps)} test points / ground loops, each on a net with other pins: ' +
            ', '.join(f'{r}={nl.net(r, "1").split("/")[-1]}' for r in tps))


def gen(s):
    """Collapse the eight cells: U1203 -> U1k03, IF_P_T2 -> IF_P_Tk."""
    s = re.sub(r'_T[1-8]\b', '_Tk', s)
    return re.sub(r'\b([A-Z]+)1[1-8](\d\d)\b', r'\g<1>1k\2', s)


def check_two(nl, rp, show):
    rp.head('3  Nets with exactly two pins')
    usb_pair = re.compile(r'USB_T[1-8]_[PN]|/USB/HUB[AB]_[PN]|/USB/USB_UP_[PN]')
    classes = collections.Counter()
    listing = collections.Counter()
    for name, nodes in sorted(nl.nets.items()):
        if len(nodes) != 2:
            continue
        (r1, p1, f1, t1), (r2, p2, f2, t2) = nodes
        k1, k2 = kind(r1), kind(r2)
        drivers = [t for t in (t1, t2) if t in ('output', 'power_out')]
        if r1 == r2:
            cls = None
            rp.check(False, f'net {name} joins two pins of the same part {r1} ({p1}, {p2})')
        elif len(drivers) == 2:
            cls = None
            rp.check(False, f'net {name} joins two driving pins {r1}.{p1} and {r2}.{p2}')
        elif nl.comp[r1]['dnp'] or nl.comp[r2]['dnp']:
            cls = None
            rp.check(False, f'net {name}: one of its two pins belongs to a DNP part')
        elif k1 in PASSIVE and k2 in PASSIVE:
            cls = 'node between two two-terminal parts (series R-C / L-R / LED-R / fuse / link)'
        elif usb_pair.fullmatch(name):
            cls = 'USB data line, point to point (verified pin by pin in check 5)'
        elif re.fullmatch(r'RF_T[1-8]', name):
            cls = 'RF branch: star resistor to cell input capacitor (check 6)'
        elif (k1 in PASSIVE) != (k2 in PASSIVE):
            ic = (r1, p1, f1, t1) if k2 in PASSIVE else (r2, p2, f2, t2)
            pas = r2 if k2 in PASSIVE else r1
            what = {'R': 'resistor (pull, strap, series or bias)', 'C': 'capacitor (decoupling, filter, AC coupling)',
                    'L': 'inductor', 'FB': 'bead', 'D': 'diode / LED', 'F': 'fuse'}[kind(pas)]
            cls = f'{kind(ic[0])} pin with one {what}'
        else:
            cls = None
            rp.check(False, f'net {name}: unreviewed kind of two-pin net {r1}.{p1} ({f1}) - {r2}.{p2} ({f2})')
        if cls:
            rp.ok += 1
            classes[cls] += 1
            listing[(gen(name), f'{gen(r1)}.{p1} {nl.comp[r1]["value"]} {f1}'.strip(),
                     f'{gen(r2)}.{p2} {nl.comp[r2]["value"]} {f2}'.strip(), cls)] += 1
    for cls, n in sorted(classes.items(), key=lambda kv: -kv[1]):
        rp.info(f'{n:4d}  {cls}')
    rp.info(f'{sum(classes.values())} two-pin nets in {len(listing)} distinct patterns (cells collapsed); '
            f'none joins two pins of one part, two outputs, or a DNP part')
    if show:
        for (name, a, b, cls), n in sorted(listing.items()):
            rp.info(f'    {n} x {name}: {a}  --  {b}')


def check_cell_ports(nl, rp):
    rp.head('4  Tuner cell ports')
    for k in CELLS:
        rtl, ldo, c1 = f'U{cell(k, 2)}', f'U{cell(k, 4)}', f'C{cell(k, 1)}'
        leaf = 'U302' if k <= 4 else 'U303'
        port = k if k <= 4 else k - 4
        dm, dp = HUB_PORT[port]
        rp.check(nl.pins(f'RF_T{k}') == {(c1, '1'), (f'R{10 + k}', '2')}, f'RF_T{k}', str(sorted(nl.pins(f'RF_T{k}'))))
        rp.check(nl.pins(f'USB_T{k}_P') == {(rtl, '40'), (leaf, dp)}, f'USB_T{k}_P', str(sorted(nl.pins(f'USB_T{k}_P'))))
        rp.check(nl.pins(f'USB_T{k}_N') == {(rtl, '41'), (leaf, dm)}, f'USB_T{k}_N', str(sorted(nl.pins(f'USB_T{k}_N'))))
        want = {(ldo, '4'), (f'R{380 + k}', '2')}
        if port > 1:
            want.add((f'C{380 + k}', '1'))                 # stagger capacitor, none on port 1 (ruling U3)
        rp.check(nl.pins(f'PWR_EN_{k}') == want, f'PWR_EN_{k}', str(sorted(nl.pins(f'PWR_EN_{k}'))))
        rp.check(nl.func(ldo, '4') == 'EN', f'{ldo}.4 is the LDO enable pin', nl.func(ldo, '4'))
        # the other end of the series resistor is this cell's PRTPWR pin on the right leaf hub
        prt = {1: '12', 2: '16', 3: '18', 4: '20'}[port]
        rp.check(nl.net(f'R{380 + k}', '1') == nl.net(leaf, prt) and f'PRTPWR{port}' in nl.func(leaf, prt),
                 f'PWR_EN_{k} is driven from {leaf} PRTPWR{port}', f'{nl.net(f"R{380 + k}", "1")} / {nl.net(leaf, prt)}')
        rp.check(nl.net(f'R{390 + k}', '1') == nl.net(leaf, prt) and nl.net(f'R{390 + k}', '2') == 'GND',
                 f'R{390 + k} pulls {leaf} PRTPWR{port} (BC_EN strap) to GND at the hub pin')
        vals = {2: '10n', 3: '22n', 4: '100n'}
        if port > 1:
            c = f'C{380 + k}'
            rp.check(nl.comp[c]['value'] == vals[port] and nl.net(c, '2') == 'GND',
                     f'stagger capacitor {c} = {vals[port]} to GND', nl.comp[c]['value'])
        rp.check(nl.comp[f'R{380 + k}']['value'] == '100k' and nl.comp[f'R{390 + k}']['value'] == '10k',
                 f'PWR_EN_{k} series 100k / strap pull-down 10k at the hub pin')
        # VMID and GND enter the cell as global nets
        fb7 = f'FB{cell(k, 7)}'
        rp.check('VMID' in (nl.net(fb7, '1'), nl.net(fb7, '2')), f'{fb7} connects cell {k} to VMID')
    rp.info('RF_IN, USB_DP, USB_DM, PWR_EN of T1..T8 each end on exactly the expected partner pins; '
            'VMID enters each cell through its FB7; stagger capacitors none / 10n / 22n / 100n per leaf')


def check_usb(nl, rp):
    rp.head('5  USB D+ / D- continuity and polarity')
    plus = ({'D+', 'USBDP', 'HSDP'}, 'P')
    minus = ({'D-', 'USBDM', 'HSDM'}, 'N')

    def pol(fn):
        if fn.startswith(('D+', 'USBDP', 'HSDP')):
            return 'P'
        if fn.startswith(('D-', 'USBDM', 'HSDM')):
            return 'N'
        return None
    # 5a connector -> ESD array -> choke -> root hub
    j_p = {p for (r, p), n in nl.at.items() if r == 'J301' and nl.func(r, p) == 'D+'}
    j_n = {p for (r, p), n in nl.at.items() if r == 'J301' and nl.func(r, p) == 'D-'}
    rp.check(j_p == {'A6', 'B6'} and j_n == {'A7', 'B7'}, 'J301 D+ = A6, B6 and D- = A7, B7', f'{j_p} {j_n}')
    wind = collections.defaultdict(set)
    for (r, p) in nl.at:
        if r == 'L301':
            wind[nl.func(r, p)].add(p)
    rp.check(sorted(map(sorted, wind.values())) == [['1', '4'], ['2', '3']], 'L301 windings are 1-4 and 2-3', str(dict(wind)))
    for sign, jpins, esd, lin, lout, hub_pin, fn in (('P', j_p, {'3', '4'}, '1', '4', '31', 'USBDP_UP'),
                                                     ('N', j_n, {'1', '6'}, '2', '3', '30', 'USBDM_UP')):
        nets = {nl.net('J301', p) for p in jpins}
        rp.check(len(nets) == 1, f'J301 D{"+" if sign == "P" else "-"} contacts share one net', str(nets))
        net = nets.pop()
        want = {('J301', p) for p in jpins} | {('U304', p) for p in esd} | {('L301', lin)}
        rp.check(nl.pins(net) == want, f'{net}: connector, ESD array I/O pair, choke, nothing else',
                 str(sorted(nl.pins(net) ^ want)))
        rp.check(len({nl.func('U304', p) for p in esd}) == 1, f'U304 pins {sorted(esd)} are one I/O channel')
        up = nl.net('L301', lout)
        rp.check(nl.pins(up) == {('L301', lout), ('U301', hub_pin)} and nl.func('U301', hub_pin) == fn,
                 f'{up}: choke pin {lout} to U301.{hub_pin} {fn}', str(sorted(nl.pins(up))))
    # 5b root hub -> leaf hubs
    for leaf, port in ROOT_PORT.items():
        dm, dp = HUB_PORT[port]
        for hp, lp, fn_r, fn_l in ((dp, '31', f'USBDP_DN{port}', 'USBDP_UP'), (dm, '30', f'USBDM_DN{port}', 'USBDM_UP')):
            net = nl.net('U301', hp)
            rp.check(nl.pins(net) == {('U301', hp), (leaf, lp)} and nl.func('U301', hp).startswith(fn_r)
                     and nl.func(leaf, lp) == fn_l, f'root port {port} {fn_r} -> {leaf}.{lp} {fn_l}', str(sorted(nl.pins(net))))
    # 5c leaf hubs -> tuners (ruling U5)
    n_ok = 0
    for leaf, tuners in LEAF.items():
        for port, k in zip((1, 2, 3, 4), tuners):
            dm, dp = HUB_PORT[port]
            rtl = f'U{cell(k, 2)}'
            for hp, tp, fn_h, fn_t, sfx in ((dp, '40', f'USBDP_DN{port}', 'HSDP', 'P'), (dm, '41', f'USBDM_DN{port}', 'HSDM', 'N')):
                net = nl.net(leaf, hp)
                good = (net == f'USB_T{k}_{sfx}' and nl.pins(net) == {(leaf, hp), (rtl, tp)}
                        and nl.func(leaf, hp).startswith(fn_h) and nl.func(rtl, tp) == fn_t)
                n_ok += rp.check(good, f'{leaf} port {port} {fn_h} -> {rtl}.{tp} {fn_t} (T{k})',
                                 f'net {net}: {sorted(nl.pins(net))}')
    # 5d no net anywhere mixes a D+ pin with a D- pin
    mixed = [n for n, nodes in nl.nets.items() if {'P', 'N'} <= {pol(f) for _, _, f, _ in nodes}]
    rp.check(not mixed, 'nets that carry both a D+ and a D- pin', str(mixed))
    del plus, minus
    rp.info('J301 A6/B6 -> U304 3/4 -> L301 1-4 -> U301.31 (D+);  J301 A7/B7 -> U304 1/6 -> L301 2-3 -> U301.30 (D-)')
    rp.info('U301 port 1 -> U302 (leaf A), port 2 -> U303 (leaf B); leaf A ports 1-4 -> T1-T4, leaf B ports 1-4 -> T5-T8')
    rp.info(f'{n_ok} of 16 tuner data lines end on the right RTL2832U pin; every hub-to-hub and hub-to-tuner '
            f'net has exactly two pins; no net mixes D+ and D-')


def check_rf(nl, rp):
    rp.head('6  RF distribution')
    star = '/RF/RF_STAR'
    want = {(f'R{10 + k}', '1') for k in CELLS} | {('L8', '2'), ('R19', '1')}
    rp.check(nl.pins(star) == want, 'RF_STAR = L8, the eight branch resistors and the bleed R19',
             str(sorted(nl.pins(star) ^ want)))
    for k in CELLS:
        r = f'R{10 + k}'
        rp.check(nl.comp[r]['value'] == '75R' and not nl.comp[r]['dnp'], f'{r} is a fitted 75R', nl.comp[r]['value'])
        cells_on = {nl.comp[ref]['sheet'] for ref, _ in nl.pins(f'RF_T{k}') if nl.comp[ref]['sheet'] != '/RF/'}
        rp.check(cells_on == {f'/T{k}/'}, f'RF_T{k} reaches exactly cell T{k}', str(cells_on))
        # inside the cell: C1 - (D1 clamp) - C2 - L1 - tuner pin 24
        c1, d1, c2, l1, u1 = (f'{p}{cell(k, n)}' for p, n in (('C', 1), ('D', 1), ('C', 2), ('L', 1), ('U', 1)))
        a = nl.net(c1, '2')
        rp.check(nl.pins(a) == {(c1, '2'), (d1, '3'), (c2, '1')}, f'T{k}: C1 - D1 - C2 node', str(sorted(nl.pins(a))))
        rp.check(nl.net(d1, '1') == 'GND' and nl.net(d1, '2') == 'GND', f'T{k}: BAV99 clamp to GND')
        rp.check(nl.net(c2, '2') == nl.net(l1, '1') and nl.net(l1, '2') == nl.net(u1, '24')
                 and nl.func(u1, '24') == 'RF_In', f'T{k}: C2 - L1 - R860 pin 24 RF_In')
    rp.check(nl.net('R19', '2') == 'GND' and nl.comp['R19']['value'] == '10k', 'R19 10k bleeds RF_STAR to GND (ruling R3)')
    # chain from the connector to the star: no shorts between stages, antenna DC feed absent
    chain = [('J1', '1'), ('C1', '1'), ('C1', '2'), ('C2', '1'), ('C4', '2'), ('U1', '1'), ('U1', '3'), ('C9', '1'),
             ('C9', '2'), ('L6', '1'), ('L8', '2')]
    nets = [nl.net(*p) for p in chain]
    rp.check(nets[0] == nets[1] and nets[2] == nets[3] and nets[4] == nets[5] and nets[6] == nets[7]
             and nets[8] == nets[9] and nets[10] == star, 'RF chain J1 - C1 - C2 .. C4 - U1 - C9 - L6 .. L8 - star',
             str(nets))
    rp.check(len(set(nets)) == 6, 'RF chain stages are distinct nets', str(nets))
    rp.info('RF_STAR carries L8, R19 and R11..R18 only; each RF_Tk = one 75R star resistor + C1 of cell k; '
            'inside each cell C1 - BAV99 - C2 - L1 - R860 pin 24')


def check_books(nl, rp):
    rp.head('7  Book-keeping')
    bad = []
    for ref, c in nl.comp.items():
        top = '/' + c['sheet'].strip('/').split('/')[0] + '/'
        lo, hi = RANGES.get(top, (0, -1))
        if not lo <= int(re.search(r'\d+$', ref).group()) <= hi:
            bad.append(f'{ref} on {c["sheet"]}')
    rp.check(not bad, 'references outside the range of their sheet (ARCHITECTURE section 4)', ', '.join(bad[:10]))
    nofield = [r for r, c in nl.comp.items() if 'LCSC' not in c['fields'] or 'MPN' not in c['fields']
               or not c['value'] or not c['footprint']]
    rp.check(not nofield, 'symbols without Value / Footprint / LCSC / MPN fields', ', '.join(nofield[:10]))
    noc = sorted(r for r, c in nl.comp.items() if not c['fields'].get('LCSC') and not c['dnp'] and not c['nobom'])
    rp.check(not noc, 'fitted BOM parts without a C-number', ', '.join(noc))
    nobom = sorted(r for r, c in nl.comp.items() if c['nobom'])
    rp.check(all(kind(r) in ('TP', 'H', 'FID') for r in nobom), 'only test pads, holes and fiducials are excluded from the BOM',
             ', '.join(r for r in nobom if kind(r) not in ('TP', 'H', 'FID')))
    dnp = {r for r, c in nl.comp.items() if c['dnp']}
    rp.check(dnp == DNP_EXPECTED, 'DNP list', f'unexpected {sorted(dnp - DNP_EXPECTED)}, missing {sorted(DNP_EXPECTED - dnp)}')
    # eight identical cells: same parts, same connectivity after renaming
    def signature(k):
        comps = sorted((re.sub(r'1%d(\d\d)$' % k, r'#\1', r), c['value'], c['footprint'], c['dnp'], c['fields'].get('LCSC'))
                       for r, c in nl.comp.items() if c['sheet'] == f'/T{k}/')
        nets = []
        for name, nodes in nl.nets.items():
            mine = [(re.sub(r'1%d(\d\d)$' % k, r'#\1', r), p) for r, p, _, _ in nodes if nl.comp[r]['sheet'] == f'/T{k}/']
            if mine:
                name = 'unconnected' if name.startswith('unconnected-') else name
                nets.append((re.sub(r'(?<=[_/])T%d(?![0-9])|(?<=PWR_EN_)%d$' % (k, k), 'T#', name), tuple(sorted(mine))))
        return comps, sorted(nets)
    ref_sig = signature(1)
    for k in CELLS:
        rp.check(signature(k) == ref_sig, f'cell T{k} is identical to T1 (parts, values, C-numbers, connectivity)')
    per_sheet = collections.Counter('/' + c['sheet'].strip('/').split('/')[0] + '/' for c in nl.comp.values())
    rp.info(f'{len(nl.comp)} components: ' + ', '.join(f'{s.strip("/")} {n}' for s, n in sorted(per_sheet.items())))
    rp.info(f'{len(dnp)} DNP parts as expected (6 per cell: C15 C22 R4 R8 R22 U3; D3 R3 R5 C435); '
            f'{len(nobom)} non-BOM items (test pads, holes, fiducials); cells T2..T8 identical to T1')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('netlist', nargs='?', default=str(HERE.parent.parent / 'kicad' / 'out' / 'octotuner.net'))
    ap.add_argument('--report', help='also write the report to this file')
    ap.add_argument('--list', action='store_true', help='list every two-pin net pattern')
    a = ap.parse_args(argv)
    nl = Netlist(a.netlist)
    rp = Report()
    rp.lines.append(f'OctoTuner netlist sanity check: {Path(a.netlist).name}, {len(nl.comp)} components, {len(nl.nets)} nets, '
                    f'{len(nl.at)} pins')
    check_power(nl, rp)
    check_single(nl, rp)
    check_two(nl, rp, a.list)
    check_cell_ports(nl, rp)
    check_usb(nl, rp)
    check_rf(nl, rp)
    check_books(nl, rp)
    rp.lines.append('')
    rp.lines.append(f'{rp.ok} checks ok, {rp.failed} failed: ' + ('ALL CHECKS PASSED' if not rp.failed else 'FAILED'))
    text = '\n'.join(rp.lines) + '\n'
    sys.stdout.write(text)
    if a.report:
        Path(a.report).write_text(text, encoding='utf-8')
    return 1 if rp.failed else 0


if __name__ == '__main__':
    sys.exit(main())
