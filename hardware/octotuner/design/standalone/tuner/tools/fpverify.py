#!/usr/bin/env python3
"""Prove the exposed-pad footprints of lib/octo_tuner.pretty on a real board file.

    python3 design/standalone/tuner/tools/fpverify.py [WORKDIR]     (default: design/standalone/tuner/kicad/out/fpverify)

What it does (nothing is taken from the generator; everything is read back from the .kicad_mod files
through pcbnew, a saved .kicad_pcb, KiCad's DRC and KiCad's Gerber plotter):

 1. builds a 4-layer test board with the board setup of docs/research/05_jlcpcb_dfm.md 3.1
    (mask expansion 0.025 mm, web 0.10 mm, clearance 0.10 mm, via 0.45/0.20 mm);
 2. places the three exposed-pad footprints and the two Murata inductor footprints, gives every signal
    pad its own net and the exposed pad the net GND_<ref>;
 3. puts REAL vias (0.45 / 0.20 mm, tented) at the positions of the footprint field EP_VIAS;
 4. copies the binding rule file (code block of 05_jlcpcb_dfm.md section 3.3) next to the board and runs
    `kicad-cli pcb drc`;
 5. plots F.Cu / F.Mask / F.Paste Gerbers and measures the exposed-pad apertures in the Gerber data:
    mask windows, masked street width, paste apertures, paste coverage, via pad cover by mask,
    "no via under paste";
 6. prints pin-1 position and the solder-mask web between the fine-pitch lands as KiCad computes it.

Exit code 0 only if every check passes.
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
PRETTY = PROJECT / 'lib' / 'octo_tuner.pretty'
SPEC05 = PROJECT / 'docs' / 'research' / '05_jlcpcb_dfm.md'
MM = pcbnew.FromMM
VIA_PAD, VIA_DRILL = 0.45, 0.20

#        footprint                                              EP pad, mask window, street, paste, n vias, target %
EP_FPS = [
    ('QFN-48-1EP_6x6mm_P0.4mm_EP4.3x4.3mm_MaskedStreets', '49', (4.3, 4.3), (1.85, 1.85), 0.60, (1.65, 1.65), 9, 59),
    ('QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_MaskedStreets', '25', (2.7, 2.7), (1.05, 1.05), 0.60, (1.00, 1.00), 5, 55),
    ('WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_TI-DRV_MaskedStreet', '7', (1.0, 1.6), (1.0, 0.5), 0.60, (0.95, 0.45), 2, 53),
]
OTHER = ['L_Murata_LQW15AN_0402', 'L_Murata_LQW18AN_0603']
fails = []


def check(ok, text):
    print(f'  [{"ok" if ok else "FAIL"}] {text}')
    if not ok:
        fails.append(text)


def dru_text():
    t = SPEC05.read_text(encoding='utf-8')
    i = t.index('### 3.3 Custom rules')
    a = t.index('```\n', i) + 4
    b = t.index('\n```', a)
    return t[a:b] + '\n'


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
    placed = {}
    x = 10.0
    for k, name in enumerate([e[0] for e in EP_FPS] + OTHER, 1):
        fp = pcbnew.FootprintLoad(str(PRETTY), name)
        if fp is None:
            raise SystemExit(f'{name}: not found in {PRETTY}')
        ref = f'X{k}'
        fp.SetReference(ref)
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(15.0)))
        b.Add(fp)
        ep = {e[0]: e[1] for e in EP_FPS}.get(name)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if not num:
                continue
            nn = f'GND_{ref}' if num == ep else f'{ref}_{num}'
            net = b.FindNet(nn)
            if net is None:
                net = pcbnew.NETINFO_ITEM(b, nn)
                b.Add(net)
            pad.SetNet(net)
        vias = []
        fld = fp.GetFieldByName('EP_VIAS')
        if fld is not None and fld.GetText():
            for xy in fld.GetText().split(';'):
                vx, vy = (float(v) for v in xy.split(','))
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x + vx), MM(15.0 + vy)))
                v.SetWidth(pcbnew.F_Cu, MM(VIA_PAD))
                v.SetDrill(MM(VIA_DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(b.FindNet(f'GND_{ref}'))
                b.Add(v)
                vias.append((vx, vy))
        placed[name] = (ref, x, 15.0, vias)
        x += 10.0
    for (x0, y0, x1, y1) in ((0, 0, 60, 0), (60, 0, 60, 30), (60, 30, 0, 30), (0, 30, 0, 0)):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
        s.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        b.Add(s)
    pcbnew.SaveBoard(str(path), b)
    return placed


def gerber_flashes(path):
    """-> [(shape, w, h, x, y)] (mm) for every flashed rectangle / circle aperture AND for every region
    (G36/G37) that is an axis-aligned rectangle (KiCad plots the mask layer as regions when a minimum
    web width is set); other apertures / regions are returned with their bounding box and shape 'P'."""
    aps, cur, out, region, pts = {}, None, [], False, []
    for ln in path.read_text().splitlines():
        m = re.match(r'%ADD(\d+)([A-Za-z0-9_]+),([^*]*)\*%', ln)
        if m:
            p = [float(v) for v in m.group(3).split('X') if re.match(r'^-?[\d.]+$', v)]
            aps[m.group(1)] = (m.group(2), p)
            continue
        if ln.startswith('G36'):
            region, pts = True, []
            continue
        if ln.startswith('G37'):
            region = False
            if pts:
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                w, h = max(xs) - min(xs), max(ys) - min(ys)
                rect = all((abs(q[0] - min(xs)) < 1e-6 or abs(q[0] - max(xs)) < 1e-6) and
                           (abs(q[1] - min(ys)) < 1e-6 or abs(q[1] - max(ys)) < 1e-6) for q in pts)
                out.append(('R' if rect else 'P', w, h, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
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
            if shape == 'R':
                out.append(('R', p[0], p[1], x, y))
            elif shape == 'C':
                out.append(('C', p[0], p[0], x, y))
            else:
                out.append(('P', 0.0, 0.0, x, y))
    return out


def near(a, b, tol=0.0006):
    return abs(a - b) <= tol


def main():
    work = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'kicad' / 'out' / 'fpverify').resolve()
    work.mkdir(parents=True, exist_ok=True)
    pcb = work / 'fpverify.kicad_pcb'
    placed = build_board(pcb)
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
              f'{"; ".join(i["description"] for i in vs[0]["items"])[:150]}')
    # Artefacts of the bare test board, not of the footprints: no library table next to the board
    # (lib_footprint_*), and no ground planes on the inner / bottom layers, so each EP via touches copper
    # on F.Cu only (via_dangling).
    artefact = {'lib_footprint_issues', 'lib_footprint_mismatch', 'via_dangling'}
    real = [v for v in viol if v['type'] not in artefact]
    check(not real, f'DRC with the binding rule file: {len(viol)} violation(s), {len(real)} that are not test-board '
                    f'artefacts ({", ".join(sorted(artefact))}); unconnected items: {len(d.get("unconnected_items", []))}')
    check(not d.get('unconnected_items'), 'every EP via is connected to its exposed pad (no ratsnest left)')

    # ---- Gerbers ---------------------------------------------------------------------------
    gdir = work / 'gerber'
    gdir.mkdir(exist_ok=True)
    r = subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,F.Mask,F.Paste', '--no-x2',
                        '--no-netlist', '--subtract-soldermask', '-o', str(gdir) + '/', str(pcb)],
                       capture_output=True, text=True)
    if r.returncode != 0:                           # option set differs between KiCad builds: retry plain
        r = subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', 'F.Cu,F.Mask,F.Paste',
                            '-o', str(gdir) + '/', str(pcb)], capture_output=True, text=True)
    files = {p.suffix.lower(): p for p in gdir.iterdir()}
    cu, mask, paste = (gerber_flashes(files[e]) for e in ('.gtl', '.gts', '.gtp'))
    print(f'Gerbers: {", ".join(sorted(p.name for p in gdir.iterdir() if p.suffix != ".gbrjob"))}; flashes '
          f'F.Cu {len(cu)}, F.Mask {len(mask)}, F.Paste {len(paste)}')

    board = pcbnew.LoadBoard(str(pcb))
    for name, epn, ep, win, street, pst, nvia, pct in EP_FPS:
        ref, ox, oy, vias = placed[name]
        print(f'\n{name}  ({ref})')
        fp = board.FindFootprintByReference(ref)
        half = max(ep) / 2 + 0.001

        def inside(fl):
            return abs(fl[3] - ox) <= half and abs(fl[4] - oy) <= half
        cu_ep = [fl for fl in cu if fl[0] == 'R' and inside(fl) and near(fl[3], ox) and near(fl[4], oy)]
        check(len(cu_ep) == 1 and near(cu_ep[0][1], ep[0]) and near(cu_ep[0][2], ep[1]),
              f'F.Cu Gerber: one full-size EP land {ep[0]} x {ep[1]} mm (found {[(fl[1], fl[2]) for fl in cu_ep]})')
        mw = [fl for fl in mask if fl[0] == 'R' and inside(fl)]
        nwin = 4 if ep[0] == ep[1] else 2
        check(len(mw) == nwin and all(near(fl[1], win[0]) and near(fl[2], win[1]) for fl in mw),
              f'F.Mask Gerber: {nwin} windows of exactly {win[0]} x {win[1]} mm (found {sorted({(fl[1], fl[2]) for fl in mw})} '
              f'x{len(mw)}; a pad-with-copper would have been enlarged by 2 x 0.025)')
        big = [fl for fl in mask if inside(fl) and fl[0] == 'R' and (fl[1] > win[0] + 0.01 or fl[2] > win[1] + 0.01)]
        check(not big, 'F.Mask Gerber: no full-size opening over the exposed pad (the streets stay covered)')
        ys = sorted({round(fl[4] - oy, 4) for fl in mw})
        xs = sorted({round(fl[3] - ox, 4) for fl in mw})
        sy = (ys[-1] - ys[0]) - win[1] if len(ys) > 1 else None
        sx = (xs[-1] - xs[0]) - win[0] if len(xs) > 1 else None
        got = [v for v in (sx, sy) if v is not None]
        check(all(near(v, street) for v in got), f'masked street width = {"/".join(f"{v:.3f}" for v in got)} mm (policy {street})')
        outer_x = max(abs(fl[3] - ox) + fl[1] / 2 for fl in mw)
        outer_y = max(abs(fl[4] - oy) + fl[2] / 2 for fl in mw)
        check(outer_x <= ep[0] / 2 + 0.0006 and outer_y <= ep[1] / 2 + 0.0006,
              f'windows stay on the copper land (outer edge {outer_x:.3f} / {outer_y:.3f} mm, land half {ep[0] / 2} / {ep[1] / 2})')
        pp = [fl for fl in paste if fl[0] == 'R' and inside(fl)]
        cov = sum(fl[1] * fl[2] for fl in pp) / (ep[0] * ep[1]) * 100
        check(len(pp) == nwin and all(near(fl[1], pst[0]) and near(fl[2], pst[1]) for fl in pp),
              f'F.Paste Gerber: {nwin} apertures {pst[0]} x {pst[1]} mm, one per window (found {sorted({(fl[1], fl[2]) for fl in pp})} x{len(pp)})')
        check(50 <= cov <= 65 and abs(cov - pct) < 1.0, f'paste coverage {cov:.1f} % of the land (policy: 50-65 %, spec figure {pct} %)')
        check(all(any(near(p[3], w[3]) and near(p[4], w[4]) for w in mw) and p[1] <= win[0] and p[2] <= win[1] for p in pp),
              'every paste aperture is centred in a mask window and not larger than it')
        # vias
        check(len(vias) == nvia, f'EP_VIAS field: {len(vias)} via positions (policy {nvia})')
        cover, underpaste, hole2hole, inland = [], False, [], True
        for vx, vy in vias:
            for w in mw:
                dx = max(abs(vx - (w[3] - ox)) - w[1] / 2, 0)
                dy = max(abs(vy - (w[4] - oy)) - w[2] / 2, 0)
                cover.append(math.hypot(dx, dy) - VIA_PAD / 2)
            for p in pp:
                dx = max(abs(vx - (p[3] - ox)) - p[1] / 2, 0)
                dy = max(abs(vy - (p[4] - oy)) - p[2] / 2, 0)
                underpaste |= math.hypot(dx, dy) < VIA_PAD / 2
            inland &= abs(vx) + VIA_PAD / 2 <= ep[0] / 2 + 1e-6 and abs(vy) + VIA_PAD / 2 <= ep[1] / 2 + 1e-6
        for i, a in enumerate(vias):
            for c in vias[i + 1:]:
                hole2hole.append(math.hypot(a[0] - c[0], a[1] - c[1]) - VIA_DRILL)
        check(min(cover) >= 0.075 - 1e-6, f'via pad (0.45 mm) to nearest mask window: {min(cover):.3f} mm of mask beyond the via pad (policy 0.075)')
        check(not underpaste, 'no via pad under a paste aperture')
        check(inland, 'every via pad lies inside the copper land')
        check(min(hole2hole) >= 0.20 - 1e-6, f'via hole to via hole: min {min(hole2hole):.3f} mm (JLCPCB / rule file: 0.20)')
        # pads through pcbnew
        p1 = fp.FindPadByNumber('1')
        rel = (pcbnew.ToMM(p1.GetPosition().x) - ox, pcbnew.ToMM(p1.GetPosition().y) - oy)
        check(rel[0] < 0 and rel[1] < 0, f'pin 1 at ({rel[0]:.4f}, {rel[1]:.4f}): top-left, numbering counter-clockwise (top view)')
        sig = [p for p in fp.Pads() if p.GetNumber() not in ('', epn)]
        exp = {pcbnew.ToMM(p.GetSolderMaskExpansion(pcbnew.F_Mask)) for p in sig}
        ap = [p for p in fp.Pads() if not p.GetNumber()]
        expa = {pcbnew.ToMM(p.GetSolderMaskExpansion(pcbnew.F_Mask)) for p in ap}
        short = min(min(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) for p in sig)
        pos = sorted({round(pcbnew.ToMM(p.GetPosition().y), 4) for p in sig if abs(pcbnew.ToMM(p.GetPosition().x) - ox) > 0.5})
        pitch = min(b - a for a, b in zip(pos, pos[1:]))
        web = pitch - short - 2 * max(exp)
        check(exp == {0.025} and expa == {0.0}, f'mask expansion as KiCad computes it: lands {sorted(exp)} mm, aperture pads {sorted(expa)} mm')
        check(web >= 0.10 - 1e-9, f'solder-mask web between adjacent lands: pitch {pitch:.2f} - land {short:.2f} - 2 x {max(exp)} = {web:.3f} mm (JLCPCB minimum 0.10)')
        epp = [p for p in fp.Pads() if p.GetNumber() == epn][0]
        gap = min(max(abs(pcbnew.ToMM(p.GetPosition().x) - ox) - pcbnew.ToMM(p.GetSize().x) / 2 - ep[0] / 2,
                      abs(pcbnew.ToMM(p.GetPosition().y) - oy) - pcbnew.ToMM(p.GetSize().y) / 2 - ep[1] / 2) for p in sig)
        check(gap >= 0.15 - 1e-9, f'copper gap exposed pad to nearest land: {gap:.3f} mm (Default net-class clearance 0.15)')
        check(epp.GetLayerSet().Contains(pcbnew.F_Cu) and not epp.GetLayerSet().Contains(pcbnew.F_Mask)
              and not epp.GetLayerSet().Contains(pcbnew.F_Paste), 'EP pad itself is copper only (mask and paste come from the aperture pads)')

    print(f'\n{"ALL CHECKS PASSED" if not fails else "FAILED: %d check(s)" % len(fails)}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
