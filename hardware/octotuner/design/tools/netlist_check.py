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
  8  the audit rulings S11-S17 of docs/ARCHITECTURE.md section 8, pin by pin: ESD clamp rail off VBUS_UP, root
     strap network 2.2 k / 22 k, root OCS_N pull-ups, stagger capacitors and the 1 nF at every LDO EN pin,
     BUCK2 feedback = 5.50 V +-0.05 V, fan link and silkscreen text, the nine 1.0 mm test pads
  9  the RF rulings S18 / S19: series site L9 (13 nH, Murata land) between C1 and the D1 / R2 / C2 node, the three
     antenna-side nets pin by pin, high-pass values unchanged, U1 on the plain three-land footprint.  For S19 the
     check also opens the footprint file the netlist names for U1 (lib/octo_rf.pretty): the EP_VIAS field with
     seven positions lives there, not in the netlist
 10  the layout-review ruling V10 (docs/ARCHITECTURE.md section 12): one 1.0 mm bare test pad TP1k01 on +3V3_Tk in
     every cell (the net of the LDO output U1k04 pin 1 and its capacitors C1k44 / C1k45), and two 1.0 mm GND pads
     TP413 / TP414 on the Power sheet with their 'Place' fields; the pads use the S17 footprint, which has no paste
     layer (the stock footprint file is opened), carry no BOM line and are not DNP; the complete test-pad list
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
    put('U304', (5,), '/USB/ESD_VCLAMP')                      # ruling S11: clamp rail, NOT VBUS_UP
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
    put('U403', (6,), '/Power/RF5V/+5V5_F', '/Power/RF5V/B2_SW')    # net renamed by ruling S15 (5.52 V)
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
    'USB2514BI': {'19': 'root OCS_N3, port disabled, internal pull-up', '21': 'root OCS_N4, port disabled',
                  '18': 'root PRTPWR3, port disabled', '20': 'root PRTPWR4, port disabled'},   # OCS_N1/2: ruling S13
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
STAGGER = {1: None, 2: '100n', 3: '220n', 4: '470n'}                        # leaf port -> stagger capacitor, ruling S14
CELL_EN_CAP = (46, '1n')                                                    # cell part number and value at the LDO EN pin, S14
# ruling S17: 1.0 mm test pads, reference -> net
TEST_PADS = {'TP301': 'VBUS_UP', 'TP302': '/USB/VBUS_OK', 'TP303': '/USB/HUB_RST_N', 'TP304': '/USB/LEAFA_EN',
             'TP305': '/USB/LEAFB_EN', 'TP381': 'PWR_EN_1', 'TP384': 'PWR_EN_4', 'TP385': 'PWR_EN_5', 'TP388': 'PWR_EN_8'}
PAD_OF_NET = {net: ref for ref, net in TEST_PADS.items()}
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
        if r not in nl.nets:                                # reported above as a pin on the wrong net
            continue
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
        c_en = f'C{cell(k, CELL_EN_CAP[0])}'
        want = {(ldo, '4'), (f'R{380 + k}', '2'), (c_en, '1')}      # LDO EN, series resistor, 1 nF in the cell (S14)
        if port > 1:
            want.add((f'C{380 + k}', '1'))                 # stagger capacitor, none on port 1 (rulings U3, S14)
        if f'PWR_EN_{k}' in PAD_OF_NET:
            want.add((PAD_OF_NET[f'PWR_EN_{k}'], '1'))     # test pad on the first and last port of each leaf (S17)
        rp.check(nl.pins(f'PWR_EN_{k}') == want, f'PWR_EN_{k}', str(sorted(nl.pins(f'PWR_EN_{k}') ^ want)))
        rp.check(nl.func(ldo, '4') == 'EN', f'{ldo}.4 is the LDO enable pin', nl.func(ldo, '4'))
        # the other end of the series resistor is this cell's PRTPWR pin on the right leaf hub
        prt = {1: '12', 2: '16', 3: '18', 4: '20'}[port]
        rp.check(nl.net(f'R{380 + k}', '1') == nl.net(leaf, prt) and f'PRTPWR{port}' in nl.func(leaf, prt),
                 f'PWR_EN_{k} is driven from {leaf} PRTPWR{port}', f'{nl.net(f"R{380 + k}", "1")} / {nl.net(leaf, prt)}')
        rp.check(nl.net(f'R{390 + k}', '1') == nl.net(leaf, prt) and nl.net(f'R{390 + k}', '2') == 'GND',
                 f'R{390 + k} pulls {leaf} PRTPWR{port} (BC_EN strap) to GND at the hub pin')
        if port > 1:
            c = f'C{380 + k}'
            rp.check(c in nl.comp and nl.comp[c]['value'] == STAGGER[port] and nl.net(c, '2') == 'GND',
                     f'stagger capacitor {c} = {STAGGER[port]} to GND (ruling S14)', nl.comp.get(c, {}).get('value', 'missing'))
        else:
            rp.check(f'C{380 + k}' not in nl.comp, f'port 1 of {leaf} has no stagger capacitor')
        rp.check(c_en in nl.comp and nl.comp[c_en]['value'] == CELL_EN_CAP[1] and nl.net(c_en, '2') == 'GND'
                 and not nl.comp[c_en]['dnp'], f'{c_en} = {CELL_EN_CAP[1]} from {ldo}.4 (EN) to GND, fitted (ruling S14)',
                 nl.comp.get(c_en, {}).get('value', 'missing'))
        rp.check(nl.comp[f'R{380 + k}']['value'] == '100k' and nl.comp[f'R{390 + k}']['value'] == '10k',
                 f'PWR_EN_{k} series 100k / strap pull-down 10k at the hub pin')
        # VMID and GND enter the cell as global nets
        fb7 = f'FB{cell(k, 7)}'
        rp.check('VMID' in (nl.net(fb7, '1'), nl.net(fb7, '2')), f'{fb7} connects cell {k} to VMID')
    rp.info('RF_IN, USB_DP, USB_DM, PWR_EN of T1..T8 each end on exactly the expected partner pins; '
            'VMID enters each cell through its FB7; stagger capacitors none / 100n / 220n / 470n per leaf, '
            '1n at every LDO EN pin')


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
    # ruling B2 (ARCHITECTURE section 11): D+ on winding B (2 -> 3), D- on winding A (1 -> 4); both lines enter on
    # the 1/2 side and leave on the 3/4 side (common-mode, no winding reversed)
    for sign, jpins, esd, lin, lout, hub_pin, fn in (('P', j_p, {'3', '4'}, '2', '3', '31', 'USBDP_UP'),
                                                     ('N', j_n, {'1', '6'}, '1', '4', '30', 'USBDM_UP')):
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
    rp.check(nl.net('L301', '2') == nl.net('J301', 'A6') and nl.net('L301', '1') == nl.net('J301', 'A7'),
             'B2: L301 inputs on the 1/2 side (D+ pin 2, D- pin 1), outputs on the 3/4 side',
             f"L301.2 {nl.net('L301', '2')}, L301.1 {nl.net('L301', '1')}")
    rp.info('J301 A6/B6 -> U304 3/4 -> L301 2-3 -> U301.31 (D+);  J301 A7/B7 -> U304 1/6 -> L301 1-4 -> U301.30 (D-)'
            '  (L301 windings per ruling B2)')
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
    # (ruling S18: the series site L9 sits between C1 and C2, so the chain has one more stage)
    chain = [('J1', '1'), ('C1', '1'), ('C1', '2'), ('L9', '1'), ('L9', '2'), ('C2', '1'), ('C4', '2'), ('U1', '1'),
             ('U1', '3'), ('C9', '1'), ('C9', '2'), ('L6', '1'), ('L8', '2')]
    nets = [nl.net(*p) for p in chain]
    rp.check(all(nets[i] == nets[i + 1] for i in range(0, 12, 2)) and nets[12] == star,
             'RF chain J1 - C1 - L9 - C2 .. C4 - U1 - C9 - L6 .. L8 - star', str(nets))
    rp.check(len(set(nets)) == 7 and None not in nets, 'RF chain stages are distinct nets', str(nets))
    rp.info('RF_STAR carries L8, R19 and R11..R18 only; each RF_Tk = one 75R star resistor + C1 of cell k; '
            'inside each cell C1 - BAV99 - C2 - L1 - R860 pin 24')


def check_rf_rulings(nl, rp):
    """Rulings S18 (series compensation site in the antenna path) and S19 (U1 footprint, ground vias as a field)."""
    rp.head('9  RF rulings S18 / S19 (docs/ARCHITECTURE.md section 8)')
    c = nl.comp
    murata = 'octo_rf:L_Murata_LQW15AN_0402'
    # ---- S18: J1 / GDT1 / R1 / C1 | C1 - L9 | L9 / D1 / R2 / C2
    ant, dcb, b = nl.net('J1', '1'), nl.net('C1', '2'), nl.net('L9', '2')
    want = {('J1', '1'), ('GDT1', '1'), ('R1', '1'), ('C1', '1')}
    rp.check(nl.pins(ant) == want, 'S18: the antenna net carries J1.1, GDT1.1, R1.1 and C1.1 only', str(sorted(nl.pins(ant) ^ want)))
    rp.check(nl.pins(dcb) == {('C1', '2'), ('L9', '1')}, 'S18: L9 pin 1 is alone with C1 pin 2 (series site right after the DC block)',
             str(sorted(nl.pins(dcb))))
    want = {('L9', '2'), ('D1', '1'), ('R2', '1'), ('C2', '1')}
    rp.check(nl.pins(b) == want, 'S18: L9 pin 2 feeds D1, R2 and C2 only', str(sorted(nl.pins(b) ^ want)))
    rp.check(len({ant, dcb, b}) == 3 and 'GND' not in (ant, dcb, b), 'S18: three distinct nets, none of them GND', str((ant, dcb, b)))
    rp.check(all(nl.net(r, '2') == 'GND' for r in ('GDT1', 'R1', 'D1', 'R2')), 'S18: GDT1, R1, D1 and R2 return to GND')
    l9 = c.get('L9', {'value': '', 'footprint': '', 'dnp': True, 'fields': {}, 'sheet': ''})
    rp.check(l9['sheet'] == '/RF/' and not l9['dnp'], 'S18: L9 exists on the RF sheet and is fitted')
    rp.check(l9['footprint'] == murata, 'S18: L9 sits on the Murata LQW15AN land (a wire-wound 0402 fits)', l9['footprint'])
    rp.check(l9['value'] == '13nH' and l9['fields'].get('LCSC') == 'C341684' and l9['fields'].get('MPN') == 'LQW15AN13NG00D',
             'S18: L9 = 13 nH LQW15AN13NG00D, C341684 (value from antenna_match.py)',
             f"{l9['value']} {l9['fields'].get('MPN')} {l9['fields'].get('LCSC')}")
    hp = {'C2': '22p', 'L2': '30nH', 'C3': '10p', 'L3': '30nH', 'C4': '47p'}
    rp.check(all(c[r]['value'] == v and not c[r]['dnp'] for r, v in hp.items()),
             'S18: high-pass values of variant VU unchanged (22p / 30nH / 10p / 30nH / 47p)', str({r: c[r]['value'] for r in hp}))
    rp.check(c['R4']['value'] == '0R' and not c['R4']['dnp'] and c['R3']['dnp'] and c['R5']['dnp'],
             'S18: pi-pad at 0 dB (R4 link fitted, R3 / R5 not fitted), as simulated')
    # ---- S19: plain three-land footprint, vias as a field of the footprint
    fpn = c['U1']['footprint']
    rp.check(fpn == 'octo_rf:SOT-89-3_MiniCircuits_DF782', 'S19: U1 uses the plain three-land DF782 footprint', fpn)
    gv = sorted(r for r, v in c.items() if 'GndVias' in v['footprint'])
    rp.check(not gv, 'S19: no part uses a footprint with ground vias as pads', str(gv))
    rp.check({p for r, p in nl.at if r == 'U1'} == {'1', '2', '3'} and nl.net('U1', '2') == 'GND',
             'S19: U1 has pins 1, 2, 3; pin 2 (lead + tab) on GND')
    lib = HERE.parent.parent / 'lib' / 'octo_rf.pretty'
    mod = lib / (fpn.split(':')[-1] + '.kicad_mod')
    txt = mod.read_text(encoding='utf-8') if mod.exists() else ''
    m = re.search(r'\(property "EP_VIAS" "([^"]*)"', txt)
    vias = [tuple(float(v) for v in xy.split(',')) for xy in m.group(1).split(';')] if m else []
    rp.check(len(vias) == 7 and len(set(vias)) == 7, 'S19: the footprint file carries EP_VIAS with seven distinct positions',
             m.group(1) if m else 'no EP_VIAS field')
    rp.check(len(re.findall(r'\(pad "', txt)) == 3, 'S19: the footprint file has three pad objects (no via pads)',
             str(len(re.findall(r'\(pad "', txt))))
    rp.check(not (lib / 'SOT-89-3_MiniCircuits_DF782_GndVias.kicad_mod').exists(), 'S19: the GndVias footprint is gone from the library')
    rp.info(f'{ant} = ' + ', '.join(f'{r}.{p}' for r, p in sorted(nl.pins(ant))) + f';  {dcb} = '
            + ', '.join(f'{r}.{p}' for r, p in sorted(nl.pins(dcb))) + f';  {b} = ' + ', '.join(f'{r}.{p}' for r, p in sorted(nl.pins(b))))
    rp.info(f"L9 {l9['value']} {l9['fields'].get('MPN')} {l9['fields'].get('LCSC')} on {l9['footprint']};  U1 on {fpn}, "
            f"EP_VIAS = {m.group(1) if m else '-'}")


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


def ohms(value):
    """'47k' -> 47000.0, '2k2' -> 2200.0, '100R' -> 100.0, '0R' -> 0.0, '1M' -> 1e6."""
    m = re.fullmatch(r'(\d+)([RkM])(\d*)', value)
    if not m:
        raise ValueError(f'not a resistor value: {value!r}')
    return float(f'{m.group(1)}.{m.group(3) or 0}') * {'R': 1.0, 'k': 1e3, 'M': 1e6}[m.group(2)]


def check_rulings(nl, rp):
    rp.head('8  Audit rulings S11-S17 (docs/ARCHITECTURE.md section 8)')

    def val(ref):
        return nl.comp[ref]['value'] if ref in nl.comp else 'missing'

    def fitted(ref, value):
        return ref in nl.comp and nl.comp[ref]['value'] == value and not nl.comp[ref]['dnp']

    def two(ref, a, b):
        """Two-pin part ``ref`` sits between nets a and b (either way round)."""
        return {nl.net(ref, '1'), nl.net(ref, '2')} == {a, b}

    def show(net):
        return f'{net} = ' + ', '.join(f'{r}.{p}' for r, p in sorted(nl.pins(net)))

    # ---- S11: the clamp rail of the ESD array is its own net; VBUS_UP carries the sense network only
    clamp = nl.net('U304', '5')
    rp.check(clamp != 'VBUS_UP', 'S11: U304 pin 5 (VBUS / clamp rail) is not on VBUS_UP', f'on {clamp}')
    rp.check(nl.func('U304', '5') == 'VBUS', 'S11: U304 pin 5 is the VBUS (clamp) pin of the USBLC6-2', nl.func('U304', '5'))
    rp.check(clamp is not None and nl.pins(clamp) == {('U304', '5'), ('C306', '1')},
             'S11: the clamp net carries U304.5 and C306.1 and nothing else', str(sorted(nl.pins(clamp))))
    rp.check(fitted('C306', '100n') and nl.net('C306', '2') == 'GND', 'S11: C306 = 100n from the clamp net to GND', val('C306'))
    vbus = {('J301', p) for p in ('A4', 'A9', 'B4', 'B9')} | {('C301', '1'), ('R307', '1'), ('R303', '1'), ('TP301', '1')}
    rp.check(nl.pins('VBUS_UP') == vbus, 'S11: VBUS_UP = J301 VBUS contacts, C301, R307, R303 and the test pad only',
             str(sorted(nl.pins('VBUS_UP') ^ vbus)))
    rp.check(not any(kind(r) in ('U', 'D', 'Q') for r, _ in nl.pins('VBUS_UP')), 'S11: no semiconductor on VBUS_UP')
    rp.check(fitted('R307', '22k') and nl.net('R307', '2') == 'GND' and fitted('C301', '1u 50V') and nl.net('C301', '2') == 'GND',
             'S11: R307 22k and C301 1u from VBUS_UP to GND (ruling U4)')
    sense = nl.net('R303', '2')
    rp.check(fitted('R303', '68k') and fitted('R304', '100k') and two('R304', sense, 'GND') and nl.net('U305', '2') == sense
             and nl.pins(sense) == {('R303', '2'), ('R304', '1'), ('C302', '1'), ('U305', '2')},
             'S11: sense divider R303 68k / R304 100k + C302 to U305.2, unchanged', str(sorted(nl.pins(sense))))
    rp.info(show(clamp) + ';  ' + show('VBUS_UP'))

    # ---- S12 and S13: root hub PRTPWR1/2 (BC_EN straps, leaf enables) and OCS_N1/2
    rail0 = nl.net('U301', '15')
    for prt, r_pd, r_ser, leaf, c_en, ocs, r_ocs, tp in (('12', 'R322', 'R324', 'U302', 'C321', '13', 'R326', 'TP304'),
                                                         ('16', 'R323', 'R325', 'U303', 'C322', '17', 'R327', 'TP305')):
        pin_net = nl.net('U301', prt)
        en = nl.net(leaf, '26')
        rp.check('PRTPWR' in nl.func('U301', prt) and 'BC_EN' in nl.func('U301', prt), f'S12: U301.{prt} is a PRTPWR / BC_EN pin')
        rp.check(pin_net is not None and nl.pins(pin_net) == {('U301', prt), (r_pd, '1'), (r_ser, '1')},
                 f'S12: U301.{prt} sees {r_pd} and {r_ser} only', str(sorted(nl.pins(pin_net))))
        rp.check(fitted(r_pd, '2k2') and two(r_pd, pin_net, 'GND'), f'S12: {r_pd} = 2k2 from U301.{prt} to GND (strap pull-down at the pin)',
                 val(r_pd))
        rp.check(fitted(r_ser, '22k') and two(r_ser, pin_net, en), f'S12: {r_ser} = 22k from U301.{prt} to the enable net of {leaf}',
                 val(r_ser))
        want = {(leaf, '26'), (leaf, '27'), (r_ser, '2'), (c_en, '1'), (tp, '1')}
        rp.check(nl.pins(en) == want and nl.func(leaf, '26') == 'RESET_N' and nl.func(leaf, '27') == 'VBUS_DET',
                 f'S12: {en} = {leaf} RESET_N + VBUS_DET, {r_ser}, {c_en}, {tp}', str(sorted(nl.pins(en) ^ want)))
        rp.check(fitted(c_en, '100n') and nl.net(c_en, '2') == 'GND', f'S12: {c_en} = 100n to GND at the leaf', val(c_en))
        if r_pd in nl.comp and r_ser in nl.comp:
            frac = ohms(val(r_pd)) / (ohms(val(r_pd)) + ohms(val(r_ser)))
            rp.check(3.6 * frac <= 0.4, f'S12: {c_en} charged to 3.6 V puts {3.6 * frac:.2f} V on U301.{prt} (limit 0.4 V, VIL 0.8 V)')
        ocs_net = nl.net('U301', ocs)
        rp.check(nl.func('U301', ocs) == f'OCS_N{1 if ocs == "13" else 2}' and ocs_net is not None
                 and nl.pins(ocs_net) == {('U301', ocs), (r_ocs, '2')} and fitted(r_ocs, '10k') and nl.net(r_ocs, '1') == rail0,
                 f'S13: U301.{ocs} {nl.func("U301", ocs)} has {r_ocs} = 10k to the root hub rail {rail0} and nothing else',
                 f'{ocs_net}: {sorted(nl.pins(ocs_net)) if ocs_net else None}')
        rp.info(f'{show(pin_net)};  {show(en)};  {show(ocs_net) if ocs_net else "U301." + ocs + " open"}')
    rp.check(rail0 == '/USB/Root/+3V3_HUB0', 'S13: the root hub rail is /USB/Root/+3V3_HUB0', str(rail0))

    # ---- S14: stagger capacitors per leaf port and 1 nF at every LDO EN pin (wiring: check 4)
    got = {k: val(f'C{380 + k}') for k in CELLS}
    want = {k: (STAGGER[k if k <= 4 else k - 4] or 'missing') for k in CELLS}
    rp.check(got == want, 'S14: stagger capacitors C382-C384, C386-C388 = 100n / 220n / 470n, none on ports 1 and 5',
             str({k: v for k, v in got.items() if v != want[k]}))
    en_caps = {k: val(f'C{cell(k, CELL_EN_CAP[0])}') for k in CELLS}
    rp.check(set(en_caps.values()) == {CELL_EN_CAP[1]}, f'S14: C{CELL_EN_CAP[0]} of every cell = {CELL_EN_CAP[1]}', str(en_caps))
    place = {nl.comp[f'C{cell(k, CELL_EN_CAP[0])}']['fields'].get('Place') for k in CELLS if f'C{cell(k, CELL_EN_CAP[0])}' in nl.comp}
    rp.check(place == {'at U4 pin 4'}, 'S14: the 1 nF capacitors carry the field Place = "at U4 pin 4"', str(place))
    rp.info('  '.join(f'PWR_EN_{k}: {got[k] if got[k] != "missing" else "-"} + {en_caps[k]}' for k in CELLS))

    # ---- S15: BUCK2 feedback divider read back from the netlist
    fb, pre = nl.net('U402', '8'), nl.net('L402', '2')
    rp.check(nl.func('U402', '8') == 'FB' and pre == '/Power/RF5V/+5V5_PRE', 'S15: U402.8 is FB; the pre-regulator net is +5V5_PRE',
             f'{nl.func("U402", "8")}, {pre}')
    rp.check(not [n for n in nl.nets if '5V8' in n or '6V2' in n], 'S15: no net name states the superseded voltage (5V8, 6V2)',
             str([n for n in nl.nets if '5V8' in n or '6V2' in n]))
    lower = [r for r, _ in nl.pins(fb) if kind(r) == 'R' and two(r, fb, 'GND')]
    upper, node, seen = [], fb, set(lower)
    while node != pre and len(upper) < 4:                   # walk the series resistors from FB up to the output
        nxt = [r for r, _ in nl.pins(node) if kind(r) == 'R' and r not in seen and not nl.comp[r]['dnp']]
        if len(nxt) != 1:
            break
        seen.add(nxt[0])
        upper.append(nxt[0])
        node = nl.net(nxt[0], '1') if nl.net(nxt[0], '2') == node else nl.net(nxt[0], '2')
    ok = rp.check(len(lower) == 1 and node == pre and upper, 'S15: FB divider found: series resistors from +5V5_PRE to FB, one from FB to GND',
                  f'lower {lower}, upper {upper}, ended on {node}')
    if ok:
        rt, rb = sum(ohms(val(r)) for r in upper), ohms(val(lower[0]))
        vout = 0.8 * (1 + rt / rb)
        rp.check(5.45 <= vout <= 5.55, f'S15: 0.8 V x (1 + {rt / 1e3:g}k / {rb / 1e3:g}k) = {vout:.3f} V is 5.50 V +-0.05 V')
        vmax = 0.816 * (1 + rt * 1.01 / (rb * 0.99)) + 0.15e-6 * rt * 1.01
        vmin = 0.784 * (1 + rt * 0.99 / (rb * 1.01))
        rp.check(vmax < 5.8, f'S15: worst case {vmax:.3f} V (VFB 816 mV, 1 % resistors, FB leakage) stays below 5.8 V')
        rp.check(rb == 10e3 and 10e3 <= rt <= 300e3, 'S15: lower resistor 10k, upper leg 10k..300k (TPS62933 data sheet 9.3.4)',
                 f'{rb:g} / {rt:g}')
        fbt = [n for n in (nl.net(r, p) for r in upper for p in '12') if n not in (fb, pre)]
        rp.check(all(len(nl.pins(n)) == 2 for n in fbt), 'S15: nodes inside the upper leg carry the two resistors only', str(fbt))
        rp.check(all(nl.comp[r]['footprint'].endswith(('R_0402_1005Metric', 'R_0603_1608Metric')) for r in upper + lower),
                 'S15: feedback resistors are 0402 or 0603')
        rp.info(f'{pre.split("/")[-1]} - ' + ' - '.join(f'{r} {val(r)}' for r in reversed(upper)) + f' - U402.8 FB - {lower[0]} {val(lower[0])} - GND:  '
                f'{vout:.3f} V nominal, {vmin:.3f} .. {vmax:.3f} V (VFB 784..816 mV, resistors 1 %, FB leakage 0.15 uA)')
    rp.check(nl.net('FB402', '1') == pre and nl.net('FB402', '2') == nl.net('U403', '6') == '/Power/RF5V/+5V5_F'
             and nl.net('TP406', '1') == pre, 'S15: +5V5_PRE - FB402 - +5V5_F - U403.6; TP406 on +5V5_PRE')

    # ---- S16: fan header
    rp.check(fitted('R403', '0R') and nl.comp['R403']['footprint'] == 'Resistor_SMD:R_0805_2012Metric'
             and two('R403', 'VIN_PROT', '/Power/FAN_V'), 'S16: R403 = 0R in 0805 between VIN_PROT and FAN_V',
             f'{val("R403")} {nl.comp["R403"]["footprint"]}')
    rp.check(nl.comp['R403']['fields'].get('LCSC') == 'C17477', 'S16: R403 is C17477 (0805 jumper, 2 A)', nl.comp['R403']['fields'].get('LCSC'))
    silk = nl.comp['J402']['fields'].get('Silk')
    rp.check(silk == 'FAN = VIN (9-20 V)  1 = +  2 = -', 'S16: J402 field Silk = "FAN = VIN (9-20 V)  1 = +  2 = -"', repr(silk))
    rp.check(nl.pins('/Power/FAN_V') == {('R403', '2'), ('J402', '1')} and nl.net('J402', '2') == 'GND',
             'S16: J402.1 = FAN_V (R403 only), J402.2 = GND')
    rp.check('12V' not in nl.comp['J402']['value'], 'S16: the value of J402 does not promise 12 V', nl.comp['J402']['value'])
    rp.info(f'R403 {val("R403")} {nl.comp["R403"]["footprint"].split(":")[-1]} {nl.comp["R403"]["fields"].get("LCSC")};  J402 Silk = "{silk}"')

    # ---- S17: test pads
    for tp, net in sorted(TEST_PADS.items()):
        c = nl.comp.get(tp)
        rp.check(c is not None and nl.net(tp, '1') == net and c['footprint'] == 'TestPoint:TestPoint_Pad_D1.0mm' and c['nobom']
                 and not c['dnp'], f'S17: {tp} is a 1.0 mm non-BOM test pad on {net}',
                 'missing' if c is None else f'{nl.net(tp, "1")} {c["footprint"]} nobom={c["nobom"]}')
    usb_tps = sorted(r for r, c in nl.comp.items() if kind(r) == 'TP' and c['sheet'].startswith('/USB/'))
    rp.check(usb_tps == sorted(TEST_PADS), 'S17: the USB sheets carry exactly the nine test pads of the ruling', str(usb_tps))
    pair = re.compile(r'USB_T[1-8]_[PN]|/USB/(HUB[AB]|USB_UP|USB_CONN)_[PN]')
    on_pair = [(r, n) for r in nl.comp if kind(r) == 'TP' for n in [nl.net(r, '1')] if n and pair.fullmatch(n)]
    rp.check(not on_pair, 'S17: no test pad on a USB data pair', str(on_pair))
    rp.info(', '.join(f'{tp} = {net.split("/")[-1]}' for tp, net in sorted(TEST_PADS.items())))


# ruling V10: GND pads on the Power sheet, reference -> text the 'Place' field must contain
V10_GND_PADS = {'TP413': '(219, 62)', 'TP414': '(215, 40)'}
TP_FOOTPRINT = 'TestPoint:TestPoint_Pad_D1.0mm'          # the S17 pad
# every test pad / loop on the board after ruling V10, reference -> net
TEST_PADS_ALL = dict(TEST_PADS)
TEST_PADS_ALL.update({'TP401': 'VIN_JACK', 'TP402': '/Power/VIN_RP', 'TP403': 'VIN_PROT', 'TP404': 'VMID',
                      'TP405': '/Power/VMID_PG', 'TP406': '/Power/RF5V/+5V5_PRE', 'TP407': '+5V_RF', 'TP408': '+3V3',
                      'TP409': '/Power/B1_SW', 'TP410': 'GND', 'TP411': 'GND', 'TP412': 'GND', 'TP413': 'GND',
                      'TP414': 'GND', 'TP421': 'GND', 'TP422': 'GND', 'TP423': 'GND', 'TP424': 'GND'})
TEST_PADS_ALL.update({f'TP{cell(k, 1)}': f'+3V3_T{k}' for k in CELLS})


def check_v10(nl, rp):
    """Ruling V10: +3V3_Tk test pad in every cell, two more GND pads in the power zone."""
    rp.head('10  Layout-review ruling V10: test pads (docs/ARCHITECTURE.md section 12)')
    c = nl.comp
    mod = Path('/usr/share/kicad/footprints') / 'TestPoint.pretty' / (TP_FOOTPRINT.split(':')[1] + '.kicad_mod')
    txt = mod.read_text(encoding='utf-8') if mod.exists() else ''
    pads = re.findall(r'\(pad "[^"]*" (\w+).*?\(layers ([^)]*)\)', txt, re.S)
    rp.check(len(pads) == 1 and pads[0][0] == 'smd' and 'F.Paste' not in pads[0][1] and 'F.Cu' in pads[0][1]
             and 'F.Mask' in pads[0][1], f'V10: {TP_FOOTPRINT} is one bare SMD pad on F.Cu + F.Mask, no paste layer',
             f'{mod}: {pads}')
    m = re.search(r'\(pad "1" smd circle.*?\(size ([\d.]+) ([\d.]+)\)', txt, re.S)
    rp.check(m is not None and float(m.group(1)) == float(m.group(2)) == 1.0, 'V10: the pad is 1.0 mm round (the S17 pad)',
             m.group(0)[:60] if m else 'no pad size')

    def bare(ref, net, sheet):
        x = c.get(ref)
        return rp.check(x is not None and nl.net(ref, '1') == net and x['footprint'] == TP_FOOTPRINT and x['nobom']
                        and not x['dnp'] and x['sheet'] == sheet and x['value'] == 'TP' and {p for r, p in nl.at if r == ref} == {'1'},
                        f'V10: {ref} is a 1.0 mm non-BOM test pad on {net} (sheet {sheet})',
                        'missing' if x is None else f"{nl.net(ref, '1')} {x['footprint']} nobom={x['nobom']} dnp={x['dnp']} {x['sheet']}")
    for k in CELLS:
        tp, ldo = f'TP{cell(k, 1)}', f'U{cell(k, 4)}'
        v33 = f'+3V3_T{k}'
        if not bare(tp, v33, f'/T{k}/'):
            continue
        rp.check(nl.net(ldo, '1') == v33 and 'OUT' in nl.func(ldo, '1'), f'V10: {v33} is the output of the cell LDO {ldo} (pin 1 OUT)',
                 f"{nl.net(ldo, '1')} {nl.func(ldo, '1')}")
        caps = {f'C{cell(k, 44)}', f'C{cell(k, 45)}'}
        rp.check(all(nl.net(r, '1') == v33 and nl.net(r, '2') == 'GND' and not c[r]['dnp'] for r in caps),
                 f'V10: the LDO output capacitors {", ".join(sorted(caps))} sit on {v33} (the pad goes beside them)')
        place = c[tp]['fields'].get('Place', '')
        rp.check('U1x04 output capacitor' in place, f"V10: {tp} field Place names the U1x04 output capacitor", repr(place))
    for tp, where in sorted(V10_GND_PADS.items()):
        if bare(tp, 'GND', '/Power/'):
            place = c[tp]['fields'].get('Place', '')
            rp.check(where in place, f'V10: {tp} field Place = about {where}', repr(place))
    tps = {r: nl.net(r, '1') for r in c if kind(r) == 'TP'}
    rp.check(tps == TEST_PADS_ALL, 'V10: the board carries exactly the expected test pads and loops',
             f'unexpected {sorted(set(tps) - set(TEST_PADS_ALL))}, missing {sorted(set(TEST_PADS_ALL) - set(tps))}, '
             f'other net {sorted(r for r in tps if r in TEST_PADS_ALL and tps[r] != TEST_PADS_ALL[r])}')
    rp.check(all(c[r]['nobom'] and not c[r]['dnp'] for r in tps if c[r]['footprint'].startswith('TestPoint:TestPoint_Pad')),
             'V10: every bare test pad is excluded from the BOM and is not DNP')
    rp.info(', '.join(f'TP{cell(k, 1)} = +3V3_T{k}' for k in CELLS) + '; TP413 / TP414 = GND; '
            f'{len(tps)} test pads and loops on the board')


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
    check_rulings(nl, rp)
    check_rf_rulings(nl, rp)
    check_v10(nl, rp)
    rp.lines.append('')
    rp.lines.append(f'{rp.ok} checks ok, {rp.failed} failed: ' + ('ALL CHECKS PASSED' if not rp.failed else 'FAILED'))
    text = '\n'.join(rp.lines) + '\n'
    sys.stdout.write(text)
    if a.report:
        Path(a.report).write_text(text, encoding='utf-8')
    return 1 if rp.failed else 0


if __name__ == '__main__':
    sys.exit(main())
