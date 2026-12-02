#!/usr/bin/env python3
"""Numbers of the power sheet as built (ARCHITECTURE P1-P6 as amended by S15 and S16).  Pure python3.

    python3 design/standalone/power/tools/calc.py            (--dcbias: also fetch the Samsung DC-bias curve)

Datasheet figures used (files in docs/datasheets/):
  LM61460   VFB 1.000 V +-1 % (7.4); RT[k] = (1/f[kHz] - 3.3e-5) x 1.346e4 (eq. 2); VEN 1.263 V, hysteresis 28 % (7.4)
  TPS62933F VFB 800 mV: 792-808 (25 C), 788-812 (0..85 C), 784-816 (-40..150 C); IFB <= 0.15 uA;
            VEN_RISE 1.21 V, VEN_FALL 1.17 V, Ip 0.7 uA, Ih 1.4 uA; ISS 5.5 uA (8.5);
            9.3.4: lower feedback resistor 10 k recommended, upper one 10 k .. 300 k
  0805 jumper C17477 (UniRoyal thick-film data sheet, section 7): < 50 mohm, rated 2 A, overload 5 A; 0402: 1 A / 2 A
  TLV767    output +-1 % (6.5); dropout typ at 120 mA read from Fig. 7-17: 0.22 V (25 C), 0.27 V (125 C);
            maximum specified only at 1 A (1.4 V, DRV)
  Samsung CL31A226KAHNNNE DC bias (docs/research/04_power.md appendix C): -28.4 % at 4.03 V, -29.4 % at 4.1 V,
            -48.3 % at 6.2 V
"""
import sys

T = 0.01                                   # resistor tolerance


def div(vlo, v, vhi, rt, rb):
    return vlo * (1 + rt * (1 - T) / (rb * (1 + T))), v * (1 + rt / rb), vhi * (1 + rt * (1 + T) / (rb * (1 - T)))


print('BUCK1 (U401 LM61460)')
lo, nom, hi = div(0.99, 1.0, 1.01, 100e3, 33e3)
print(f'  VMID = 1.000 x (1 + 100k/33k) = {nom:.3f} V; with VFB +-1 % and 1 % resistors {lo:.3f}..{hi:.3f} V')
f1 = 1 / (33 / 1.346e4 + 3.3e-5)
print(f'  fsw (R413 33k) = {f1:.1f} kHz')
on = 1.263 * (1 + 100 / 20)
print(f'  UVLO R414 100k / R415 20k: on {on:.2f} V, off {on * 0.72:.2f} V')
L1, vm = 6.8e-6, nom
for vin in (9, 12, 20):
    di = vm * (1 - vm / vin) / (L1 * f1 * 1e3)
    c = 8 * 22e-6 * (1 - 0.284)
    print(f'  VIN {vin:2d} V: inductor ripple {di:.2f} App, output ripple {di / (8 * f1 * 1e3 * c) * 1e3:.1f} mVpp '
          f'(8 x 22 uF at -28.4 % = {c * 1e6:.0f} uF; 6 x 22 uF gave {di / (8 * f1 * 1e3 * 6 * 22e-6 * 0.716) * 1e3:.1f} mVpp)')

print('BUCK2 (U402 TPS62933F), ruling S15 (5.50 V +-0.05 V nominal): R433 47k + R436 12k in series, R434 = 10k')
rt, rb = 47e3 + 12e3, 10e3
for name, vlo, vhi in (('25 C', 0.792, 0.808), ('0..85 C', 0.788, 0.812), ('-40..150 C', 0.784, 0.816)):
    lo, nom, hi = div(vlo, 0.8, vhi, rt, rb)
    print(f'  +5V5_PRE = 0.800 x (1 + 59k/10k) = {nom:.3f} V; VFB at {name:>10} and 1 % resistors: {lo:.3f}..{hi:.3f} V '
          f'({(lo / nom - 1) * 100:+.1f} / {(hi / nom - 1) * 100:+.1f} %)')
lo85 = div(0.788, 0.8, 0.812, rt, rb)[0]
lo, nom, hi = div(0.784, 0.8, 0.816, rt, rb)
leak = 0.15e-6 * rt * (1 + T)
print(f'  FB leakage 0.15 uA max x 59k = {leak * 1e3:.1f} mV -> absolute maximum {hi + leak:.3f} V '
      f'(limit of ruling S15 5.8 V: margin {5.8 - hi - leak:.3f} V; LNA absolute maximum 6.0 V: margin {6.0 - hi - leak:.3f} V)')
print('  candidates for 5.50 V +-0.05 V from Basic 1 % values (nominal, worst-case maximum incl. leakage, minimum):')
for name, t_, b_ in (('47k + 12k / 10k  (fitted; all three Basic 0402, lower leg as DS 9.3.4)', 59e3, 10e3),
                     ('30k / 5k1        (30k Basic only in 0603)', 30e3, 5.1e3),
                     ('33k / 5k6        (5k6 Basic only in 0603)', 33e3, 5.6e3),
                     ('13k / 2k2', 13e3, 2.2e3), ('130k / 22k', 130e3, 22e3)):
    l_, n_, h_ = div(0.784, 0.8, 0.816, t_, b_)
    print(f'    {name:<72} {n_:.3f} V, max {h_ + 0.15e-6 * t_ * (1 + T):.3f} V, min {l_:.3f} V, divider {0.8 / b_ * 1e6:.0f} uA')
print(f'  superseded values: 62k / 10k (ruling P2) {0.8 * 7.2:.2f} V nominal, {div(0.784, 0.8, 0.816, 62e3, rb)[2]:.2f} V maximum; '
      f'68k / 10k (spec 04) {0.8 * 7.8:.2f} V nominal, {div(0.784, 0.8, 0.816, 68e3, rb)[2]:.2f} V maximum')
on = 1.21 * (1 + 510 / 100) - 0.7e-6 * 510e3
off = 1.17 * (1 + 510 / 100) - 2.1e-6 * 510e3
print(f'  UVLO R431 510k / R432 100k: on {on:.2f} V, off {off:.2f} V; EN pin at 20 V: {20 * 100 / 610 + 2.1e-6 * 510e3 * 100 / 610:.2f} V (limit 5.5 V)')
print(f'  soft start 33 nF x 0.8 V / 5.5 uA = {33e-9 * 0.8 / 5.5e-6 * 1e3:.1f} ms')
bias = -29.4 + (nom - 4.1) / (6.2 - 4.1) * (-48.3 + 29.4)          # linear interpolation between published points
if '--dcbias' in sys.argv:
    try:
        import json, re, urllib.request
        url = 'https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL31A226KAHNNN'
        html = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read().decode('utf-8', 'replace')
        i = html.find('"graphType" : "DCBias"'); j = html.find('"data" : [', i); k = html.find(']', j)
        pts = [(float(x), float(y)) for x, y in re.findall(r'"x"\s*:\s*"([-\d.eE]+)",\s*"y"\s*:\s*"([-\d.eE]+)"', html[j:k])]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= nom <= x1:
                bias = y0 + (y1 - y0) * (nom - x0) / (x1 - x0)
                print(f'  Samsung curve fetched: {bias:.1f} % at {nom:.2f} V')
    except Exception as e:
        print(f'  DC-bias fetch failed ({e}); interpolated value used')
c2 = 2 * 22e-6 * (1 + bias / 100)
for vin in (9, 12, 20):
    di = nom * (1 - nom / vin) / (10e-6 * 500e3)
    print(f'  VIN {vin:2d} V: inductor ripple {di:.2f} App ({di / 3 * 100:.0f} % of 3 A), output ripple '
          f'{di / (8 * 500e3 * c2) * 1e3:.1f} mVpp (2 x 22 uF at {bias:.1f} % = {c2 * 1e6:.1f} uF)')

print('RF LDO (U403 TLV76750), load 97 mA typ / 120 mA max (antenna feed deleted, ruling R2)')
drop_bead = 0.100 * 0.120
vin_min, vin_nom = lo - drop_bead, nom - 0.100 * 0.097
print(f'  LDO input: nominal {vin_nom:.3f} V, worst case {vin_min:.3f} V (FB402 100 mohm x 120 mA = {drop_bead * 1e3:.0f} mV)')
print(f'  headroom, nominal: {nom:.3f} - {drop_bead:.3f} - 5.000 = {nom - drop_bead - 5.0:.3f} V')
print(f'  headroom, pre-regulator at its minimum (-40..150 C): {vin_min - 5.0:.3f} V with the output at 5.00 V, '
      f'{vin_min - 5.05:.3f} V with the output at +1 % (5.05 V)')
print(f'  headroom, pre-regulator at its minimum (0..85 C):    {lo85 - drop_bead - 5.0:.3f} V with the output at 5.00 V, '
      f'{lo85 - drop_bead - 5.05:.3f} V with the output at +1 %')
print(f'  typical dropout at 120 mA: 0.22 V (25 C) / 0.27 V (125 C)  -> worst-case headroom = '
      f'{(vin_min - 5.05) / 0.27:.2f} x the 125 C typical dropout, {(vin_min - 5.05) / 0.22:.2f} x the 25 C one')
print('  (ruling S15 asks for >= 0.3 V: met against the 5.00 V nominal output, NOT against an LDO at +1 %; in that corner the')
print('   LDO is at the edge of dropout: the output stays near 5.0 V, the ripple rejection is lost.  PROTO-GATE.)')
print(f'  dissipation: ({vin_nom:.2f} - 5.0) x 97 mA = {(vin_nom - 5.0) * 0.097 * 1e3:.0f} mW typ; '
      f'({hi:.2f} - 4.95) x 120 mA = {(hi - 4.95) * 0.12 * 1e3:.0f} mW max   (typical was 73 mW at 5.76 V, 119 mW at 6.24 V)')

print('Input stage')
print('  fan link R403 (ruling S16): 0805 jumper C17477, < 50 mohm, rated 2 A (5 A overload); at 0.3 A <= 15 mV and 4.5 mW;')
print('  upstream fuse F401 is 3 A slow: a hard short at J402 is cleared by R403 or by F401, whichever opens first')
for vin in (9, 12, 20):
    print(f'  VIN {vin:2d} V: LED current {(vin - 2.85) / 4.7:.1f} mA, R402 {(vin - 2.85) ** 2 / 4700 * 1e3:.0f} mW (0603, 100 mW); '
          f'D402/R401 current {max(vin - 12, 0) / 100e3 * 1e6:.0f} uA (zener conducts above 12 V)')
