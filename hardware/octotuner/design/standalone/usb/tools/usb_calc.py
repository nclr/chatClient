#!/usr/bin/env python3
"""Numbers quoted in docs/footprints/usb.md section 6 and in the notes of design/sheets/usb.py (stdlib only).

    python3 design/standalone/usb/tools/usb_calc.py

The circuit is the one AFTER the audit rulings S11-S14 (docs/ARCHITECTURE.md section 8): U304 pin 5 on its own net,
root strap network 2.2 k / 22 k, stagger capacitors none / 100 n / 220 n / 470 n behind 100 k with 10 k at the
hub pin, 1 nF at every LDO EN pin.  The superseded networks appear only where the text says "history".

Datasheet figures used (files in docs/datasheets/):
  74LVC1G17 (Nexperia rev. 16, Table 8, -40..85 C): VT+ 1.29 / 1.5 / 1.71 V (min / typ / max) at VCC 3.0 V,
                                                     1.84 / 2.1 / 2.36 V at 4.5 V;
                                                     VT- 0.88 / 1.0 / 1.24 V at 3.0 V, 1.32 / 1.5 / 1.84 V at 4.5 V
                                                     (typ at 25 C; values for 3.3 V are interpolated linearly)
  USB2514B/Bi (DS00001692E Table 6-1): I/IS/IPD inputs VIL 0.8 V, VIH 2.0 V, leakage +-10 uA;
                                       IPD pull-down 35..90 uA at VIN = VDD33; IPU pull-up 35..90 uA at VIN = 0;
                                       O12 output: VOH >= 2.4 V at -12 mA, VDD33 = 3.3 V (the only VOH point given)
                                       Table 3-2: RESET_N = IS, VBUS_DET = I, PRTPWR = O12 / BC_EN = IPD, OCS_N = IPU
  TLV755P (TI, electrical characteristics): EN high >= 1.0 V, EN low <= 0.3 V, I_EN 10 nA
  USBLC6-2 (ST, Fig. 1): one diode from each I/O pin to pin 5 and one from GND to each I/O pin, clamp from pin 5 to GND
  KT-0603R (KENTO): VF 1.8..2.4 V
"""
from math import exp, log, sqrt

K, U, N = 1e3, 1e-6, 1e-9


def par(*r):
    return 1 / sum(1 / x for x in r)


def lin(v, v0, a0, v1, a1):
    return a0 + (a1 - a0) * (v - v0) / (v1 - v0)


def unplug(vbus, r303, r304, r307, c301, c302):
    """VBUS_UP(t), VBUS_SENSE(t) after the cable is pulled at t = 0 (exact, two capacitors):
         C301 dV1/dt = -V1 / R307 - (V1 - V2) / R303          V1 = VBUS_UP
         C302 dV2/dt =  (V1 - V2) / R303 - V2 / R304          V2 = VBUS_SENSE
       start: V1 = vbus, V2 = vbus x R304 / (R303 + R304).  Returns a function t -> (V1, V2)."""
    a, b = -(1 / r307 + 1 / r303) / c301, 1 / (r303 * c301)
    c, d = 1 / (r303 * c302), -(1 / r303 + 1 / r304) / c302
    tr, det = a + d, a * d - b * c
    l1, l2 = (tr + sqrt(tr * tr - 4 * det)) / 2, (tr - sqrt(tr * tr - 4 * det)) / 2      # both negative, l1 slow
    v1, v2 = vbus, vbus * r304 / (r303 + r304)
    # eigenvectors (b, l - a); solve v = p (b, l1 - a) + q (b, l2 - a)
    q = (v2 - (l1 - a) * v1 / b) / (l2 - l1)
    pp = v1 / b - q
    return lambda t: (b * (pp * exp(l1 * t) + q * exp(l2 * t)),
                      (l1 - a) * pp * exp(l1 * t) + (l2 - a) * q * exp(l2 * t)), -1 / l1, -1 / l2


def cross(f, level, which, t_hi=1.0):
    """Time at which component ``which`` of f(t) falls through ``level`` (bisection, monotonic decay)."""
    lo, hi = 0.0, t_hi
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid)[which] > level else (lo, mid)
    return hi


print('1. VBUS sense: R303 68k / R304 100k -> U305 74LVC1G17 (rail +3V3 = 3.3 V +-3 %: 3.20..3.40 V)')
R303, R304, R307, C301, C302 = 68 * K, 100 * K, 22 * K, 1 * U, 100 * N
k = R304 / (R303 + R304)
vtp_max = lin(3.40, 3.0, 1.71, 4.5, 2.36)
vtp_min = lin(3.20, 3.0, 1.29, 4.5, 1.84)
vtn_min = lin(3.20, 3.0, 0.88, 4.5, 1.32)
vtn_max = lin(3.40, 3.0, 1.24, 4.5, 1.84)
VTN33 = (lin(3.3, 3.0, 0.88, 4.5, 1.32), lin(3.3, 3.0, 1.0, 4.5, 1.5), lin(3.3, 3.0, 1.24, 4.5, 1.84))   # min, typ, max
print(f'   divider ratio {k:.4f}; VT+ {vtp_min:.2f}..{vtp_max:.2f} V, VT- {vtn_min:.2f}..{vtn_max:.2f} V (interpolated)')
print(f'   VBUS_OK = 1 guaranteed for VBUS >= {vtp_max / k:.2f} V; = 0 guaranteed for VBUS <= {vtn_min / k:.2f} V '
      f'(host port: 4.40..5.50 V)')
print(f'   over the hub\'s full supply range 3.0..3.6 V (figures on the schematic): = 1 for VBUS >= '
      f'{lin(3.6, 3.0, 1.71, 4.5, 2.36) / k:.2f} V, = 0 for VBUS <= {0.88 / k:.2f} V')
print(f'   VBUS_SENSE at VBUS 4.40 / 5.00 / 5.50 V: {4.4 * k:.2f} / {5 * k:.2f} / {5.5 * k:.2f} V (U305 input max 5.5 V)')
print(f'   filter: (R303 || R304) x C302 = {par(R303, R304) * C302 * 1e3:.2f} ms')

print('2. Ruling U4, "22 k across the VBUS sense capacitor": the two possible places for R307')
k2 = par(R304, R307) / (R303 + par(R304, R307))
print(f'   (a) across C302 (VBUS_SENSE - GND): divider becomes 68k / {par(R304, R307) / K:.2f}k = {k2:.4f};')
print(f'       VBUS_SENSE at VBUS 4.40 / 5.00 / 5.50 V = {4.4 * k2:.2f} / {5 * k2:.2f} / {5.5 * k2:.2f} V, '
      f'all below the minimum VT+ of {vtp_min:.2f} V')
print('       -> VBUS_OK never goes high, the root hub never leaves reset.  NOT USABLE.')
tau_a = (R303 + par(R304, R307)) * C301
print(f'       (and C301 would still discharge through 68k + 18k: tau = {tau_a * 1e3:.0f} ms)')
tau0 = (R303 + R304) * C301
tau1 = par(R307, R303 + R304) * C301
print(f'   (b) across C301 (VBUS_UP - GND), as built: divider unchanged; C301 discharges through R307 || (R303 + R304)')
print(f'       tau = {tau1 * 1e3:.2f} ms with R307 ({par(R307, R303 + R304) / K:.2f} k x 1 uF), {tau0 * 1e3:.0f} ms without it; '
      f'timing of the unplug: item 2a')
print(f'       load on VBUS: 5 V / 22k + 5 V / 168k = {5 / R307 * 1e3 + 5 / (R303 + R304) * 1e3:.3f} mA '
      f'(USB suspend allowance 2.5 mA); R307 dissipates {5.5 ** 2 / R307 * 1e3:.2f} mW at 5.5 V')

print('2a. Unplug (ruling S11): U304 pin 5 is on ESD_VCLAMP (C306 100 nF only), so nothing feeds VBUS_UP once the cable is out')
RPU = 1.5 * K                                   # upstream D+ pull-up of the root hub (USB 2.0: 1.5 k +-5 % to 3.0..3.6 V)
rl = par(R307, R303 + R304)
print('   history, the circuit as first captured (pin 5 on VBUS_UP): hub D+ pull-up -> L301 -> U304 I/O2 -> diode -> pin 5')
for vf in (0.5, 0.7):
    v = (3.3 - vf) * rl / (rl + RPU)
    print(f'      diode drop {vf:.1f} V (assumed, not a datasheet figure at 0.1 mA): VBUS_UP held at {v:.2f} V, '
          f'VBUS_SENSE {v * k:.2f} V; VT- of U305 is at most {VTN33[2]:.2f} V (3.3 V) -> VBUS_OK stays 1')
print('   as built: VBUS_UP decays from the host voltage through R307 || (R303 + R304); VBUS_SENSE follows behind C302')
f, t_slow, t_fast = unplug(5.0, R303, R304, R307, C301, C302)
print(f'      exact time constants (two capacitors): {t_slow * 1e3:.2f} ms and {t_fast * 1e3:.2f} ms')
print('      time until VBUS_SENSE crosses VT- of the 74LVC1G17 (VBUS_OK falls), VBUS 5.0 V, nominal parts, VCC 3.3 V:')
for name, vt in zip(('max', 'typ', 'min'), reversed(VTN33)):
    print(f'         VT- {name} {vt:.3f} V: {cross(f, vt, 1) * 1e3:5.1f} ms')
t_ok_typ = cross(f, VTN33[1], 1)
# envelope: host voltage 4.40..5.50 V, C301 / C302 +-10 %, resistors +-1 %, VT- at VCC 3.20 / 3.40 V
fa, _, _ = unplug(4.40, R303 * 0.99, R304 * 0.99, R307 * 0.99, C301 * 0.9, C302 * 0.9)
fb, _, _ = unplug(5.50, R303 * 1.01, R304 * 1.01, R307 * 1.01, C301 * 1.1, C302 * 1.1)
t_ok_min, t_ok_max = cross(fa, vtn_max, 1), cross(fb, vtn_min, 1)
print(f'      envelope: {t_ok_min * 1e3:.1f} ms (VBUS 4.40 V, C -10 %, R -1 %, VT- max {vtn_max:.2f} V at VCC 3.40 V) .. '
      f'{t_ok_max * 1e3:.1f} ms (VBUS 5.50 V, C +10 %, R +1 %, VT- min {vtn_min:.2f} V at VCC 3.20 V)')
print('         (C301 is 1 uF 50 V X5R 0603 with 5 V across it: its DC-bias loss, not in the tolerance, only shortens the times)')
t_rst = 10 * K * 100 * N * log(3.3 / 0.8)
print(f'      then HUB_RST_N: R305 10k x C305 100 nF = 1.00 ms, below VIL 0.8 V of RESET_N after {t_rst * 1e3:.2f} ms more: '
      f'root hub in reset {(t_ok_typ + t_rst) * 1e3:.1f} ms typ, {(t_ok_max + t_rst * 1.11) * 1e3:.1f} ms worst case after the unplug')
print(f'      VBUS_UP below 0.8 V (first-article criterion of S11): {cross(f, 0.8, 0) * 1e3:.1f} ms from 5.0 V nominal, '
      f'{cross(fb, 0.8, 0) * 1e3:.1f} ms worst case (5.5 V, C +10 %, R +1 %)')

print('3. Strap levels at RESET_N negation (hub input leakage +-10 uA, VDD33 3.0..3.6 V)')
print(f'   47k to GND (CFG_SEL1, NON_REM0 root): <= {10e-6 * 47 * K:.2f} V (VIL 0.8 V)')
print(f'   47k to the hub rail (NON_REM1, NON_REM0 leaf): >= {3.0 - 10e-6 * 47 * K:.2f} V at VDD 3.0 V (VIH 2.0 V)')
print(f'   100k instead of 47k would give {10e-6 * 100 * K:.2f} V / {3.0 - 10e-6 * 100 * K:.2f} V: no margin, hence 47k')
print(f'   10k to GND (CFG_SEL0): <= {10e-6 * 10 * K:.2f} V')
print(f'   root PRTPWR1/2 (BC_EN strap) with R322/R323 2.2k to GND at the pin and two leaf inputs (RESET_N, VBUS_DET, '
      f'+-10 uA each) behind 22k: <= {20e-6 * 2.2 * K * 1e3:.0f} mV -> 0  (C321 / C322 discharged; charged: item 6)')
print(f'   leaf PRTPWRn (BC_EN strap): 10k to GND at the pin (the pin\'s own +-10 uA: <= {10e-6 * 10 * K:.2f} V) plus the internal '
      f'pull-down; TLV755P EN 10 nA behind 100k: {10e-9 * 10 * K * 1e3:.1f} mV -> 0  (capacitor discharged; charged: item 5)')
print(f'   OCS_Nn with 10k to the hub rail (leaves OCS_N1-4, root OCS_N1/2 = R326 / R327, ruling S13): '
      f'>= {3.0 - 10e-6 * 10 * K:.2f} V -> inactive;')
print('      the IPU pull-up alone (35..90 uA) is what held the root pins before S13; root OCS_N3/4 (disabled ports) still rely on it')

print('4. PWR_EN_n as built (rulings S2 + S14): leaf PRTPWRn -> 100k -> PWR_EN_n; 10k strap pull-down at the hub pin;')
print('   stagger capacitor PWR_EN_n - GND none / 100 n / 220 n / 470 n (ports 1..4) plus 1 nF at the LDO EN pin in the cell')
RS, RPD, CEN = 100 * K, 10 * K, 1 * N
VLO, VHI = 0.3, 1.0                              # TLV755P: off guaranteed below 0.3 V, on guaranteed above 1.0 V
TOL_LO, TOL_HI = 0.9 * 0.99, 1.1 * 1.01          # capacitor +-10 %, resistor +-1 %
print(f'   high level at EN: hub VOH - 100k x 10 nA = VOH - {RS * 10e-9 * 1e3:.0f} mV (3.3 V nominal); EN needs >= {VHI:.1f} V')
print('   turn-on delay after PRTPWR rises: t = tau x ln(3.3 / (3.3 - Vth)), Vth = 0.3 .. 1.0 V (the two guaranteed limits;')
print('   the real threshold of one LDO is one value in between, typical not specified as a number)')
print('   port  C + 1 nF    tau       nominal C, Vth 0.3 .. 1.0 V    with C +-10 %, R +-1 %: earliest .. latest')
ON = {}
for port, c in ((1, 0), (2, 100 * N), (3, 220 * N), (4, 470 * N)):
    tau = RS * (c + CEN)
    on = (tau * log(3.3 / (3.3 - VLO)), tau * log(3.3 / (3.3 - VHI)))
    ON[port] = (on[0] * TOL_LO, on[1] * TOL_HI, on)
    print(f'    {port}    {(c + CEN) / N:4.0f} nF  {tau * 1e3:6.2f} ms   {on[0] * 1e3:6.3f} .. {on[1] * 1e3:6.3f} ms'
          f'             {on[0] * TOL_LO * 1e3:6.3f} .. {on[1] * TOL_HI * 1e3:6.3f} ms')
print('   separation between consecutive ports of one leaf when all four PRTPWR pins rise together:')
for vth in (VLO, 0.65, VHI):
    d = [RS * (c2 - c1) * log(3.3 / (3.3 - vth)) for c1, c2 in ((0, 100 * N), (100 * N, 220 * N), (220 * N, 470 * N))]
    print(f'      equal thresholds {vth:.2f} V, nominal parts: 1->2 {d[0] * 1e3:.2f} ms, 2->3 {d[1] * 1e3:.2f} ms, 3->4 {d[2] * 1e3:.2f} ms')
print('      guaranteed order (earliest of the later port after the latest of the earlier one, thresholds anywhere in 0.3..1.0 V):')
print('        ' + ', '.join(f'{a}->{b}: {"yes" if ON[b][0] > ON[a][1] else "NO"} ({(ON[b][0] - ON[a][1]) * 1e3:+.2f} ms)'
                             for a, b in ((1, 2), (2, 3), (3, 4))))
print('      i.e. port 1 is always first by >= 0.8 ms; ports 2-4 are separated by >= 1 ms only if their LDO thresholds are alike')
print('      (same part type, same lot, same temperature: likely, not guaranteed).  The host powers the ports one request apart anyway.')
print(f'   hub rail 3.0 / 3.6 V instead of 3.3 V: delays x {log(3.0 / (3.0 - VHI)) / log(3.3 / (3.3 - VHI)):.2f} / '
      f'{log(3.6 / (3.6 - VHI)) / log(3.3 / (3.3 - VHI)):.2f} (at Vth 1.0 V)')
print('   turn-off after PRTPWR goes low (pin drives low: C discharges through 100k; leaf in reset and pin released: 100k + 10k):')
print('   port   EN below 1.0 V (may be off)   EN below 0.3 V (off), nominal   worst case (C +10 %, R +1 %, 3.6 V, 110k)')
for port, c in ((1, 0), (2, 100 * N), (3, 220 * N), (4, 470 * N)):
    tau = RS * (c + CEN)
    worst = (RS + RPD) * (c + CEN) * TOL_HI * log(3.6 / VLO)
    print(f'    {port}        {tau * log(3.3 / VHI) * 1e3:7.2f} ms                  {tau * log(3.3 / VLO) * 1e3:7.2f} ms'
          f'                      {worst * 1e3:7.2f} ms')
print('   (470 nF is X5R 10 V in 0402: its DC-bias loss at 3.3 V shortens the turn-off; the turn-on happens below 1 V bias)')

print('5. BC_EN strap of a leaf against a stagger capacitor that is still charged (short leaf reset)')
print('   The strap is read when RESET_N rises (DS00001692E 5.5.1.1).  With the pull-down AT THE PIN and the capacitor behind')
print('   100k, the pin sees at most V_C x 10k / (10k + 100k), whatever the capacitor value and however short the reset:')
for vc in (3.3, 3.6):
    print(f'      capacitor at {vc:.1f} V: {vc * RPD / (RPD + RS):.3f} V at the pin (VIL 0.8 V); the internal pull-down '
          f'(35..90 uA at 3.3 V = {3.3 / 90e-6 / K:.0f}..{3.3 / 35e-6 / K:.0f} k) lowers it further')
print('   history: ruling U3 as first written (10k series, 100k and up to 470 nF on the PWR_EN side) put V_C x Rpd / (Rpd + 10k)')
print(f'   = up to {3.6 * 100 / 110 * (3.3 / 35e-6) / (3.3 / 35e-6 + 10 * K):.2f} V on the pin and could latch a tuner on; S2 swapped the two resistors, '
      'S14 then restored the large capacitors.')
print('   Rule for software (unchanged, now for the turn-off times of item 4 only): keep a tuner port off for >= 1 s when cycling it.')

print('6. Leaf enable network (ruling S12) and LEDs')
R322, R324, C321 = 2.2 * K, 22 * K, 100 * N
print(f'   root PRTPWR1/2 -> R324/R325 22k -> EN (leaf RESET_N + VBUS_DET, C321/C322 100 nF); R322/R323 2.2k to GND at the root pin')
print(f'   time constant: 22k x 100 nF = {R324 * C321 * 1e3:.2f} ms driven (was 1k x 100 nF = 0.10 ms); '
      f'root pin released: (22k + 2.2k) x 100 nF = {(R324 + R322) * C321 * 1e3:.2f} ms')
print(f'   strap: C321/C322 charged to 3.3 / 3.6 V puts {3.3 * R322 / (R322 + R324):.2f} / {3.6 * R322 / (R322 + R324):.2f} V '
      f'on the root BC_EN pin (VIL 0.8 V)')
ROUT = (3.3 - 2.4) / 12e-3                       # O12 output: 2.4 V at -12 mA and 3.3 V -> at most 75 ohm if ohmic
for vdd in (3.3, 3.0):
    i_pin = vdd / R322 + 20e-6
    voh = vdd - ROUT * i_pin
    v_en = voh - 20e-6 * R324
    print(f'   high level at the leaf inputs, hub rail {vdd:.1f} V: pin load {vdd:.1f} V / 2.2k + 20 uA = {i_pin * 1e3:.2f} mA; '
          f'VOH >= {voh:.2f} V if the output is ohmic ({ROUT:.0f} ohm from the 12 mA point);')
    print(f'      minus 22k x 2 x 10 uA worst-case leakage (RESET_N IS + VBUS_DET I) = {20e-6 * R324:.2f} V -> EN >= {v_en:.2f} V; '
          f'VIH 2.0 V: margin {v_en - 2.0:.2f} V')
print(f'      (with the guaranteed point taken literally, VOH = 2.4 V as if 12 mA flowed: {2.4 - 20e-6 * R324:.2f} V, {2.4 - 20e-6 * R324 - 2.0:+.2f} V. '
      'The pin carries 1.5 mA, not 12 mA;')
print('       VOH at 1.5 mA is not a datasheet figure: UNVERIFIED, first-article measurement at TP304 / TP305.  Typical leakage is nA: drop ~0.)')
t_r = R324 * C321 * log(3.3 / (3.3 - 2.0))
print(f'   leaf release after the root port is powered: EN reaches VIH 2.0 V after {t_r * 1e3:.2f} ms; '
      f'leaf in reset (EN below VIL 0.8 V) {R324 * C321 * log(3.3 / 0.8) * 1e3:.2f} ms after the root pin goes low')
print('   RESET_N is a Schmitt input (IS, 250..350 mV hysteresis); VBUS_DET is a plain I input that Microchip itself feeds from a')
print('   resistive divider, i.e. slow edges are its normal use.')
for vf in (1.8, 2.0, 2.4):
    print(f'   LED current at VF {vf:.1f} V with 1k from 3.3 V: {(3.3 - vf) / 1 * 1:.2f} mA', end=';')
print()
print(f'   HS_IND / SUSP_IND strap resistor load when driven: 3.3 V / 47k = {3.3 / 47:.3f} mA (pin rated 12 mA)')

print('7. Crystal load: C1 = C2 = 2 x CL - CS (DS00001692E Fig. 7-2, C0 := 0, Note 7-1)')
for cs in (4, 6, 8):
    print(f'   CL 12 pF, CS {cs} pF -> {2 * 12 - cs} pF', end=';')
print('  fitted 18 pF ("typically around 18 pF", Note 7-2)')
for cs in (4, 6, 8):
    cl = (18 + cs) / 2
    print(f'   with 18 pF fitted and CS {cs} pF the crystal sees {cl:.1f} pF', end=';')
print('  allowance of the hub: +-350 ppm')

print('8. Supply current of the three hubs (DS00001692E Table 6-4, USB2514Bi: 70 typ / 85 max mA with one port,')
print('   +25 mA per additional active Hi-Speed port)')
root = (70 + 25, 85 + 25)
leaf = (70 + 75, 85 + 75)
print(f'   root (2 ports) {root[0]} / {root[1]} mA; leaf (4 ports) {leaf[0]} / {leaf[1]} mA; '
      f'total {root[0] + 2 * leaf[0]} typ / {root[1] + 2 * leaf[1]} max mA at 3.3 V')
print(f'   bead drop at {leaf[1]} mA x 0.23 ohm = {leaf[1] * 0.23:.0f} mV; leaf dissipation {leaf[1] * 3.3 / 1000:.2f} W, '
      f'rise {leaf[1] * 3.3 / 1000 * 40.1:.0f} K at theta-JA 40.1 K/W')
