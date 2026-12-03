#!/usr/bin/env python3
"""antenna_match.py - as-built simulation of the OctoTuner antenna-side network (rulings S1, S18).

    cd design && python3 standalone/rf/tools/antenna_match.py            # full report
    python3 standalone/rf/tools/antenna_match.py --search                # also the full value grid (5 min; writes
                                                                         # out/antenna_match_search.txt)
    python3 standalone/rf/tools/antenna_match.py --recompute             # ignore the cached field-solver results

numpy only (about 25 s; the field-solver results are cached in out/fringe_cache.json).  Output goes to stdout and to
standalone/rf/tools/out/antenna_match.txt.

What is modelled (every number has its source next to it in the code):
  * the land capacitances of every part between J1 and U1 pin 1, from the footprints actually used, for three
    ground situations: (a) solid layer 2, (b) the S1 cut-out, (c) the S18 extended cut-out.  Parallel plate over the
    JLC04161H-7628 stack-up plus a fringe term per millimetre of land edge that comes from a 2-D finite-difference
    solution of the cross-section (land on L1, L1 ground pour, edge of the L2 opening, L3 plane);
  * J1 centre pin (0.39 pF, spec 05 2.6), its exit track, the 75 ohm track to the gas tube;
  * gas tube and TVS capacitance from their datasheets, with package inductance;
  * every inductor with Murata's minimum Q (scaled with sqrt(f)) and the self-capacitance that gives Murata's
    minimum self-resonant frequency; every capacitor with ESR and ESL; 0 ohm links as 0.4 nH;
  * the pi-pad at 0 dB (R4 = link, R3 / R5 lands only), the stabiliser, the bias choke;
  * the PGA-103+ from Mini-Circuits' S-parameter files (docs/datasheets/PGA-103+_S2P.zip, fetched from
    minicircuits.com; fixture TB-313, port extension to the device);
  * the 50 ohm link to the centre of the board, the low-pass / impedance step, the resistive star with seven
    branches terminated in 75 ohm and one 75 ohm branch line to the tuner port that is reported.
  * after layout (ruling V6): the copper of the RF_STAR island (pads + island pour) through island_c() and the
    parameter Cisl, which design/pcb/blocks/rf_match.py measures on the board; Cisl = 0 (the default, and this
    script's own report) keeps the pre-layout land sum at the star.

What is NOT modelled (see docs/footprints/rf.md section 7 for the consequences): the inside of the F connector,
coupling between lands and between the unshielded inductors, the tuner's real input impedance (75 ohm assumed),
copper roughness, and anything above 3 GHz.
"""
import argparse
import io
import itertools
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OCTO = HERE.parents[3]                                   # hardware/octotuner
ZIP = OCTO / 'docs' / 'datasheets' / 'PGA-103+_S2P.zip'
OUT = HERE / 'out'
E0 = 8.8542e-3                                           # pF / mm
C0 = 299.792458                                          # mm / ns

# ============================================================================== 1. stack-up and lands
# JLC04161H-7628 (docs/research/05_jlcpcb_dfm.md 1.1 / 2.2): L1 0.035 Cu | prepreg 7628 0.2104, Dk 4.4 |
# L2 0.0152 Cu | core, 1.065 including both foils, Dk 4.6 | L3 0.0152 Cu | prepreg 0.2104 | L4 0.035.
H12, DK12 = 0.2104, 4.4                                  # L1 to L2
T_IN = 0.0152
H_CORE, DK_CORE = 1.065 - 2 * T_IN, 4.6                  # dielectric of the core: 1.0346 mm
# with L2 etched away the foil thickness is filled by prepreg resin: L1 to L3 = 0.2104 + 0.0152 + 1.0346 = 1.2602 mm
H13 = H12 + T_IN + H_CORE
CPP_L2 = E0 * DK12 / H12                                 # parallel plate to L2: 0.1852 pF/mm2
CPP_L3 = E0 / ((H12 + T_IN) / DK12 + H_CORE / DK_CORE)   # two dielectrics in series to L3: 0.0321 pF/mm2

# Copper lands (mm), as pcbnew reports the footprints of design/parts/rf.json (docs/footprints/rf.md section 2;
# KiCad stock R_1206, C_0805, R_0402, C_0402, D_SOD-882; octo_rf Murata and Bourns lands).  One land per part pin.
LAND = {
    'GDT': (1.50, 4.20), 'R1206': (1.125, 1.75), 'C0805': (1.00, 1.45), 'R0402': (0.54, 0.64),
    'C0402': (0.56, 0.62), 'SOD882': (0.40, 0.70), 'LQW15': (0.35, 0.65), 'LQW18': (0.65, 0.85),
    'SOT89_1': (0.7112, 1.4986),
}
# which land hangs on which node; the L9 lands and the R1 / C1 / D1 / R2 / C2 assignment depend on the topology
NODE_LANDS_FIXED = {
    'n1': ['C0402', 'LQW15', 'C0402'],                         # HPF_N1: C2.2, L2.1, C3.1
    'n2': ['C0402', 'LQW15', 'SOD882', 'R0402', 'R0402'],      # HPF_N2: C3.2, L3.1, D3.1 (DNP), R3.1 (DNP), R4.1
    'n3': ['R0402', 'R0402', 'C0402'],                         # ATT_N: R4.2, R5.1 (DNP), C4.1
    'lin': ['C0402', 'LQW18', 'SOT89_1'],                      # LNA_IN: C4.2, L4.1, U1.1
}
TOPO = {     # node -> [(land, in S1 cut-out, in S18 cut-out)]
    # pre-S18 netlist, no series site
    '0': {'ant': [('GDT', 1, 1), ('R1206', 1, 1), ('C0805', 1, 1)],
          'b': [('C0805', 1, 1), ('SOD882', 0, 1), ('R0402', 0, 1), ('C0402', 0, 1)]},
    # A: J1 / GDT1 - L9 - R1 / C1
    'A': {'ant': [('GDT', 1, 1), ('LQW15', 1, 1)],
          'a3': [('LQW15', 1, 1), ('R1206', 1, 1), ('C0805', 1, 1)],
          'b': [('C0805', 1, 1), ('SOD882', 0, 1), ('R0402', 0, 1), ('C0402', 0, 1)]},
    # B: C1 - L9 - D1 / R2 / C2
    'B': {'ant': [('GDT', 1, 1), ('R1206', 1, 1), ('C0805', 1, 1)],
          'b0': [('C0805', 1, 1), ('LQW15', 0, 1)],
          'b': [('LQW15', 0, 1), ('SOD882', 0, 1), ('R0402', 0, 1), ('C0402', 0, 1)]},
    # B2: C1 / D1 / R2 - L9 - C2
    'B2': {'ant': [('GDT', 1, 1), ('R1206', 1, 1), ('C0805', 1, 1)],
           'b0': [('C0805', 1, 1), ('SOD882', 0, 1), ('R0402', 0, 1), ('LQW15', 0, 1)],
           'b': [('LQW15', 0, 1), ('C0402', 0, 1)]},
}
CASES = ('solid', 'S1', 'S18')
MARGIN = 0.75        # mm: L2 opening and L1 pour clearance around every land in the cut-out (chosen in section 1 of the report)
POUR_SOLID = 0.50    # mm: L1 ground pour to a land where L2 is solid


def fd_cprime(w, solid, m=0.0, g=0.5, side=5.0, top=3.5, tol=1e-5):
    """Capacitance per length [pF/mm] of an L1 strip of width w [mm] to everything grounded, 2-D finite differences.

    solid: L2 is a complete plane 0.2104 mm below.  Otherwise L2 is open from the strip edge out to a distance m
    and L3 (1.26 mm below) is the plane.  L1 ground pour starts at a distance g from the strip edge.
    Grid 0.035 mm (= prepreg / 6 = copper thickness), red-black SOR, far walls grounded 5 mm away / 3.5 mm above.
    Returns (C', quantised width)."""
    d = H12 / 6
    n23 = int(round((H_CORE + T_IN) / d))                # node row of L2 (L3 is row 0)
    j1 = n23 + 6                                         # bottom of the L1 copper; the copper is one cell thick
    ny = j1 + 1 + int(round(top / d)) + 1
    nw = max(2, int(round(w / d)))
    ns = int(round(side / d))
    nx = nw + 2 * ns + 1
    x = (np.arange(nx) - ns - nw / 2) * d                # 0 at the strip centre
    wq = nw * d
    eps = np.ones((ny - 1, nx - 1))
    eps[:n23, :] = DK_CORE
    eps[n23:j1, :] = DK12
    fixed = np.zeros((ny, nx), bool)
    phi = np.zeros((ny, nx))
    fixed[0, :] = fixed[-1, :] = fixed[:, 0] = fixed[:, -1] = True
    ax = np.abs(x)
    strip = ax <= wq / 2 + 1e-9
    fixed[j1:j1 + 2, strip] = True
    phi[j1:j1 + 2, strip] = 1.0
    fixed[j1:j1 + 2, ax >= wq / 2 + g - 1e-9] = True      # L1 pour
    fixed[n23, (ax >= wq / 2 + m - 1e-9) if not solid else np.ones(nx, bool)] = True
    ae = np.zeros((ny, nx))
    an = np.zeros((ny, nx))
    ae[1:-1, :-1] = 0.5 * (eps[:-1, :] + eps[1:, :])      # face between (j, i) and (j, i + 1)
    an[:-1, 1:-1] = 0.5 * (eps[:, :-1] + eps[:, 1:])      # face between (j, i) and (j + 1, i)
    AE, AW, AN, AS = ae[1:-1, 1:-1], ae[1:-1, :-2], an[1:-1, 1:-1], an[:-2, 1:-1]
    SUM = AE + AW + AN + AS
    jj, ii = np.meshgrid(np.arange(1, ny - 1), np.arange(1, nx - 1), indexing='ij')
    free = ~fixed[1:-1, 1:-1]
    masks = [(free & ((jj + ii) % 2 == c)).astype(float) for c in (0, 1)]
    omega = 2.0 / (1.0 + np.sin(np.pi / max(nx, ny)))
    pad = np.zeros((ny, nx), bool)
    pad[j1:j1 + 2, strip] = True
    padi = pad[1:-1, 1:-1]
    q_old = 0.0
    for it in range(1, 40001):
        for mk in masks:
            new = (AE * phi[1:-1, 2:] + AW * phi[1:-1, :-2] + AN * phi[2:, 1:-1] + AS * phi[:-2, 1:-1]) / SUM
            phi[1:-1, 1:-1] += omega * mk * (new - phi[1:-1, 1:-1])
        if it % 100 == 0:
            res = SUM * phi[1:-1, 1:-1] - (AE * phi[1:-1, 2:] + AW * phi[1:-1, :-2] + AN * phi[2:, 1:-1] + AS * phi[:-2, 1:-1])
            q = float(res[padi].sum())
            if abs(q - q_old) < tol * abs(q):
                break
            q_old = q
    return E0 * q, wq


WGRID = (0.35, 0.56, 0.70, 1.00, 1.50, 2.10, 4.20)


def fringe_table(recompute=False, log=print):
    """Fringe capacitance per mm of land edge, f(w) = (C'(w) - C'_parallel_plate(w)) / 2, for the three situations."""
    cache = OUT / 'fringe_cache.json'
    key = f'v3 d={H12 / 6:.5f} H13={H13:.4f} pour={POUR_SOLID}'
    if cache.exists() and not recompute:
        tab = json.loads(cache.read_text())
        if tab.get('key') == key:
            return tab
    tab = {'key': key, 'w': list(WGRID), 'solid': [], 'cut': {}}
    t0 = time.time()
    for w in WGRID:
        c, wq = fd_cprime(w, True, g=POUR_SOLID)
        tab['solid'].append((c - CPP_L2 * wq) / 2)
    for m in (0.5, 0.75, 1.0, 1.5):
        tab['cut'][f'{m}'] = []
        for w in WGRID:
            c, wq = fd_cprime(w, False, m=m, g=m)
            tab['cut'][f'{m}'].append((c - CPP_L3 * wq) / 2)
    # two checks of the solver against the impedance-controlled lines of spec 05 2.3 (pour far away)
    tab['check'] = {}
    for name, w, z0, ee in (('RF75 0.14 mm', 0.14, 74.4, 3.27), ('RF50 0.35 mm', 0.35, 50.1, None)):
        c, wq = fd_cprime(w, True, g=3.0)
        tab['check'][name] = (c, wq)
    log(f'   (field solver: {time.time() - t0:.0f} s, cached in {cache.relative_to(OCTO)})')
    OUT.mkdir(exist_ok=True)
    cache.write_text(json.dumps(tab, indent=1))
    return tab


def island_c(area_mm2, perim_mm, width_mm, gap=0.40):
    """Copper capacitance [pF] of a large L1 island over solid L2 (ruling V6, the RF_STAR island): parallel plate on
    the area plus a fringe term per mm of outline.  The fringe comes from the same 2-D field solution as the lands
    (fd_cprime), for a strip as wide as the island with the L1 ground pour at `gap` from its edge:
    f = (C' - CPP_L2 * w) / 2.  Corners and the coupling to the neighbouring branch lands are not counted.
    area / perimeter: the union of the zone fill and the pads of the net on F.Cu, as the layout tools measure it.
    Returns (C [pF], plate part [pF], fringe per mm [pF/mm])."""
    c, wq = fd_cprime(width_mm, True, g=gap)
    f = (c - CPP_L2 * wq) / 2
    plate = CPP_L2 * area_mm2
    return plate + f * perim_mm, plate, f


class Lands:
    def __init__(self, tab, margin=MARGIN):
        self.tab, self.margin = tab, margin

    def _f(self, w, cut):
        ys = self.tab['cut'][f'{self.margin}'] if cut else self.tab['solid']
        return float(np.interp(np.log(w), np.log(self.tab['w']), ys))

    def c(self, land, cut):
        """One land [pF]: parallel plate + fringe on all four edges (corners and neighbours ignored)."""
        a, b = LAND[land]
        return (CPP_L3 if cut else CPP_L2) * a * b + 2 * b * self._f(a, cut) + 2 * a * self._f(b, cut)

    def pp(self, land, cut):
        a, b = LAND[land]
        return (CPP_L3 if cut else CPP_L2) * a * b

    def node(self, topo, node, case):
        if node in NODE_LANDS_FIXED:
            return sum(self.c(l, False) for l in NODE_LANDS_FIXED[node])
        k = CASES.index(case)
        return sum(self.c(l, k == 1 and s1 or k == 2 and s18) for l, s1, s18 in TOPO[topo].get(node, []))


# ============================================================================== 2. parts
# Murata LQW15AN_00 (docs/datasheets/LQW15AN_00_JELF243A-0050_refspec.pdf, chapter 3): nH: (Q min, SRF min GHz).
# Q is measured at 250 MHz up to 43 nH, at 200 MHz for 47-68 nH (chapter 7.1).
LQW15 = {1.5: (10, 18.0), 2.4: (20, 15.0), 2.5: (20, 15.0), 2.7: (20, 15.0), 2.9: (20, 15.0), 3.0: (20, 15.0),
         3.9: (25, 10.0), 4.3: (25, 10.0), 4.7: (25, 8.0), 4.9: (25, 8.0), 5.1: (25, 8.0), 5.8: (25, 8.0),
         6.2: (25, 8.0), 6.8: (25, 6.0), 7.5: (25, 6.0), 8.2: (25, 5.5), 9.1: (25, 5.5), 10: (25, 5.5),
         11: (30, 5.5), 12: (30, 5.5), 13: (25, 5.0), 15: (30, 5.0), 16: (25, 4.5), 18: (25, 4.5), 19: (25, 4.5),
         20: (25, 4.0), 22: (25, 4.0), 23: (25, 3.8), 24: (25, 3.5), 27: (25, 3.5), 30: (25, 3.3), 33: (25, 3.2),
         36: (25, 3.1), 39: (25, 3.0), 43: (25, 3.0), 47: (25, 2.9), 51: (25, 2.85), 56: (25, 2.8)}
L4_390 = dict(L=390.0, q=30, fq=100e6, srf=0.80e9)        # LQW18ANR39J00D: Q min 30 at 100 MHz, SRF min 800 MHz
L5_220 = dict(L=220.0, q=40, fq=100e6, srf=0.82e9)        # LQW2BASR22J00L: SRF min 820 MHz; Q 40 at 100 MHz ASSUMED
LINE75 = dict(z0=74.4, eeff=3.27, ac=0.24, ad=0.25)       # spec 05 2.3 / 2.4: dB per 100 mm at 862 MHz, conductor / dielectric
LINE50 = dict(z0=50.1, eeff=3.30, ac=0.21, ad=0.25)       # 0.46 dB per 100 mm at 862 MHz (spec 05 2.4); eeff from Hammerstad

BASE = dict(
    # ---- component values, pF / nH (variant VU as built before S18; L9 = None means the site does not exist)
    topo='0', L9=None, C2=22.0, L2=30.0, C3=10.0, L3=30.0, C4=47.0,
    Ca=5.6, La=8.2, Cb=6.8, Lb=8.2, Cc=8.2, Lm=4.3,
    # ---- parasitics
    Cj1=0.39,        # pF  J1 centre pin through the board, 5.0 mm antipads on L2-L4 (spec 05 2.6, coaxial estimate)
    Lexit=1.0,       # nH  0.14 mm track from the pin pad to the antipad edge, 1.6 mm with no plane below (ESTIMATE)
    len_j1=3.8,      # mm  75 ohm track from the antipad edge to GDT1 pad 1 (J1 body half width 5.55 + courtyard)
    Cgdt=0.40,       # pF  Bourns 2051: "typical 0.4 pF", < 0.5 pF at 1 MHz
    Lgdt=1.5,        # nH  4.5 mm long tube and its ground return (ESTIMATE)
    Ctvs=0.40,       # pF  PESD5V0F1BL: 0.4 typ, 0.55 max at 0 V
    Ltvs=0.7,        # nH  SOD882 and two vias (ESTIMATE)
    Cr1=0.05,        # pF  across a 1206 resistor (ESTIMATE)
    esl0402=0.4,     # nH  0402 MLCC / 0 ohm link (brief: 0.3-0.5)
    esr0402=0.15,    # ohm C0G 0402 at UHF
    esl0805=0.6,     # nH  C1, 0805
    esr0805=0.3,     # ohm C1, X7R
    Llink=0.3,       # nH  copper between the lands of one cluster and the L9 lands (layout: lands abut, <= 0.6 mm)
    seg=1.0,         # mm  75 ohm track after each series part C2, C3, R4, C4
    link_mm=85.0,    # mm  RF_LINK50: U1 at the antenna edge -> low-pass at the board centre (ARCHITECTURE 7.1 / 7.3)
    branch_mm=60.0,  # mm  75 ohm line star -> tuner port (shortest about 25, longest about 115: spec 05 2.4)
    dCant=0.0, dCb=0.0,   # pF  error of the land estimate on the antenna cluster and on RF_B (tolerance run)
    Cisl=0.0,        # pF  RF_STAR copper as laid out (pads + island pour, island_c()); 0 = the lands only (pre-layout)
    case='S18',
)


def with_(**kw):
    p = dict(BASE)
    p.update(kw)
    return p


# ============================================================================== 3. nodal solver
class Net:
    def __init__(s, f):
        s.f = np.asarray(f, float)
        s.w = 2 * np.pi * s.f
        s.idx, s.st = {}, []

    def n(s, name):
        return -1 if name == 'gnd' else s.idx.setdefault(name, len(s.idx))

    def y(s, a, b, y):
        s.st.append(((s.n(a), s.n(b)), np.broadcast_to(np.asarray(y, complex), s.f.shape)))

    def R(s, a, b, r):
        s.y(a, b, 1.0 / r)

    def Z(s, a, b, z):
        s.y(a, b, 1.0 / z)

    def L(s, a, b, l_nh, q=25.0, fq=250e6, srf=None, extra_nh=0.0):
        """Inductor: series loss w(fq) L / q at fq, growing with sqrt(f) (skin effect); parallel self-capacitance
        that puts the resonance at srf; extra_nh = loss-free series inductance of the connection."""
        l = l_nh * 1e-9
        z = (2 * np.pi * fq * l / q) * np.sqrt(s.f / fq) + 1j * s.w * l
        y = 1.0 / z
        if srf:
            y = y + 1j * s.w / ((2 * np.pi * srf) ** 2 * l)
        s.y(a, b, 1.0 / (1.0 / y + 1j * s.w * extra_nh * 1e-9))

    def lqw15(s, a, b, l_nh, extra_nh=0.0):
        q, srf = LQW15[l_nh] if l_nh in LQW15 else LQW15[min(LQW15, key=lambda v: abs(v - l_nh))]
        s.L(a, b, l_nh, q=q, fq=200e6 if l_nh >= 47 else 250e6, srf=srf * 1e9, extra_nh=extra_nh)

    def C(s, a, b, c_pf, esr=0.15, esl_nh=0.0):
        if c_pf <= 0:
            return
        s.y(a, b, 1.0 / (esr + 1j * s.w * esl_nh * 1e-9 + 1.0 / (1j * s.w * c_pf * 1e-12)))

    def nport(s, nodes, Y):
        s.st.append((tuple(s.n(x) for x in nodes), np.asarray(Y, complex)))

    def tline(s, a, b, length_mm, z0, eeff, ac=0.0, ad=0.0):
        """Lossy line; ac / ad = conductor / dielectric loss in dB per 100 mm at 862 MHz (sqrt(f) and f laws)."""
        if length_mm <= 0:
            s.R(a, b, 1e-4)
            return
        fr = s.f / 862e6
        alpha = (ac * np.sqrt(fr) + ad * fr) / 100.0 / 8.686          # Np / mm
        g = (alpha + 1j * s.w * 1e-9 * np.sqrt(eeff) / C0) * length_mm
        Y = np.empty((len(s.f), 2, 2), complex)
        Y[:, 0, 0] = Y[:, 1, 1] = 1 / (z0 * np.tanh(g))
        Y[:, 0, 1] = Y[:, 1, 0] = -1 / (z0 * np.sinh(g))
        s.nport((a, b), Y)

    def sblock(s, nodes, S, z0=50.0):
        s.nport(nodes, s2y(S, z0))

    def sparams(s, ports, z0s):
        N = len(s.idx)
        Y = np.zeros((len(s.f), N, N), complex)
        for nodes, y in s.st:
            if y.ndim == 1:
                a, b = nodes
                if a >= 0:
                    Y[:, a, a] += y
                if b >= 0:
                    Y[:, b, b] += y
                if a >= 0 and b >= 0:
                    Y[:, a, b] -= y
                    Y[:, b, a] -= y
            else:
                for i, ni in enumerate(nodes):
                    for j, nj in enumerate(nodes):
                        if ni >= 0 and nj >= 0:
                            Y[:, ni, nj] += y[:, i, j]
        pi = [s.idx[p] for p in ports]
        z = np.asarray(z0s, float)
        rhs = np.zeros((len(s.f), N, len(pi)), complex)
        for k, p in enumerate(pi):
            Y[:, p, p] += 1.0 / z[k]
            rhs[:, p, k] = 1.0 / z[k]
        V = np.linalg.solve(Y, rhs)
        S = np.empty((len(s.f), len(pi), len(pi)), complex)
        for i in range(len(pi)):
            for k in range(len(pi)):
                S[:, i, k] = 2 * V[:, pi[i], k] * np.sqrt(z[k] / z[i]) - (i == k)
        return S


def s2y(S, z0=50.0):
    I = np.eye(S.shape[-1])
    return np.array([np.linalg.solve((I + x).T, (I - x).T).T for x in S]) / z0


_S2P = {}


def read_s2p(member, f_out):
    """Mini-Circuits S2P ('# Hz S dB R 50'), linear interpolation of real and imaginary parts onto f_out."""
    if member not in _S2P:
        with zipfile.ZipFile(ZIP) as z:
            rows = [[float(v) for v in l.split()[:9]] for l in io.TextIOWrapper(z.open(member))
                    if l.strip() and l[0] not in '!#']
        _S2P[member] = np.array(rows)
    a = _S2P[member]
    cx = lambda i: 10 ** (a[:, i] / 20) * np.exp(1j * np.deg2rad(a[:, i + 1]))
    ip = lambda v: np.interp(f_out, a[:, 0], v.real) + 1j * np.interp(f_out, a[:, 0], v.imag)
    S = np.empty((len(f_out), 2, 2), complex)
    S[:, 0, 0], S[:, 1, 0], S[:, 0, 1], S[:, 1, 1] = ip(cx(1)), ip(cx(3)), ip(cx(5)), ip(cx(7))
    return S


S2P_NOM = 'PGA-103+_5V_Plus25DegC.s2p'


def s2p_supply_files():
    with zipfile.ZipFile(ZIP) as z:
        return sorted(m for m in z.namelist() if any(v in m for v in ('_4.75V_', '_5V_', '_5.25V_')))


# ============================================================================== 4. the network
def downstream(f, p, lands, member=S2P_NOM, stab=True, lna=True):
    """Everything from LNA_IN onwards as a 2-port (lin, t0) Y matrix: stabiliser, PGA-103+, bias choke, C9,
    50 ohm link, low-pass / impedance step, star, seven terminated branches, one branch line to tuner port t0."""
    n = Net(f)
    e4 = p['esl0402']
    if stab:                                                           # L4 - R6 - C5
        n.L('lin', 's1', L4_390['L'], q=L4_390['q'], fq=L4_390['fq'], srf=L4_390['srf'])
        n.R('s1', 's2', 100.0)
        n.C('s2', 'gnd', 1000.0, esr=p['esr0402'], esl_nh=e4)
    n.sblock(('lin', 'lout'), read_s2p(member, f))
    n.L('lout', 'vdd', L5_220['L'], q=L5_220['q'], fq=L5_220['fq'], srf=L5_220['srf'])       # L5
    n.C('vdd', 'gnd', 100.0, esr=p['esr0402'], esl_nh=e4)             # C6
    n.C('vdd', 'gnd', 1e5, esr=0.05, esl_nh=0.5)                      # C7 (FB1 / C8 behind it)
    n.C('lout', 'k0', 1000.0, esr=p['esr0402'], esl_nh=e4)            # C9
    n.tline('k0', 'f0', p['link_mm'], **LINE50)                       # RF_LINK50
    cl = lambda *ls: sum(lands.c(l, False) for l in ls)
    n.C('f0', 'gnd', p['Ca'] + cl('C0402', 'LQW15'), esr=p['esr0402'], esl_nh=e4)            # C10 + lands
    n.lqw15('f0', 'f1', p['La'])                                                             # L6
    n.C('f1', 'gnd', p['Cb'] + cl('LQW15', 'C0402', 'LQW15'), esr=p['esr0402'], esl_nh=e4)   # C11 + lands
    n.lqw15('f1', 'f2', p['Lb'])                                                             # L7
    n.C('f2', 'gnd', p['Cc'] + cl('LQW15', 'C0402', 'LQW15'), esr=p['esr0402'], esl_nh=e4)   # C12 + lands
    n.lqw15('f2', 'star', p['Lm'])                                                           # L8
    cstar = cl('LQW15') + 9 * cl('R0402')                             # RF_STAR lands: L8.2, R19.1, R11-R18 pads
    n.C('star', 'gnd', p['Cisl'] if p['Cisl'] > 0 else cstar, esr=0.05)   # V6: the island copper includes the lands
    n.R('star', 'gnd', 1e4)                                           # R19
    n.R('star', 'gnd', (75.0 + 74.4) / 7)                             # seven branches, each 75R + a terminated line
    n.Z('star', 'r0', 75.0 + 1j * n.w * e4 * 1e-9)                    # the branch that is reported
    n.C('r0', 'gnd', cl('R0402'), esr=0.05)
    n.tline('r0', 't0', p['branch_mm'], **LINE75)
    return s2y(n.sparams(['lin', 't0'], [50.0, 50.0]), 50.0)


def frontend(f, p, lands, Yd):
    """Antenna port 'ant' (75 ohm) ... LNA_IN, with the downstream 2-port Yd; returns the 2-port S (ant, t0), 75 ohm."""
    n = Net(f)
    t, case, e4, r4 = p['topo'], p['case'], p['esl0402'], p['esr0402']
    w = n.w
    nc = lambda node: lands.node(t, node, case)
    # --- J1
    n.C('ant', 'gnd', p['Cj1'], esr=0.05)
    n.Z('ant', 'j1', 1j * w * p['Lexit'] * 1e-9 + 0.02)
    n.tline('j1', 'a', p['len_j1'], **LINE75)
    # --- antenna cluster: GDT1 (+ R1, C1 pad 1 unless the series part separates them)
    n.C('a', 'gnd', p['Cgdt'], esr=0.5, esl_nh=p['Lgdt'])
    n.C('a', 'gnd', max(nc('ant') + p['dCant'], 1e-3), esr=0.05)
    r1 = 'a3' if t == 'A' else 'a'
    if t == 'A':
        if p['L9']:
            n.lqw15('a', 'a3', p['L9'], extra_nh=p['Llink'])
        else:
            n.Z('a', 'a3', 0.02 + 1j * w * (e4 + p['Llink']) * 1e-9)   # 0 ohm link
        n.C('a3', 'gnd', nc('a3'), esr=0.05)
    n.y(r1, 'gnd', 1e-6 + 1j * w * p['Cr1'] * 1e-12)                  # R1 1 Mohm
    c1b = 'b0' if t in ('B', 'B2') else 'b'
    n.C(r1, c1b, 1000.0, esr=p['esr0805'], esl_nh=p['esl0805'])       # C1
    if t in ('B', 'B2'):
        n.C('b0', 'gnd', nc('b0'), esr=0.05)
        if p['L9']:
            n.lqw15('b0', 'b', p['L9'], extra_nh=p['Llink'])
        else:
            n.Z('b0', 'b', 0.02 + 1j * w * (e4 + p['Llink']) * 1e-9)
    dn = 'b0' if t == 'B2' else 'b'
    n.C(dn, 'gnd', p['Ctvs'], esr=0.5, esl_nh=p['Ltvs'])              # D1
    n.y(dn, 'gnd', 1e-5 + 1j * w * 0.03e-12)                          # R2 100 k
    n.C('b', 'gnd', max(nc('b') + p['dCb'], 1e-3), esr=0.05)
    # --- high-pass C2 - L2 - C3 - L3, pad link R4, C4
    n.C('b', 'c2', p['C2'], esr=r4, esl_nh=e4)
    n.tline('c2', 'n1', p['seg'], **LINE75)
    n.C('n1', 'gnd', nc('n1'), esr=0.05)
    n.lqw15('n1', 'gnd', p['L2'])
    n.C('n1', 'c3', p['C3'], esr=r4, esl_nh=e4)
    n.tline('c3', 'n2', p['seg'], **LINE75)
    n.C('n2', 'gnd', nc('n2'), esr=0.05)
    n.lqw15('n2', 'gnd', p['L3'])
    n.Z('n2', 'r4', 0.02 + 1j * w * e4 * 1e-9)                        # R4 = 0 ohm (pi-pad at 0 dB)
    n.tline('r4', 'n3', p['seg'], **LINE75)
    n.C('n3', 'gnd', nc('n3'), esr=0.05)
    n.C('n3', 'c4', p['C4'], esr=r4, esl_nh=e4)
    n.tline('c4', 'lin', p['seg'], **LINE75)
    n.C('lin', 'gnd', nc('lin'), esr=0.05)
    n.nport(('lin', 't0'), Yd)
    return n.sparams(['ant', 't0'], [75.0, 75.0])


db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))
F_UHF = np.array([470, 500, 530, 560, 590, 620, 650, 680, 710, 740, 770, 800, 830, 862]) * 1e6
F_VHF = np.array([174, 185, 200, 215, 230]) * 1e6
F_FM = np.array([88, 98, 108]) * 1e6
F_OPT = np.concatenate([F_FM, F_VHF, F_UHF])
F_TAB = np.array([88, 108, 174, 200, 230, 470, 560, 650, 740, 800, 862]) * 1e6


class Model:
    """Caches the downstream 2-port per (frequency grid, S2P file, downstream parameters)."""
    DKEYS = ('Ca', 'La', 'Cb', 'Lb', 'Cc', 'Lm', 'link_mm', 'branch_mm', 'esl0402', 'esr0402', 'Cisl')

    def __init__(self, lands):
        self.lands, self.cache = lands, {}

    def S(self, f, p, member=S2P_NOM):
        key = (f.tobytes(), member) + tuple(p[k] for k in self.DKEYS)
        if key not in self.cache:
            self.cache[key] = downstream(f, p, self.lands, member)
        return frontend(f, p, self.lands, self.cache[key])

    def rl_gain(self, f, p, member=S2P_NOM):
        S = self.S(f, p, member)
        return -db(S[:, 0, 0]), db(S[:, 1, 0])


def figures(model, p, member=S2P_NOM):
    rl, g = model.rl_gain(F_OPT, p, member)
    fm, vhf, uhf = slice(0, 3), slice(3, 8), slice(8, None)
    return dict(rl_uhf=rl[uhf].min(), rl_vhf=rl[vhf].min(), g_uhf=g[uhf], g_vhf=g[vhf], g_fm=g[fm].max(),
                rl=rl, g=g)


# ============================================================================== 5. search
C_E12 = [5.6, 6.8, 8.2, 10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82, 100]
L9_SET = [0, 1.5, 2.4, 2.7, 3.0, 3.9, 4.3, 4.7, 5.1, 6.2, 6.8, 7.5, 8.2, 9.1, 10, 11, 12, 13, 15]
LSH_SET = [18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47]


def score(fig, ref):
    """Larger is better.  Hard limits (brief): no more than 0.2 dB below the reference gain anywhere in UHF or band
    III, band III return loss not below the spec 02 promise (7.3 dB), FM gain not above the reference + 1 dB."""
    ok = ((fig['g_uhf'] - ref['g_uhf']).min() >= -0.2 and (fig['g_vhf'] - ref['g_vhf']).min() >= -0.2
          and fig['rl_vhf'] >= 7.3 and fig['g_fm'] <= ref['g_fm'] + 1.0)
    return (ok, fig['rl_uhf'])


def search(model, ref, case='S18', log=print):
    best = []
    t0 = time.time()
    # stage 1: only the series part, present high-pass values
    log('  stage 1: series part only, high-pass as built (C2 22p, L2 = L3 30n, C3 10p, C4 47p)')
    log('    topo   L9    RL UHF min   RL III min   dG UHF min   dG III min   FM max')
    for topo in ('A', 'B', 'B2'):
        for l9 in L9_SET:
            p = with_(topo=topo, L9=l9 or None, case=case)
            fg = figures(model, p)
            log(f'    {topo:3s} {l9:5.1f}   {fg["rl_uhf"]:8.2f}   {fg["rl_vhf"]:9.2f}   '
                f'{(fg["g_uhf"] - ref["g_uhf"]).min():9.2f}   {(fg["g_vhf"] - ref["g_vhf"]).min():9.2f}   {fg["g_fm"]:7.2f}')
    # stage 2: everything
    log('  stage 2: full grid (topology x L9 x C2 x L2 = L3 x C3 x C4), limits as in score()')
    for topo in ('A', 'B'):
        for l9 in L9_SET:
            for c2, lsh, c3, c4 in itertools.product([12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 100], LSH_SET,
                                                     [5.6, 6.8, 8.2, 10, 12, 15, 18, 22],
                                                     [15, 18, 22, 27, 33, 39, 47, 56, 68, 100]):
                p = with_(topo=topo, L9=l9 or None, C2=c2, L2=lsh, L3=lsh, C3=c3, C4=c4, case=case)
                fg = figures(model, p)
                ok, s = score(fg, ref)
                if ok:
                    best.append((s, topo, l9, c2, lsh, c3, c4, fg['rl_vhf'], (fg['g_uhf'] - ref['g_uhf']).min(),
                                 (fg['g_vhf'] - ref['g_vhf']).min(), fg['g_fm']))
    best.sort(reverse=True)
    log(f'  {len(best)} admissible sets, {time.time() - t0:.0f} s.  Best 25:')
    log('    RL UHF min  topo  L9    C2    L2=L3  C3    C4    RL III  dG UHF  dG III  FM max')
    for b in best[:25]:
        log('    %8.2f    %-3s %5.1f %5.1f %5.1f %5.1f %5.1f  %6.2f  %6.2f  %6.2f  %6.2f' % b)
    return best


# ============================================================================== 6. tolerance run
S2P_FILES = None


def tolerance(model, p, n=1500, seed=20261202, link_tol=5.0):
    """Monte Carlo, every quantity uniform inside its tolerance (no credit for a bell shape):
       inductors +-2 % (L8 +-0.1 nH), capacitors +-5 % (5.6 / 6.8 / 8.2 pF: +-0.25 pF), land estimate +-0.3 pF on the
       antenna cluster and +-0.3 pF on the RF_B cluster, gas tube 0.3-0.5 pF, TVS 0.3-0.55 pF, J1 pin +-0.1 pF,
       ESL 0.3-0.5 nH (0402) / 0.5-0.8 nH (0805), exit track 0.5-1.5 nH, cluster copper 0.1-0.6 nH, tracks
       +-50 %, 50 ohm link length +-link_tol mm (routing + eeff) and impedance +-7 %, LNA file drawn from the nine
       4.75 / 5.0 / 5.25 V x -45 / +25 / +85 C files; when Cisl is set (layout), the star island copper +-10 %
       (prepreg thickness and Dk), drawn last so that a run with Cisl = 0 keeps every earlier draw.
       Returns arrays (n, len(F_OPT)) of return loss and gain."""
    global S2P_FILES
    if S2P_FILES is None:
        S2P_FILES = s2p_supply_files()
    rng = np.random.default_rng(seed)
    u = lambda a, b: float(rng.uniform(a, b))
    rel = lambda v, t: v * u(1 - t, 1 + t)
    capt = lambda v: v + u(-0.25, 0.25) if v < 10 else rel(v, 0.05)
    RL, G = [], []
    z50 = LINE50['z0']
    try:
        for _ in range(n):
            q = dict(p)
            for k in ('L2', 'L3', 'La', 'Lb'):
                q[k] = rel(p[k], 0.02)
            q['Lm'] = p['Lm'] + u(-0.1, 0.1)
            for k in ('C2', 'C3', 'C4', 'Ca', 'Cb', 'Cc'):
                q[k] = capt(p[k])
            q.update(dCant=u(-0.3, 0.3), dCb=u(-0.3, 0.3), Cgdt=u(0.3, 0.5), Ctvs=u(0.3, 0.55),
                     Cj1=p['Cj1'] + u(-0.1, 0.1), esl0402=u(0.3, 0.5), esl0805=u(0.5, 0.8), Lexit=u(0.5, 1.5),
                     Llink=u(0.1, 0.6), len_j1=rel(p['len_j1'], 0.5), seg=rel(p['seg'], 0.5),
                     link_mm=p['link_mm'] + u(-link_tol, link_tol))
            l9_scale = u(0.98, 1.02)
            LINE50['z0'] = z50 * u(0.93, 1.07)
            member = S2P_FILES[int(rng.integers(len(S2P_FILES)))]
            if p['Cisl'] > 0:
                q['Cisl'] = rel(p['Cisl'], 0.10)
            yd = downstream(F_OPT, q, model.lands, member)
            if p['L9']:
                # the tolerance of L9 is applied through the loss-free series term so that the catalogue Q / SRF stay
                q['Llink'] += p['L9'] * (l9_scale - 1)
            S = frontend(F_OPT, q, model.lands, yd)
            RL.append(-db(S[:, 0, 0]))
            G.append(db(S[:, 1, 0]))
    finally:
        LINE50['z0'] = z50
    return np.array(RL), np.array(G)


# ============================================================================== 7. report
FINAL = dict(topo='B', L9=13.0)                           # C2 / L2 / L3 / C3 / C4 stay 22p / 30n / 30n / 10p / 47p
VARIANT_U_OLD = dict(C2=12.0, L2=13.0, L3=13.0, C3=3.3, C4=6.8)
VARIANT_U_NEW = dict(C2=6.8, L2=15.0, L3=10.0, C3=3.9, C4=10.0)
F_REP = np.array([174, 230, 470, 650, 800, 862]) * 1e6
UHF, VHF, FM = slice(8, None), slice(3, 8), slice(0, 3)


def mu_factor(S):
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    d = s11 * s22 - s12 * s21
    return np.minimum((1 - abs(s11) ** 2) / (abs(s22 - d * np.conj(s11)) + abs(s12 * s21)),
                      (1 - abs(s22) ** 2) / (abs(s11 - d * np.conj(s22)) + abs(s12 * s21)))


def y2s(Y, z0=50.0):
    I = np.eye(2)
    return np.array([np.linalg.solve((I + z0 * y).T, (I - z0 * y).T).T for y in Y])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--search', action='store_true', help='re-run the full value grid (about 5 minutes)')
    ap.add_argument('--recompute', action='store_true', help='re-run the field solver instead of using the cache')
    ap.add_argument('--runs', type=int, default=2000, help='Monte Carlo runs (default 2000)')
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    lines = []

    def log(*s):
        t = ' '.join(str(x) for x in s)
        print(t, flush=True)
        lines.append(t)

    row = lambda name, v, fmt='%7.2f': log('  %-34s' % name + ''.join(fmt % x for x in v))
    import hashlib
    log('antenna_match.py - OctoTuner antenna-side network as built (rulings S1, S18)')
    log(f'PGA-103+ S-parameters: {ZIP.relative_to(OCTO)}  sha256 {hashlib.sha256(ZIP.read_bytes()).hexdigest()[:16]}...  '
        f'nominal file {S2P_NOM}')

    # ------------------------------------------------------------------ 1. lands
    log('\n=== 1. Land capacitance (JLC04161H-7628; parallel plate + fringe from the 2-D field solution)')
    log(f'  parallel plate: L1-L2 {H12} mm Dk {DK12}: {CPP_L2:.4f} pF/mm2;  L1-L3 through the cut-out '
        f'{H13:.4f} mm (prepreg {H12 + T_IN:.4f} Dk {DK12} + core {H_CORE:.4f} Dk {DK_CORE}): {CPP_L3:.4f} pF/mm2')
    tab = fringe_table(a.recompute, log)
    for name, w, z0, ee in (('RF75 0.14 mm', 0.14, 74.4, 3.27), ('RF50 0.35 mm', 0.35, 50.1, 3.30)):
        c, wq = tab['check'][name]
        log(f'  solver check, {name} over solid L2: C\' = {c * 1e3:.1f} pF/m; spec 05 2.3 ({z0} ohm, eeff {ee}) implies '
            f'{np.sqrt(ee) / (C0 * z0) * 1e6:.1f} pF/m (the solver has no solder mask)')
    log('  fringe per mm of land edge [pF/mm] against land width [mm]:')
    row('land width', tab['w'], '%8.2f')
    row(f'solid L2, L1 pour at {POUR_SOLID} mm', tab['solid'], '%8.4f')
    for m, v in tab['cut'].items():
        row(f'cut-out, L2 edge and L1 pour at {m} mm', v, '%8.4f')
    lands = Lands(tab)
    log(f'  per land [pF], cut-out margin {MARGIN} mm (parallel plate / with fringe):')
    log('    land        size mm         solid L2          over the cut-out')
    for k, (x, y) in LAND.items():
        log(f'    {k:9s} {x:5.3f} x {y:5.3f}   {lands.pp(k, False):5.3f} / {lands.c(k, False):5.3f}     '
            f'{lands.pp(k, True):5.3f} / {lands.c(k, True):5.3f}')
    log('  margin study: lands of the antenna cluster (GDT1.1 + R1.1 + C1.1) over the cut-out, pF:')
    for m in tab['cut']:
        lm = Lands(tab, float(m))
        log(f'    margin {m} mm: {lm.c("GDT", True) + lm.c("R1206", True) + lm.c("C0805", True):.3f}')
    log('  node totals [pF] = lands (+ device).  J1 pin 0.39 pF sits ahead of the 3.8 mm track and is listed apart.')
    log('    case    circuit            antenna cluster (+0.40 GDT)   C1.2 / L9.1 node   RF_B (+0.40 TVS)')
    for case in CASES:
        for t in ('0', 'B'):
            aN, b0, bN = lands.node(t, 'ant', case), lands.node(t, 'b0', case), lands.node(t, 'b', case)
            log(f'    {case:6s}  {"before S18" if t == "0" else "with L9 (final)":17s}  {aN:5.2f}  ({aN + 0.40:4.2f})'
                f'                  {b0:5.2f}              {bN:5.2f}  ({bN + 0.40:4.2f})')
    log('  fixed nodes over solid L2: HPF_N1 %.2f, HPF_N2 %.2f, ATT_N %.2f, LNA_IN %.2f pF'
        % tuple(lands.node('0', n, 'S18') for n in ('n1', 'n2', 'n3', 'lin')))
    model = Model(lands)

    # ------------------------------------------------------------------ cross-check against spec 02
    class NoLands:
        c = staticmethod(lambda *a: 0.0)
        node = staticmethod(lambda *a: 0.0)
    fx = np.array([174, 200, 230, 470, 560, 650, 740, 862]) * 1e6
    rl, g = Model(NoLands()).rl_gain(fx, with_(Cj1=0.0, Cgdt=0.0, dCant=0.8, Ctvs=0.4, dCb=0.1, Lexit=1e-3, len_j1=0.0,
                                                  seg=0.0, link_mm=0.0, branch_mm=0.0, Cr1=0.0))
    log('\n=== Cross-check: this model under the assumptions of spec 02 (0.8 pF at RF_ANT, 0.5 pF at RF_B, no lands,')
    log('    no tracks, no link, no branch line) against spec 02 section 6')
    row('f [MHz]', fx / 1e6, '%7.0f')
    row('return loss, this model', rl)
    row('return loss, spec 02', [7.4, 13.9, 7.3, 14.1, 14.3, 15.5, 12.5, 10.1])
    row('gain, this model', g)
    row('gain, spec 02', [10.1, 11.7, 11.0, 8.4, 7.0, 6.0, 5.1, 3.8])

    # ------------------------------------------------------------------ 2. before S18
    log('\n=== 2. Circuit before S18 (no series part; C2 22p, L2 = L3 30n, C3 10p, C4 47p), 85 mm link, 60 mm branch')
    row('f [MHz]', F_TAB / 1e6, '%7.0f')
    for case in CASES:
        rl, g = model.rl_gain(F_TAB, with_(case=case))
        row(f'{case}: return loss at J1 [dB]', rl)
        row(f'{case}: gain J1 -> tuner port [dB]', g)
    ref = figures(model, with_(case='S18'))
    log(f'  S18 cut-out, 470-862 MHz: minimum return loss {ref["rl_uhf"]:.2f} dB; 174-230 MHz: {ref["rl_vhf"]:.2f} dB')

    # ------------------------------------------------------------------ 3. position and value of the series part
    log('\n=== 3. Series 0402 part: position and value (S18 cut-out, high-pass values unchanged)')
    log('  A = J1 / GDT1 - L9 - R1 / C1;  B = C1 - L9 - D1 / R2 / C2;  B2 = C1 / D1 / R2 - L9 - C2;  0.0 = 0 ohm link')
    log('  minimum return loss 470-862 MHz [dB]:')
    row('L9 [nH]', L9_SET, '%6.1f')
    for t in ('A', 'B', 'B2'):
        row(f'position {t}', [figures(model, with_(topo=t, L9=l or None))['rl_uhf'] for l in L9_SET], '%6.2f')
    log('  position B, gain relative to the circuit before S18 [dB] (minimum over 470-862 / over 174-230 MHz):')
    fgs = [figures(model, with_(topo='B', L9=l or None)) for l in L9_SET]
    row('UHF', [(x['g_uhf'] - ref['g_uhf']).min() for x in fgs], '%6.2f')
    row('band III', [(x['g_vhf'] - ref['g_vhf']).min() for x in fgs], '%6.2f')

    # ------------------------------------------------------------------ 4. high-pass values
    log('\n=== 4. High-pass values with the series part in position B (limits: gain not more than 0.2 dB below section 2')
    log('       anywhere in UHF or band III, band III return loss >= 7.3 dB (spec 02), FM gain not more than 1 dB higher)')
    t0 = time.time()
    best = []
    for l9, c2, l2, l3, c3, c4 in itertools.product([11, 12, 13, 15], [18, 22, 27, 33, 39], [24, 27, 30, 33, 36, 39],
                                                    [24, 27, 30, 33, 36, 39], [8.2, 10, 12, 15], [33, 39, 47, 56, 68, 100]):
        fg = figures(model, with_(topo='B', L9=l9, C2=c2, L2=l2, L3=l3, C3=c3, C4=c4))
        ok, s = score(fg, ref)
        if ok:
            best.append((s, l9, c2, l2, l3, c3, c4, fg['rl_vhf'], (fg['g_uhf'] - ref['g_uhf']).min(),
                         (fg['g_vhf'] - ref['g_vhf']).min(), fg['g_fm']))
    best.sort(reverse=True)
    log(f'  17280 sets on the stocked grid, {len(best)} admissible ({time.time() - t0:.0f} s).  Best 8, and the set chosen:')
    log('    RL UHF   L9    C2    L2    L3    C3    C4     RL III  dG UHF  dG III  gain at FM (max 88-108)')
    fmt = '    %6.2f  %4.1f  %4.1f  %4.1f  %4.1f  %4.1f  %5.1f   %5.2f   %5.2f   %5.2f   %6.2f'
    for b in best[:8]:
        log(fmt % b)
    fin = with_(**FINAL)
    ff = figures(model, fin)
    log((fmt + '   <- chosen') % (ff['rl_uhf'], fin['L9'], fin['C2'], fin['L2'], fin['L3'], fin['C3'], fin['C4'], ff['rl_vhf'],
                                 (ff['g_uhf'] - ref['g_uhf']).min(), (ff['g_vhf'] - ref['g_vhf']).min(), ff['g_fm']))
    log('  unconstrained optimum of the same grid (band III given up): %.2f dB' % max(
        figures(model, with_(topo='B', L9=11, C2=c2, L2=24, L3=24, C3=12, C4=33))['rl_uhf'] for c2 in (33, 39)))
    log('  tolerance run (section 7 method, 1000 runs) of three candidates: minimum return loss 470-862 MHz, worst / 5 % / median')
    for name, kw in (('L9 13, 22p / 30n / 30n / 10p / 47p (chosen)', {}), ('L9 13, C2 27p', dict(C2=27.0)),
                     ('L9 12, 27p / 30n / 24n / 12p / 56p', dict(L9=12.0, C2=27.0, L3=24.0, C3=12.0, C4=56.0))):
        RLc, _ = tolerance(model, with_(**dict(FINAL, **kw)), n=1000)
        mc = RLc[:, UHF].min(axis=1)
        log('    %-44s %5.2f / %5.2f / %5.2f dB' % (name, mc.min(), np.percentile(mc, 5), np.median(mc)))
    if a.search:
        log('  --search: full grid')
        search(model, ref, log=log)

    # ------------------------------------------------------------------ 5. final values
    log('\n=== 5. Final values: L9 13 nH in position B, C2 22p, L2 = L3 30n, C3 10p, C4 47p; 85 mm link, 60 mm branch')
    row('f [MHz]', F_TAB / 1e6, '%7.0f')
    for case in CASES:
        rl, g = model.rl_gain(F_TAB, with_(case=case, **FINAL))
        row(f'{case}: return loss at J1 [dB]', rl)
        row(f'{case}: gain J1 -> tuner port [dB]', g)
    rl0, g0 = model.rl_gain(F_TAB, with_(case='S18'))
    rl1, g1 = model.rl_gain(F_TAB, fin)
    row('S18: gain change against section 2', g1 - g0)
    for case in CASES:
        fg = figures(model, with_(case=case, **FINAL))
        log(f'  {case}: minimum return loss 470-862 MHz {fg["rl_uhf"]:.2f} dB at '
            f'{F_OPT[UHF][int(np.argmin(fg["rl"][UHF]))] / 1e6:.0f} MHz; 174-230 MHz {fg["rl_vhf"]:.2f} dB')
    log('  table for docs/footprints/rf.md (return loss / gain, dB):')
    log('    f MHz | ' + ' | '.join(f'{c}' for c in ('(a) solid L2', '(b) S1 cut-out', '(c) S18 cut-out', 'before S18, S18 cut-out')))
    cols = [model.rl_gain(F_REP, with_(case=c, **FINAL)) for c in CASES] + [model.rl_gain(F_REP, with_(case='S18'))]
    for i, f in enumerate(F_REP):
        log(f'    {f / 1e6:5.0f} | ' + ' | '.join(f'{rl[i]:5.1f} / {g[i]:+5.1f}' for rl, g in cols))
    yd = downstream(F_TAB, fin, lands)
    n_loss = frontend(F_TAB, with_(link_mm=0.0, branch_mm=0.0, **FINAL), lands, downstream(
        F_TAB, with_(link_mm=0.0, branch_mm=0.0, **FINAL), lands))
    row('for reference: gain with no link / branch line', db(n_loss[:, 1, 0]))
    log('  variant U (UHF only), S18 cut-out, L9 13 nH fitted:')
    for name, u in (('old values 12p / 13n / 13n / 3.3p / 6.8p', VARIANT_U_OLD), ('new values 6.8p / 15n / 10n / 3.9p / 10p', VARIANT_U_NEW)):
        rl, g = model.rl_gain(F_TAB, with_(**FINAL, **u))
        fg = figures(model, with_(**FINAL, **u))
        row(f'U {name[:10]}: return loss', rl)
        row(f'U {name[:10]}: gain', g)
        log(f'    {name}: minimum return loss 470-862 MHz {fg["rl_uhf"]:.2f} dB, gain 88-108 MHz <= {fg["g_fm"]:.1f} dB')

    # ------------------------------------------------------------------ 6. sensitivities
    log('\n=== 6. Sensitivity of the final circuit (S18 cut-out): minimum return loss 470-862 MHz [dB]')
    log('  50 ohm link length (the LNA input moves with its load: |S12 S21| = 0.57, load VSWR 1.7-2.0):')
    lk = list(range(60, 115, 5))
    row('link [mm]', lk, '%6.0f')
    row('with L9 13 nH', [figures(model, with_(link_mm=float(x), **FINAL))['rl_uhf'] for x in lk], '%6.2f')
    row('before S18', [figures(model, with_(link_mm=float(x)))['rl_uhf'] for x in lk], '%6.2f')
    log('  one quantity at a time (low / nominal / high):')
    for name, key, lo, hi in (('land estimate, antenna cluster -0.3 / +0.3 pF', 'dCant', -0.3, 0.3),
                              ('land estimate, RF_B -0.3 / +0.3 pF', 'dCb', -0.3, 0.3),
                              ('gas tube 0.3 / 0.5 pF', 'Cgdt', 0.3, 0.5), ('TVS 0.3 / 0.55 pF', 'Ctvs', 0.3, 0.55),
                              ('J1 pin 0.29 / 0.49 pF', 'Cj1', 0.29, 0.49), ('J1 exit track 0.5 / 1.5 nH', 'Lexit', 0.5, 1.5),
                              ('copper between lands 0.1 / 0.6 nH', 'Llink', 0.1, 0.6),
                              ('0402 ESL 0.3 / 0.5 nH', 'esl0402', 0.3, 0.5), ('tracks 0.5 / 1.5 mm per part', 'seg', 0.5, 1.5)):
        v = [figures(model, with_(**FINAL, **{key: x}))['rl_uhf'] for x in (lo, BASE[key], hi)]
        log('    %-46s %6.2f %6.2f %6.2f' % (name, *v))
    log('  the nine supply / temperature files of the LNA:  ' + ' '.join(
        '%.2f' % figures(model, fin, m)['rl_uhf'] for m in s2p_supply_files()))
    log('  first-article tuning of L9: best stocked value if the lands differ from the estimate (both clusters together)')
    log('  and for three link lengths; in brackets the minimum return loss it gives:')
    for lm in (75.0, 85.0, 95.0):
        t = []
        for dc in (-0.3, 0.0, 0.3):
            r = [(figures(model, with_(topo='B', L9=l, dCant=dc, dCb=dc, link_mm=lm))['rl_uhf'], l) for l in L9_SET if l]
            t.append('dC %+.1f pF: %4.1f nH (%.1f dB)' % (dc, max(r)[1], max(r)[0]))
        log(f'    link {lm:.0f} mm:  ' + ';  '.join(t))

    # ------------------------------------------------------------------ 7. tolerance
    log(f'\n=== 7. Tolerance run, final circuit, S18 cut-out, {a.runs} runs, uniform distributions (see tolerance())')
    RL, G = tolerance(model, fin, n=a.runs)
    idx = [int(np.argmin(abs(F_OPT - f))) for f in F_REP]
    row('f [MHz]', F_REP / 1e6, '%7.0f')
    row('return loss: worst', RL[:, idx].min(axis=0))
    row('return loss: 5 % point', np.percentile(RL[:, idx], 5, axis=0))
    row('return loss: median', np.median(RL[:, idx], axis=0))
    row('gain: minimum', G[:, idx].min(axis=0))
    row('gain: median', np.median(G[:, idx], axis=0))
    row('gain: maximum', G[:, idx].max(axis=0))
    mu, mv = RL[:, UHF].min(axis=1), RL[:, VHF].min(axis=1)
    log(f'  minimum over 470-862 MHz: worst {mu.min():.2f} dB, 5 % point {np.percentile(mu, 5):.2f} dB, median '
        f'{np.median(mu):.2f} dB; runs with >= 10 dB: {100 * (mu >= 10).mean():.0f} %, with >= 8 dB: {100 * (mu >= 8).mean():.0f} %')
    log(f'  minimum over 174-230 MHz: worst {mv.min():.2f} dB, 5 % point {np.percentile(mv, 5):.2f} dB, median {np.median(mv):.2f} dB')
    RL0, G0 = tolerance(model, with_(case='S18'), n=a.runs)
    m0 = RL0[:, UHF].min(axis=1)
    log(f'  same run for the circuit before S18: worst {m0.min():.2f} dB, 5 % point {np.percentile(m0, 5):.2f} dB, '
        f'median {np.median(m0):.2f} dB')
    RLs, Gs = tolerance(model, with_(case='solid', **FINAL), n=a.runs)
    ms = RLs[:, UHF].min(axis=1)
    log(f'  final circuit on a board WITHOUT any cut-out (solid L2): worst {ms.min():.2f} dB, median {np.median(ms):.2f} dB')

    # ------------------------------------------------------------------ 8. stability
    log('\n=== 8. Stability re-check with the 85 mm link: min(mu, mu\') of the 2-port LNA_IN -> tuner port, 10 MHz - 6 GHz')
    with zipfile.ZipFile(ZIP) as z:
        fa = np.array([float(l.split()[0]) for l in io.TextIOWrapper(z.open(S2P_NOM)) if l.strip() and l[0] not in '!#'])
    fs = fa[(fa >= 10e6) & (fa <= 6e9)]
    worst = (9.9, 0.0, '')
    for stab in (True, False):
        m = np.full(len(fs), 99.0)
        for member in s2p_supply_files():
            for lm in (60.0, 85.0, 110.0):
                m = np.minimum(m, mu_factor(y2s(downstream(fs, with_(link_mm=lm, **FINAL), lands, member, stab=stab))))
        log(f'  {"with" if stab else "without"} stabiliser L4 / R6 / C5: minimum {m.min():.3f} at {fs[int(m.argmin())] / 1e6:.0f} MHz '
            f'(nine LNA files, link 60 / 85 / 110 mm); > 1 means stable for any passive source, so L9 cannot change it')
    out = OUT / ('antenna_match_search.txt' if a.search else 'antenna_match.txt')
    out.write_text('\n'.join(lines) + '\n')
    print(f'\nwritten: {out.relative_to(OCTO)}')


if __name__ == '__main__':
    main()
