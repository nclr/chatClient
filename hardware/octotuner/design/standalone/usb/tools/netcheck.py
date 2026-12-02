#!/usr/bin/env python3
"""Independent check of the USB netlist that KiCad exported (not of the Python model).

usage: netcheck.py <file.net>          (kicad-cli sch export netlist --format kicadsexpr)

Reads the netlist with its own small S-expression reader and proves, from the KiCad file alone:
 1. every pin of U301/U302/U303 sits on the net the datasheet function demands (table printed);
 2. the D+ / D- chain from the USB-C contacts to every tuner port has no polarity swap;
 3. every strap pin sees the resistor(s) and level the strap tables of DS00001692E demand
    (CFG_SEL = 00, NON_REM = 10 / 11, PRT_DIS on root ports 3 and 4 only, BC_EN = 0 everywhere);
 4. rulings U2 / U3 (as re-ruled by S2) and S11-S14, S17: OCS_N pull-ups (leaves, root ports 1 / 2), 10 k strap
    pull-down at each leaf PRTPWR pin, 100 k series to PWR_EN_n, stagger capacitors none / 100 n / 220 n / 470 n,
    root strap network 2.2 k / 22 k, ESD clamp rail off VBUS_UP, test pads.
The 1 nF at each LDO EN pin (S14) is inside the tuner cell and therefore not in this standalone netlist; the
board-level check is design/tools/netlist_check.py.
Exit code 1 if any check fails.
"""
import re
import sys


def parse(text):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    pos = 0

    def rd():
        nonlocal pos
        t = tok[pos]
        pos += 1
        if t == '(':
            lst = []
            while tok[pos] != ')':
                lst.append(rd())
            pos += 1
            return lst
        return t[1:-1].replace('\\"', '"') if t.startswith('"') else t
    return rd()


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def load(path):
    tree = parse(open(path, encoding='utf-8').read())
    comps = {}
    for c in find(find(tree, 'components')[0], 'comp'):
        ref = find(c, 'ref')[0][1]
        comps[ref] = find(c, 'value')[0][1]
    nets, pin_net, pin_fn = {}, {}, {}
    for n in find(find(tree, 'nets')[0], 'net'):
        name = find(n, 'name')[0][1]
        for nd in find(n, 'node'):
            ref, pin = find(nd, 'ref')[0][1], find(nd, 'pin')[0][1]
            fn = find(nd, 'pinfunction')
            nets.setdefault(name, []).append((ref, pin))
            pin_net[(ref, pin)] = name
            pin_fn[(ref, pin)] = fn[0][1] if fn else ''
    return comps, nets, pin_net, pin_fn


FAIL = []


def check(ok, msg):
    print(('  [ok]   ' if ok else '  [FAIL] ') + msg)
    if not ok:
        FAIL.append(msg)


def main(path):
    comps, nets, pin_net, pin_fn = load(path)
    net = lambda ref, pin: pin_net.get((ref, str(pin)))
    short = lambda n: n.rsplit('/', 1)[-1] if n else str(n)

    def others(ref, pin):
        return sorted(f'{r}.{p}' for r, p in nets[net(ref, pin)] if (r, str(p)) != (ref, str(pin)))

    def two_pin_to(ref, pin, prefix):
        """Two-pin parts with reference ``prefix`` on the net of ref.pin: [(part, value, net on its other pin)]."""
        out = []
        for r, p in nets[net(ref, pin)]:
            if re.fullmatch(prefix + r'\d+', r):
                other = '2' if p == '1' else '1'
                out.append((r, comps[r], pin_net[(r, other)]))
        return sorted(out)

    hubs = {'U301': ('root', '/USB/Root/+3V3_HUB0'), 'U302': ('leaf A', '/USB/LeafA/+3V3_HUB1'),
            'U303': ('leaf B', '/USB/LeafB/+3V3_HUB2')}

    print('1. Hub pin table as KiCad netlisted it (pin, function from the symbol, net)')
    for u, (role, rail) in hubs.items():
        print(f'  {u} ({role}, {comps[u]})')
        for pin in range(1, 38):
            n = net(u, pin)
            print(f'    {pin:>2} {pin_fn[(u, str(pin))]:28s} {n}')
        check(all(net(u, p) == rail for p in (5, 10, 15, 23, 29, 36)), f'{u}: supply pins 5, 10, 15, 23, 29, 36 on {rail}')
        check(net(u, 37) == 'GND' and net(u, 11) == 'GND', f'{u}: exposed pad 37 (VSS) and TEST 11 on GND')
        caps = [c for c, v, o in two_pin_to(u, 5, 'C') if o == 'GND']
        check(len(caps) == 7, f'{u}: rail has 6 x 100n + 1 x 10u to GND ({[(c, comps[c]) for c in caps]})')
        beads = two_pin_to(u, 5, 'FB')
        check(len(beads) == 1 and beads[0][2] == '+3V3', f'{u}: rail fed from +3V3 through one bead {beads}')
        for pin, val in ((14, '100n'), (34, '100n')):
            got = two_pin_to(u, pin, 'C')
            check(len(nets[net(u, pin)]) == 2 and got and got[0][1:] == (val, 'GND'),
                  f'{u}: pin {pin} {pin_fn[(u, str(pin))]} -> {got} only')
        got = two_pin_to(u, 35, 'R')
        check(len(nets[net(u, 35)]) == 2 and got[0][1:] == ('12k', 'GND'), f'{u}: pin 35 RBIAS -> {got} only')
        for pin in (33, 32):
            y = [r for r, p in nets[net(u, pin)] if r.startswith('Y')]
            c = two_pin_to(u, pin, 'C')
            rr = two_pin_to(u, pin, 'R')
            check(len(y) == 1 and len(c) == 1 and c[0][1:] == ('18p', 'GND') and not rr and len(nets[net(u, pin)]) == 3,
                  f'{u}: pin {pin} {pin_fn[(u, str(pin))]} -> crystal {y}, {c}, no resistor (ruling U1)')
        yref = [r for r, p in nets[net(u, 33)] if r.startswith('Y')][0]
        check(pin_net[(yref, '1')] == net(u, 33) and pin_net[(yref, '3')] == net(u, 32)
              and pin_net[(yref, '2')] == 'GND' and pin_net[(yref, '4')] == 'GND',
              f'{u}: {yref} pads 1 / 3 = crystal on XTALIN / XTALOUT, pads 2 and 4 (lid) on GND')

    print('2. D+ / D- polarity, traced through the exported netlist')
    P, N = net('J301', 'A6'), net('J301', 'A7')
    check(pin_fn[('J301', 'A6')] == 'D+' and pin_fn[('J301', 'B6')] == 'D+' and net('J301', 'B6') == P,
          f'J301 A6 and B6 (D+) tied: {P}')
    check(pin_fn[('J301', 'A7')] == 'D-' and pin_fn[('J301', 'B7')] == 'D-' and net('J301', 'B7') == N and N != P,
          f'J301 A7 and B7 (D-) tied: {N}')
    check(net('U304', 3) == P and net('U304', 4) == P, 'U304 I/O2 (pins 3 + 4) on the D+ line')
    check(net('U304', 1) == N and net('U304', 6) == N, 'U304 I/O1 (pins 1 + 6) on the D- line')
    clamp = net('U304', 5)
    check(net('U304', 2) == 'GND' and clamp == '/USB/ESD_VCLAMP' and sorted(nets[clamp]) == [('C306', '1'), ('U304', '5')]
          and comps['C306'] == '100n' and pin_net[('C306', '2')] == 'GND',
          f'U304 pin 2 GND; pin 5 on its own net {clamp} with C306 100n to GND only, NOT on VBUS_UP (ruling S11)')
    # ruling B2 (ARCHITECTURE section 11): D+ on winding B (2 -> 3), D- on winding A (1 -> 4)
    check(net('L301', 2) == P and net('L301', 1) == N, 'L301 terminals 2 / 1 = connector side D+ / D- (ruling B2)')
    up_p, up_n = net('L301', 3), net('L301', 4)
    check(net('U301', 31) == up_p and pin_fn[('U301', '31')] == 'USBDP_UP',
          f'L301 terminal 3 (winding 2-3, D+) -> U301.31 USBDP_UP: {up_p}')
    check(net('U301', 30) == up_n and pin_fn[('U301', '30')] == 'USBDM_UP',
          f'L301 terminal 4 (winding 1-4, D-) -> U301.30 USBDM_UP: {up_n}')
    for leaf, dm, dp in (('U302', 1, 2), ('U303', 3, 4)):
        check(net('U301', dp) == net(leaf, 31) and 'USBDP_DN' in pin_fn[('U301', str(dp))]
              and pin_fn[(leaf, '31')] == 'USBDP_UP' and len(nets[net(leaf, 31)]) == 2,
              f'U301.{dp} {pin_fn[("U301", str(dp))]} -> {leaf}.31 USBDP_UP only: {net(leaf, 31)}')
        check(net('U301', dm) == net(leaf, 30) and 'USBDM_DN' in pin_fn[('U301', str(dm))]
              and pin_fn[(leaf, '30')] == 'USBDM_UP' and len(nets[net(leaf, 30)]) == 2,
              f'U301.{dm} {pin_fn[("U301", str(dm))]} -> {leaf}.30 USBDM_UP only: {net(leaf, 30)}')
    port = {1: (1, 2, 12, 13), 2: (3, 4, 16, 17), 3: (6, 7, 18, 19), 4: (8, 9, 20, 21)}     # D-, D+, PRTPWR, OCS_N
    tuner = {('U302', k): k for k in port}
    tuner.update({('U303', k): k + 4 for k in port})
    for (u, k), t in sorted(tuner.items(), key=lambda kv: kv[1]):
        dm, dp, _, _ = port[k]
        check(net(u, dp) == f'USB_T{t}_P' and f'USBDP_DN{k}' in pin_fn[(u, str(dp))]
              and net(u, dm) == f'USB_T{t}_N' and f'USBDM_DN{k}' in pin_fn[(u, str(dm))],
              f'{u} port {k}: pin {dp} {pin_fn[(u, str(dp))].split("/")[0]} = {net(u, dp)}, '
              f'pin {dm} {pin_fn[(u, str(dm))].split("/")[0]} = {net(u, dm)}')
        check(not two_pin_to(u, dp, 'R') and not two_pin_to(u, dm, 'R') and not two_pin_to(u, dp, 'C'),
              f'{u} port {k}: no series or pull part on the pair')

    print('3. Strap pins (resistor, where its other end goes -> level at reset)')

    def level(u, pin, rail):
        """Strap level from the DC paths at the pin: 1 if a resistor goes to the rail, 0 if resistors go to GND only.
        An LED branch conducts no current below its forward voltage and is reported, not counted."""
        rs = two_pin_to(u, pin, 'R')
        direct = [(r, v) for r, v, o in rs if o in (rail, 'GND')]
        ups = [(r, v) for r, v, o in rs if o == rail]
        dns = [(r, v) for r, v, o in rs if o == 'GND']
        led = [(r, v, short(o)) for r, v, o in rs if o not in (rail, 'GND')]
        lv = 1 if ups and not dns else 0 if dns and not ups else None if direct else 'int'
        return lv, ups, dns, led

    for u, (role, rail) in hubs.items():
        exp = {'U301': {22: 1, 28: 0, 24: 0, 25: 0}}.get(u, {22: 1, 28: 1, 24: 0, 25: 0})
        want_r = {22: '47k', 28: '47k', 24: '10k', 25: '47k'}
        for pin in (25, 24, 22, 28):
            lv, ups, dns, led = level(u, pin, rail)
            check(lv == exp[pin] and (ups + dns)[0][1] == want_r[pin] and len(ups + dns) == 1,
                  f'{u} pin {pin} {pin_fn[(u, str(pin))]}: {"up " + str(ups) if ups else "down " + str(dns)} -> {lv}'
                  + (f'; LED branch via {led}' if led else ''))
        print(f'         => {u} ({role}): CFG_SEL[1:0] = {exp[25]}{exp[24]}, NON_REM[1:0] = {exp[22]}{exp[28]}')
        for pin in (6, 7, 8, 9):
            lv, ups, dns, led = level(u, pin, rail)
            if u == 'U301':
                check(lv == 1 and ups[0][1] == '10k' and len(nets[net(u, pin)]) == 2,
                      f'U301 pin {pin} {pin_fn[(u, str(pin))]}: {ups} to the hub rail, nothing else -> port disabled')
            else:
                check(lv == 'int' and not led, f'{u} pin {pin} {pin_fn[(u, str(pin))]}: no strap resistor (port in use)')
        for pin in (1, 2, 3, 4):
            lv, ups, dns, led = level(u, pin, rail)
            check(lv == 'int' and not led, f'{u} pin {pin} {pin_fn[(u, str(pin))]}: no strap resistor (port in use)')
        for pin in (12, 16, 18, 20):
            n = net(u, pin)
            if n is None or n.startswith('unconnected-'):
                check(u == 'U301' and pin in (18, 20), f'{u} pin {pin} {pin_fn[(u, str(pin))]}: open (internal pull-down) -> BC_EN = 0')
                continue
            lv, ups, dns, led = level(u, pin, rail)
            check(not ups, f'{u} pin {pin} {pin_fn[(u, str(pin))]}: no pull-up -> BC_EN = 0; '
                           f'pull-down {dns}, series {[(r, v, o) for r, v, o in led]}')
        for pin in (13, 17, 19, 21):
            n = net(u, pin)
            if u == 'U301' and pin in (19, 21):
                check(n is None or n.startswith('unconnected-'),
                      f'U301 pin {pin} {pin_fn[(u, str(pin))]}: open (internal pull-up, port disabled)')
            else:                                           # leaves: ruling U2; root OCS_N1 / OCS_N2: ruling S13
                got = two_pin_to(u, pin, 'R')
                check(len(nets[n]) == 2 and got and got[0][1:] == ('10k', rail),
                      f'{u} pin {pin} {pin_fn[(u, str(pin))]}: {got} only (ruling {"S13" if u == "U301" else "U2"})')

    print('4. Reset chain, branch enables, port power (rulings U3 / S2, U4, S11, S12, S14, S17)')
    rst = net('U301', 26)
    check(rst == net('U306', 2) and pin_fn[('U306', '2')] == '~{RESET}', f'U301.26 RESET_N = U306.2 RESET: {rst}')
    vok = net('U301', 27)
    check(vok == net('U305', 4), f'U301.27 VBUS_DET = U305.4 (Y): {vok}')
    check(('R305', '10k', vok) in two_pin_to('U301', 26, 'R') and ('C305', '100n', 'GND') in two_pin_to('U301', 26, 'C'),
          'HUB_RST_N: R305 10k to VBUS_OK, C305 100n to GND')
    sense = net('U305', 2)
    r = {x[0]: x for x in two_pin_to('U305', 2, 'R')}
    c = two_pin_to('U305', 2, 'C')
    check(r.get('R303', ())[1:] == ('68k', 'VBUS_UP') and r.get('R304', ())[1:] == ('100k', 'GND') and len(r) == 2
          and c == [('C302', '100n', 'GND')], f'{sense}: R303 68k to VBUS_UP, R304 100k and C302 100n to GND, nothing else')
    vb = sorted(nets['VBUS_UP'])
    r = [(x, comps[x]) for x, p in vb if x[0] in 'RC']
    other = sorted({x for x, p in vb} - {'J301', 'C301', 'R303', 'R307', 'TP301'})
    check(sorted(r) == [('C301', '1u 50V'), ('R303', '68k'), ('R307', '22k')] and pin_net[('R307', '2')] == 'GND' and not other,
          f'VBUS_UP carries only J301, test pad TP301 and {sorted(r)}: no semiconductor, no path that could source '
          f'current into it (ruling S11){"; ALSO " + str(other) if other else ""}')
    check(net('U305', 5) == '+3V3' and net('U305', 3) == 'GND' and net('U306', 3) == '+3V3' and net('U306', 1) == 'GND',
          'U305 / U306 supplied from +3V3 (ahead of the beads)')
    for leaf, pin in (('U302', 12), ('U303', 16)):
        src = net('U301', pin)
        en = net(leaf, 26)
        rs = two_pin_to('U301', pin, 'R')
        tps = sorted(x for x, p in nets[en] if x.startswith('TP'))
        check(net(leaf, 27) == en and (sorted(x[1:] for x in rs) == [('22k', en), ('2k2', 'GND')]) and len(nets[src]) == 3
              and [x[1:] for x in two_pin_to(leaf, 26, 'C')] == [('100n', 'GND')] and len(nets[en]) == 5 and len(tps) == 1,
              f'U301.{pin} {short(src)}: 2k2 to GND at the pin, 22k -> {short(en)} = {leaf}.26 RESET_N + {leaf}.27 VBUS_DET, '
              f'100n to GND, test pad {tps} (rulings S12, S17)')
    stagger = {1: None, 2: '100n', 3: '220n', 4: '470n'}
    for (u, k), t in sorted(tuner.items(), key=lambda kv: kv[1]):
        pwr = port[k][2]
        ser = two_pin_to(u, pwr, 'R')
        en = f'PWR_EN_{t}'
        on_en = sorted((x, comps[x]) for x, p in nets[en] if not x.startswith('TP'))
        pads = sorted(x for x, p in nets[en] if x.startswith('TP3'))
        want = [(f'R{380 + t}', '100k')] + ([(f'C{380 + t}', stagger[k])] if stagger[k] else [])
        check(len(nets[net(u, pwr)]) == 3 and sorted(x[:2] for x in ser) == [(f'R{380 + t}', '100k'), (f'R{390 + t}', '10k')]
              and pin_net[(f'R{390 + t}', '2')] == 'GND' and pin_net[(f'R{380 + t}', '2')] == en and on_en == sorted(want)
              and (not stagger[k] or pin_net[(f'C{380 + t}', '2')] == 'GND') and pads == ([f'TP{380 + t}'] if k in (1, 4) else []),
              f'{u}.{pwr} PRTPWR{k}: R{390 + t} 10k to GND at the pin, R{380 + t} 100k -> {en}; on {en}: {on_en}'
              + (f', test pad {pads}' if pads else ''))
    print(f'\n{"ALL CHECKS PASSED" if not FAIL else str(len(FAIL)) + " CHECK(S) FAILED"}')
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
