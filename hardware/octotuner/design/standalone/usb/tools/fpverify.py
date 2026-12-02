#!/usr/bin/env python3
"""Verify the octo_usb footprints the way they will be manufactured, not the way they were written.

    python3 design/standalone/usb/tools/fpverify.py [workdir]

 1. builds a 4-layer test board with the three octo_usb footprints (hub QFN with its nine exposed-pad vias placed
    from the EP_VIAS field, USB-C receptacle with the board edge where the drawing puts it, common-mode choke),
    a filled GND plane on L2, board settings of docs/research/05_jlcpcb_dfm.md (mask expansion 0.025, web 0.10);
 2. runs kicad-cli DRC with the binding rule file (section 3.3 of spec 05, copied verbatim into <workdir>);
 3. plots F.Cu / F.Mask / F.Paste Gerbers and measures in the Gerber data: mask windows, street width, paste
    apertures and coverage on the hub exposed pad, mask cover of the via pads;
 4. computes the clearances that matter for the USB-C land pattern (peg hole to land, land to land, slot ring).
Exit code 1 if a check fails.
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
PRETTY = PROJECT / 'lib' / 'octo_usb.pretty'
SPEC05 = PROJECT / 'docs' / 'research' / '05_jlcpcb_dfm.md'
HUB = 'QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets'
USBC = 'USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020'
CMC = 'L_CommonModeChoke_TDK_ACM2012-2P'
MM = lambda v: int(round(v * 1e6))
VIA_PAD, VIA_DRILL = 0.45, 0.20
fails = []


def check(ok, text):
    print(f'  [{"ok" if ok else "FAIL"}] {text}')
    if not ok:
        fails.append(text)


def dru_text():
    t = SPEC05.read_text(encoding='utf-8')
    i = t.index('### 3.3 Custom rules')
    a = t.index('```\n', i) + 4
    return t[a:t.index('\n```', a)] + '\n'


def net(b, name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


USBC_NET = {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'S1': 'GND', 'A4': 'VBUS', 'A9': 'VBUS',
            'B4': 'VBUS', 'B9': 'VBUS', 'A6': 'DP', 'B6': 'DP', 'A7': 'DM', 'B7': 'DM'}
EDGE_Y_FP = -2.60 + 5.79          # board edge in USB-C footprint coordinates (HRO drawing)


def build_board(path):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(4)
    ds = b.GetDesignSettings()
    ds.m_SolderMaskExpansion = MM(0.025)
    ds.m_SolderMaskMinWidth = MM(0.10)
    ds.m_MinClearance = MM(0.10)
    ds.m_TrackMinWidth = MM(0.10)
    ds.m_ViasMinSize = MM(0.45)
    ds.m_ViasMinAnnularWidth = MM(0.125)
    ds.m_MinThroughDrill = MM(0.20)
    ds.m_HoleClearance = MM(0.20)
    ds.m_HoleToHoleMin = MM(0.20)
    ds.m_CopperEdgeClearance = MM(0.30)
    ds.m_SolderMaskToCopperClearance = MM(0.09)
    H = 30.0
    pos = {HUB: (12.0, 12.0), CMC: (25.0, 12.0), USBC: (40.0, H - EDGE_Y_FP)}
    for k, (name, (x, y)) in enumerate(pos.items(), 1):
        fp = pcbnew.FootprintLoad(str(PRETTY), name)
        if fp is None:
            raise SystemExit(f'{name}: not found in {PRETTY}')
        ref = f'X{k}'
        fp.SetReference(ref)
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        b.Add(fp)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if not num:
                continue
            if name == USBC:
                nn = USBC_NET.get(num, f'{ref}_{num}')
            else:
                nn = 'GND' if (name == HUB and num == '37') else f'{ref}_{num}'
            pad.SetNet(net(b, nn))
        fld = fp.GetFieldByName('EP_VIAS')
        if fld is not None and fld.GetText():
            for xy in fld.GetText().split(';'):
                vx, vy = (float(v) for v in xy.split(','))
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x + vx), MM(y + vy)))
                v.SetWidth(pcbnew.F_Cu, MM(VIA_PAD))
                v.SetDrill(MM(VIA_DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(net(b, 'GND'))
                b.Add(v)
    # L2 = unbroken ground plane, as on the real board (ARCHITECTURE M1): the nine exposed-pad vias and the four
    # shell slots of the connector land in it, so DRC also checks their hole clearances against a real pour.
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.In1_Cu)
    z.SetNet(net(b, 'GND'))
    z.SetAssignedPriority(0)
    z.SetLocalClearance(MM(0.15))
    z.SetMinThickness(MM(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    ol = z.Outline()
    ol.NewOutline()
    for (zx, zy) in ((0.5, 0.5), (54.5, 0.5), (54.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(MM(zx), MM(zy))
    b.Add(z)
    for (x0, y0, x1, y1) in ((0, 0, 55, 0), (55, 0, 55, H), (55, H, 0, H), (0, H, 0, 0)):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
        s.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        b.Add(s)
    pcbnew.SaveBoard(str(path), b)
    b = pcbnew.LoadBoard(str(path))               # ZONE_FILLER crashes on a board that was never loaded from disk
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(str(path), b)
    return pos


def gerber_flashes(path):
    """-> [(shape, w, h, x, y)] in mm for flashed R / C apertures and for rectangular regions (G36/G37)."""
    aps, cur, out, region, pts = {}, None, [], False, []
    for ln in path.read_text().splitlines():
        m = re.match(r'%ADD(\d+)([A-Za-z0-9_]+),([^*]*)\*%', ln)
        if m:
            aps[m.group(1)] = (m.group(2), [float(v) for v in m.group(3).split('X') if re.match(r'^-?[\d.]+$', v)])
            continue
        if ln.startswith('G36'):
            region, pts = True, []
            continue
        if ln.startswith('G37'):
            region = False
            if pts:
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                rect = all((abs(q[0] - min(xs)) < 1e-6 or abs(q[0] - max(xs)) < 1e-6) and
                           (abs(q[1] - min(ys)) < 1e-6 or abs(q[1] - max(ys)) < 1e-6) for q in pts)
                out.append(('R' if rect else 'P', max(xs) - min(xs), max(ys) - min(ys),
                            (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
            continue
        m = re.match(r'^(?:G54)?D(\d+)\*$', ln)
        if m and int(m.group(1)) >= 10:
            cur = m.group(1)
            continue
        m = re.match(r'^(?:G0[123])?X(-?\d+)Y(-?\d+)(?:I-?\d+J-?\d+)?D0([123])\*$', ln)
        if not m:
            continue
        x, y = int(m.group(1)) / 1e6, -int(m.group(2)) / 1e6
        if region:
            pts.append((x, y))
        elif m.group(3) == '3' and cur in aps:
            shape, p = aps[cur]
            out.append((shape if shape in 'RC' else 'P', p[0] if p else 0, p[1] if len(p) > 1 else (p[0] if p else 0), x, y))
    return out


def near(a, b, tol=0.0006):
    return abs(a - b) <= tol


def main():
    work = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'kicad' / 'out' / 'fpverify').resolve()
    work.mkdir(parents=True, exist_ok=True)
    pcb = work / 'fpverify.kicad_pcb'
    pos = build_board(pcb)
    (work / 'fpverify.kicad_dru').write_text(dru_text(), encoding='utf-8')
    print(f'test board: {pcb}  (rule file: section 3.3 of {SPEC05.name}, {len(dru_text().splitlines())} lines)')

    # ---- DRC -------------------------------------------------------------------------------
    rpt = work / 'drc.json'
    r = subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '--units', 'mm',
                        '-o', str(rpt), str(pcb)], capture_output=True, text=True)
    print('$ kicad-cli pcb drc ...:', (r.stdout + r.stderr).strip().replace('\n', ' | '))
    d = json.loads(rpt.read_text())
    viol = d.get('violations', [])
    kinds = {}
    for v in viol:
        kinds.setdefault((v['severity'], v['type']), []).append(v)
    for (sev, typ), vs in sorted(kinds.items()):
        print(f'  DRC {sev}: {typ} x{len(vs)}  e.g. {vs[0]["description"]}: '
              f'{"; ".join(i["description"] for i in vs[0]["items"])[:170]}')
    # Artefact of the bare test board, not of the footprints: no library table next to the board (lib_footprint_*).
    artefact = {'lib_footprint_issues', 'lib_footprint_mismatch'}
    real = [v for v in viol if v['type'] not in artefact]
    check(not real, f'DRC with the binding rule file: {len(viol)} violation(s), {len(real)} that are not test-board '
                    f'artefacts ({", ".join(sorted(artefact))})')
    for v in real:
        print(f'      {v["severity"]} {v["type"]}: {v["description"]}: {"; ".join(i["description"] for i in v["items"])[:200]}')
    un = d.get('unconnected_items', [])
    # The SMD contact lands of the USB-C footprint (A1/B12, B1/A12 to the plane; the VBUS, D+ and D- pairs to each
    # other) are joined by tracks on the real board; the test board has no tracks.  Everything with a hole (nine
    # EP vias, four shell slots) must be connected through the L2 plane.
    un_real = [u for u in un if not all('X3' in i['description'] for i in u['items'])
               or all('PTH' in i['description'] for i in u['items'])]
    for u in un:
        print('      unconnected: ' + ' <-> '.join(i['description'] for i in u['items']))
    check(not un_real, f'unconnected items: {len(un)}, of which {len(un) - len(un_real)} are SMD contact lands of the '
                       f'USB-C footprint that the track-less test board does not wire (GND lands to the shell / plane, '
                       f'VBUS, D+ and D- pairs); vias and shell slots are all connected through the L2 plane')

    # ---- Gerbers ---------------------------------------------------------------------------
    gdir = work / 'gerber'
    gdir.mkdir(exist_ok=True)
    r = subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,F.Mask,F.Paste', '--no-x2',
                        '--no-netlist', '--subtract-soldermask', '-o', str(gdir) + '/', str(pcb)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        r = subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,F.Mask,F.Paste',
                            '-o', str(gdir) + '/', str(pcb)], capture_output=True, text=True)
    files = {p.suffix.lower(): p for p in gdir.iterdir()}
    cu, mask, paste = (gerber_flashes(files[e]) for e in ('.gtl', '.gts', '.gtp'))
    print(f'Gerbers: {", ".join(sorted(p.name for p in gdir.iterdir() if p.suffix != ".gbrjob"))}; '
          f'flashes/regions F.Cu {len(cu)}, F.Mask {len(mask)}, F.Paste {len(paste)}')

    # ---- hub exposed pad ---------------------------------------------------------------------
    print(f'{HUB}')
    hx, hy = pos[HUB]
    ep, win, street, pst = 3.70, 1.55, 0.60, 1.35
    inside = lambda fl: abs(fl[3] - hx) < ep / 2 and abs(fl[4] - hy) < ep / 2
    mw = [fl for fl in mask if inside(fl)]
    check(len(mw) == 4 and all(fl[0] == 'R' and near(fl[1], win) and near(fl[2], win) for fl in mw),
          f'F.Mask Gerber over the exposed pad: {len(mw)} openings, sizes {sorted({(round(fl[1], 3), round(fl[2], 3)) for fl in mw})} '
          f'(policy: 4 x {win} x {win}; no expansion on copper-less aperture pads)')
    xs = sorted({round(fl[3] - hx, 4) for fl in mw})
    ys = sorted({round(fl[4] - hy, 4) for fl in mw})
    got = [xs[1] - xs[0] - win, ys[1] - ys[0] - win] if len(xs) == 2 and len(ys) == 2 else [0, 0]
    check(all(near(v, street) for v in got), f'masked street width {got[0]:.3f} / {got[1]:.3f} mm (policy {street})')
    outer = max(abs(fl[3] - hx) + fl[1] / 2 for fl in mw) if mw else 0
    check(near(outer, ep / 2), f'mask windows end at +-{outer:.3f} mm = edge of the {ep} mm copper land')
    pw = [fl for fl in paste if inside(fl)]
    cov = sum(fl[1] * fl[2] for fl in pw) / ep ** 2 * 100
    check(len(pw) == 4 and all(near(fl[1], pst) and near(fl[2], pst) for fl in pw) and 50 <= cov <= 65,
          f'F.Paste Gerber: {len(pw)} apertures {sorted({(round(fl[1], 3), round(fl[2], 3)) for fl in pw})}, '
          f'coverage {cov:.1f} % of the land (policy 53 %, window 50-65 %)')
    check(all(any(near(p[3], m[3]) and near(p[4], m[4]) for m in mw) for p in pw),
          'every paste aperture is centred in a mask window')
    fp = pcbnew.FootprintLoad(str(PRETTY), HUB)
    vias = [tuple(float(v) for v in xy.split(',')) for xy in fp.GetFieldByName('EP_VIAS').GetText().split(';')]
    cover = []
    for vx, vy in vias:
        dmin = min(max(abs(vx - (m[3] - hx)) - m[1] / 2, abs(vy - (m[4] - hy)) - m[2] / 2) for m in mw)
        cover.append(dmin - VIA_PAD / 2)
    check(len(vias) == 9 and min(cover) >= 0.075 - 1e-6,
          f'{len(vias)} vias, all in the cross; mask beyond the 0.45 mm via pad: min {min(cover):.3f} mm (policy 0.075)')
    check(all(max(abs(vx), abs(vy)) + VIA_PAD / 2 <= ep / 2 for vx, vy in vias),
          f'via pads inside the copper land (outermost pad edge at {max(max(abs(x), abs(y)) for x, y in vias) + VIA_PAD / 2:.3f} of {ep / 2})')
    sig = [p for p in fp.Pads() if p.GetNumber() and p.GetNumber() != '37']
    epp = [p for p in fp.Pads() if p.GetNumber() == '37'][0]
    ls = epp.GetLayerSet()
    check(ls.Contains(pcbnew.F_Cu) and not ls.Contains(pcbnew.F_Mask) and not ls.Contains(pcbnew.F_Paste),
          'pad 37 itself is copper only (mask and paste come from the aperture pads)')
    w = min(pcbnew.ToMM(p.GetSize().x) for p in sig)
    web = 0.5 - w - 2 * 0.025
    check(web >= 0.10, f'solder-mask web between adjacent lands: 0.50 - {w:.2f} - 2 x 0.025 = {web:.3f} mm (JLCPCB minimum 0.10)')
    inner = min(max(abs(pcbnew.ToMM(p.GetPosition().x)), abs(pcbnew.ToMM(p.GetPosition().y)))
                - max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2 for p in sig)
    check(near(inner, 2.30) and inner - ep / 2 >= 0.2, f'land inner edge at {inner:.3f} (GD/2 = 2.30); gap to the EP land {inner - ep / 2:.3f} mm')
    p1 = [p for p in sig if p.GetNumber() == '1'][0].GetPosition()
    p36 = [p for p in sig if p.GetNumber() == '36'][0].GetPosition()
    check(pcbnew.ToMM(p1.x) < 0 and pcbnew.ToMM(p1.y) < 0 and pcbnew.ToMM(p36.y) < pcbnew.ToMM(p1.y),
          f'pin 1 at ({pcbnew.ToMM(p1.x):g}, {pcbnew.ToMM(p1.y):g}) top-left, pin 36 at ({pcbnew.ToMM(p36.x):g}, {pcbnew.ToMM(p36.y):g}): '
          f'counter-clockwise from the pin-1 corner as in DS Fig. 3-3')

    # ---- USB-C ---------------------------------------------------------------------------------
    print(f'{USBC}')
    fp = pcbnew.FootprintLoad(str(PRETTY), USBC)
    lands, pegs, slots = [], [], []
    for p in fp.Pads():
        x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        sx, sy = pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)
        d = p.GetDrillSize()
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            pegs.append((x, y, pcbnew.ToMM(d.x)))
        elif p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            slots.append((x, y, sx, sy, pcbnew.ToMM(d.x), pcbnew.ToMM(d.y)))
        else:
            lands.append((p.GetNumber(), x, y, sx, sy))
    order = [n for n, *_ in sorted(lands, key=lambda l: (l[1], l[0]))]
    check(order == ['A1', 'B12', 'A4', 'B9', 'B8', 'A5', 'B7', 'A6', 'A7', 'B6', 'A8', 'B5', 'A9', 'B4', 'A12', 'B1'],
          f'contact order left to right (mouth towards +y): {" ".join(order)}')
    gap_np = []
    for n, x, y, sx, sy in lands:
        for px, py, pd in pegs:
            dx = max(abs(x - px) - sx / 2, 0)
            dy = max(abs(y - py) - sy / 2, 0)
            gap_np.append((math.hypot(dx, dy) - pd / 2, n))
    g, n = min(gap_np)
    check(g >= 0.25, f'locating-peg hole (NPTH {pegs[0][2]}) to the nearest land ({n}): {g:.3f} mm (rule file: >= 0.25)')
    xs = sorted({(x, sx) for n, x, y, sx, sy in lands})
    gaps = [round((b[0] - b[1] / 2) - (a[0] + a[1] / 2), 3) for a, b in zip(xs, xs[1:])]
    check(min(gaps) >= 0.2 - 1e-9, f'land-to-land gaps {sorted(set(gaps))} mm -> mask web {min(gaps) - 0.05:.2f} mm')
    ring = min(min((sx - dx) / 2, (sy - dy) / 2) for x, y, sx, sy, dx, dy in slots)
    check(ring >= 0.30 - 1e-9, f'shell slot pads: holes {sorted({(dx, dy) for *_, dx, dy in slots})}, annular ring {ring:.2f} mm (project: >= 0.30)')
    edge = EDGE_Y_FP - max(y + sy / 2 for x, y, sx, sy, dx, dy in slots)
    check(edge >= 0.30, f'front slot pad to the board edge: {edge:.2f} mm (rule: copper to edge >= 0.30)')
    sg = min(abs(x) - sx / 2 for x, y, sx, sy, dx, dy in slots) - max(x + sx / 2 for n, x, y, sx, sy in lands)
    check(sg >= 0.15, f'shell pad to the outer GND land (same net): {sg:.3f} mm')

    print('\n' + ('ALL CHECKS PASSED' if not fails else f'{len(fails)} CHECK(S) FAILED'))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
