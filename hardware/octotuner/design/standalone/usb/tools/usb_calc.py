#!/usr/bin/env python3
"""Numbers quoted in docs/footprints/usb.md section 6 and in the notes of design/sheets/usb.py (stdlib only).

    python3 design/standalone/usb/tools/usb_calc.py

Datasheet figures used (files in docs/datasheets/):
  74LVC1G17 (Nexperia rev. 16, Table 8, -40..85 C): VT+ 1.29..1.71 V at VCC 3.0 V, 1.84..2.36 V at 4.5 V;
                                                     VT- 0.88..1.24 V at 3.0 V, 1.32..1.84 V at 4.5 V
  USB2514B/Bi (DS00001692E Table 6-1): I/IS/IPD inputs VIL 0.8 V, VIH 2.0 V, leakage +-10 uA;
                                       IPD pull-down 35..90 uA at VIN = VDD33; IPU pull-up 35..90 uA at VIN = 0
  TLV755P (TI, electrical characteristics): EN high >= 1.0 V, EN low <= 0.3 V, I_EN 10 nA
  KT-0603R (KENTO): VF 1.8..2.4 V
"""
from math import log

K, U, N = 1e3, 1e-6, 1e-9


def par(*r):
    return 1 / sum(1 / x for x in r)


def lin(v, v0, a0, v1, a1):
    return a0 + (a1 - a0) * (v - v0) / (v1 - v0)


print('1. VBUS sense: R303 68k / R304 100k -> U305 74LVC1G17 (rail +3V3 = 3.3 V +-3 %: 3.20..3.40 V)')
R303, R304, R307, C301, C302 = 68 * K, 100 * K, 22 * K, 1 * U, 100 * N
k = R304 / (R303 + R304)
vtp_max = lin(3.40, 3.0, 1.71, 4.5, 2.36)
vtp_min = lin(3.20, 3.0, 1.29, 4.5, 1.84)
vtn_min = lin(3.20, 3.0, 0.88, 4.5, 1.32)
vtn_max = lin(3.40, 3.0, 1.24, 4.5, 1.84)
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
print(f'   (b) across C301 (VBUS_UP - GND): divider unchanged; discharge of C301 after unplug:')
for name, tau in (('without R307', tau0), ('with R307   ', tau1)):
    typ = tau * log(5.0 / (lin(3.3, 3.0, 1.0, 4.5, 1.5) / k))
    worst = tau * 1.1 * log(5.5 / (vtn_min / k))
    print(f'       {name}: tau = {tau * 1e3:6.1f} ms; VBUS_OK falls after {typ * 1e3:5.1f} ms typ, '
          f'{worst * 1e3:5.1f} ms worst case (C +10 %, VBUS 5.5 V, VT- min), plus about 4 ms of C302 lag')
print(f'       load on VBUS: 5 V / 22k + 5 V / 168k = {5 / R307 * 1e3 + 5 / (R303 + R304) * 1e3:.3f} mA '
      f'(USB suspend allowance 2.5 mA); R307 dissipates {5.5 ** 2 / R307 * 1e3:.2f} mW at 5.5 V')

print('3. Strap levels at RESET_N negation (hub input leakage +-10 uA, VDD33 3.0..3.6 V)')
print(f'   47k to GND (CFG_SEL1, NON_REM0 root): <= {10e-6 * 47 * K:.2f} V (VIL 0.8 V)')
print(f'   47k to the hub rail (NON_REM1, NON_REM0 leaf): >= {3.0 - 10e-6 * 47 * K:.2f} V at VDD 3.0 V (VIH 2.0 V)')
print(f'   100k instead of 47k would give {10e-6 * 100 * K:.2f} V / {3.0 - 10e-6 * 100 * K:.2f} V: no margin, hence 47k')
print(f'   10k to GND (CFG_SEL0): <= {10e-6 * 10 * K:.2f} V')
print(f'   root PRTPWR1/2 (BC_EN strap) with R322/R323 10k to GND and two leaf inputs (RESET_N, VBUS_DET, '
      f'+-10 uA each) behind 1k: <= {20e-6 * 10 * K:.2f} V -> 0')
print(f'   leaf PRTPWRn (BC_EN strap): 10k + 100k to GND plus the internal pull-down, TLV755P EN 10 nA: '
      f'{10e-9 * 110 * K * 1e3:.1f} mV -> 0  (capacitor discharged; see 5)')
print(f'   leaf OCS_Nn with 10k to the hub rail: >= {3.0 - 10e-6 * 10 * K:.2f} V -> inactive')

print('4. PWR_EN_n: leaf PRTPWRn -> 10k -> PWR_EN_n, 100k and stagger capacitor to GND (ruling U3)')
RS, RP = 10 * K, 100 * K
vinf = 3.3 * RP / (RS + RP)
rth = par(RS, RP)
print(f'   high level 3.3 V x 100k / 110k = {vinf:.2f} V (3.0 V rail: {3.0 * RP / (RS + RP):.2f} V); EN needs >= 1.0 V; '
      f'Thevenin resistance {rth / K:.2f} k')
print('   port  C      tau      on: EN crosses 0.3..1.0 V after   off: EN below 1.0 / 0.3 V after')
for port, c in ((1, 0), (2, 100 * N), (3, 220 * N), (4, 470 * N)):
    tau = rth * c
    on = (tau * log(vinf / (vinf - 0.3)), tau * log(vinf / (vinf - 1.0)))
    off = (tau * log(vinf / 1.0), tau * log(vinf / 0.3))
    print(f'    {port}   {c / N:4.0f} nF {tau * 1e3:5.2f} ms   {on[0] * 1e3:5.2f}..{on[1] * 1e3:5.2f} ms'
          f'                   {off[0] * 1e3:5.2f} / {off[1] * 1e3:5.2f} ms')
print('   (off times: PRTPWR driven low by the hub, i.e. a port switched off by the host)')

print('5. BC_EN strap of a leaf against a stagger capacitor that is still charged (short leaf reset)')
print('   The leaf is reset by its root port power (EN = RESET_N + VBUS_DET).  If the leaf pin is high-impedance')
print('   during reset (not stated in DS00001692E), C discharges only through 100k || (10k + internal pull-down)')
print('   and the pin sees V_C x Rpd / (Rpd + 10k) when the strap is read at RESET_N negation.')
for ipd in (35e-6, 90e-6):
    rpd = 3.3 / ipd
    print(f'   internal pull-down {ipd * 1e6:.0f} uA at 3.3 V = {rpd / K:.0f} k:')
    for port, c in ((2, 100 * N), (3, 220 * N), (4, 470 * N)):
        tau = par(RP, RS + rpd) * c * 1.1
        v0 = 3.6 * RP / (RS + RP)
        frac = rpd / (rpd + RS)
        t_low = tau * log(v0 * frac / 0.8)          # pin below VIL: strap certainly 0
        t_high = tau * log(v0 * frac / 2.0)         # pin above VIH: strap certainly 1
        print(f'      port {port} ({c / N:.0f} nF +10 %): tau {tau * 1e3:5.1f} ms; strap certainly 1 if the reset is shorter '
              f'than {t_high * 1e3:4.1f} ms, certainly 0 if longer than {t_low * 1e3:4.1f} ms')
print(f'   if the pin drives low during reset instead: tau = (10k || 100k) x 517 nF = {rth * 517 * N * 1e3:.1f} ms, '
      f'safe after {rth * 517 * N * log(3.27 / 0.8) * 1e3:.1f} ms')
print('   Rule for software: keep a ROOT port (a whole leaf) off for >= 100 ms before powering it again.')

print('6. Leaf enable RC and LEDs')
print(f'   R324/R325 1k x C321/C322 100 nF = {1 * K * 100 * N * 1e3:.2f} ms; root PRTPWR high level at EN: '
      f'3.3 V - 1k x 20 uA = {3.3 - 1 * K * 20e-6:.2f} V')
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
