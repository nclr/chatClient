# Fix list, phase 3d (stats checks V1-V4, V11 and the V10 test pads)

This list has every failure of the new `build stats` checks on the full board, and every review finding
from docs/layout/REVIEWS_phase3c.md that is still open after the phase 3c rulings (docs/ARCHITECTURE.md
section 12, V1-V19). It is grouped by the block that owns the fix. Coordinates are board millimetres
(origin top left, y down) unless marked as cell-local. Cell refs use k = 1..8 for the cell number
(U1k02 = U1102 ... U1802).

## 0. Baseline run

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build all          # layout 259 s, fill 24 s, total 8 min 5 s
```

The toolkit now has these changes:
- The V1, V2, V3, V4 and V11 checks in `octopcb/vchecks.py`, run by `build stats`.
- Router own-net via-to-land gap raised to 0.13 mm (`shapes.VIA_PAD_GAP`).
- Four GND vias on the twist primitive (only callers with `gnd_vias=True`; the leaves pass False).
- Silk widening (`pcb.widen_silk`).

The schematic has the ten V10 test pads.

| Item | Result |
|---|---|
| Placement | 961 of 971 footprints. The 10 parked ones are the new V10 pads TP1101-TP1801, TP413 and TP414. No block places them yet. |
| DRC | 0 errors.<br>87 warnings: 77 `silk_overlap`, 10 `lib_footprint_mismatch` (the same U1x02 x8, J1, J401 as before).<br>**10 unconnected**: +3V3_T1..T8 and GND x2, all from the parked pads.<br>0 parity.<br>RESULT: FAIL, only because of the parked pads. |
| `silk_overlap` | 47 before, 77 now:<br>+29 from the V11 widening, where neighbouring 0402/0603 outlines come 0.03 mm closer (section 6);<br>+1 from the reference fields of the parked TP413/TP414 (25.75 / 28.45, 134.30). |
| stats | **98 PROBLEMS**, all from the new checks: V1 24, V2 2, V3 62, V4 10, V11 0. The older checks are all silent. |
| Router | Unchanged from phase 3c:<br>8 x "U1k02.26 [+3V3_RTL_Tk]: escape stub blocked";<br>2 x "U302.5 / U303.5: no free source terminal".<br>All of these pins are joined by the block's own copper (0 unconnected on those nets). |

Compared with the phase 3c board (same layout code, measured with the same checks):
- V3 fell from 362 to 62, because the router now keeps 0.13 mm from its own-net land, which gives a
  0.105 mm web. Before, 152 failures sat at the 0.073-0.076 mm web of the old 0.10 mm gap. The remaining
  62 are fan-out, escape and stitching vias that the blocks place at fixed positions, with webs of
  0.09 mm down to -0.21 mm.
- V11 fell from 876 footprints with 0.12 mm strokes to 0: 2044 strokes in 886 footprints were widened.
- V1, V2 and V4 are unchanged, because no block has been changed yet.

| Block | V1 | V2 | V3 | V4 | V11 | Parked V10 pads | Open review findings |
|---|---|---|---|---|---|---|---|
| cell (x8) | 0 | 0 | 32 (4 per cell) | - | 0 | 8 | rf_si-5, dfm_assembly-5, power_thermal-1, -5 (part), -9 (gate) |
| rf | 0 | 0 | 1 | - | 0 | 0 | rf_si-3, rf_si-4 |
| usb, root | 0 | 0 | 0 | - | 0 | 0 | power_thermal-1 (root part), dfm_assembly-5 (U301) |
| usb, leaves | 24 | 2 | 14 | 10 | 0 | 0 | rf_si-1, rf_si-2, rf_si-6 (spread), dfm_assembly-1, -2, power_thermal-1 (leaf part), -7 (LEAFB_EN) |
| power | 0 | 0 | 15 | - | 0 | 2 | dfm_assembly-2 (part), -5, -6, power_thermal-2, -3, -4, -8 |
| integrator | 0 | (plane side of V2) | 0 | (L4 pour, see 3) | 0 | 0 | power_thermal-5 (cells 2/3/5/6 copper), -6, V12, V19 |

Accepted by ruling with no layout action:
- rf_si-6: V8.
- dfm_assembly-1, the C404 part only: V1.
- dfm_assembly-4: V11, closed by the toolkit.
- power_thermal-7, the surge path: V17. LEAFB_EN still moves.
- power_thermal-9: V18, a first-article gate.
- The 0402 `silk_overlap` warnings: V11.

## 1. Cell (blocks/cell.py, blocks/cell_route.py; one edit, all eight cells)

### 1.1 V3: own-net vias too close to their land (32 = 4 per cell)

All four vias are block-placed fan-out vias. The router keeps 0.13 mm; these sit 0.01-0.02 mm too close
(webs 0.09 and 0.08 mm, rule >= 0.10). Move each via about 0.03 mm further from its land, or place it
from `shapes.VIA_PAD_GAP`.

| Cell | C1k36.1 [+1V2_ADC_Tk] web 0.090 | C1k35.1 [+1V2_ADC_Tk] web 0.090 | C1k28.1 [+3V3_ADC_Tk] web 0.090 | R1k04.2 [Y_P4_Tk] web 0.080 |
|---|---|---|---|---|
| 1 | (55.30, 16.40) | (57.05, 16.40) | (57.95, 16.40) | (50.11, 27.55) |
| 2 | (95.30, 16.40) | (97.05, 16.40) | (97.95, 16.40) | (90.11, 27.55) |
| 3 | (135.30, 16.40) | (137.05, 16.40) | (137.95, 16.40) | (130.11, 27.55) |
| 4 | (175.30, 16.40) | (177.05, 16.40) | (177.95, 16.40) | (170.11, 27.55) |
| 5 | (184.70, 88.60) | (182.95, 88.60) | (182.05, 88.60) | (189.89, 77.45) |
| 6 | (144.70, 88.60) | (142.95, 88.60) | (142.05, 88.60) | (149.89, 77.45) |
| 7 | (104.70, 88.60) | (102.95, 88.60) | (102.05, 88.60) | (109.89, 77.45) |
| 8 | (64.70, 88.60) | (62.95, 88.60) | (62.05, 88.60) | (69.89, 77.45) |

### 1.2 V10: place TP1k01 (8 parked pads, 8 DRC unconnected)

TP1k01 is a 1.0 mm bare pad on +3V3_Tk at the LDO output capacitor C1k44 (10 uF). In cell 1, C1144 is at
(70.5, 15.7) and U1104 at (65.5, 16.6). Rules for the pad:
- >= 0.8 mm pad to body (V10; no part taller than 3 mm in the cell);
- a silk label.

Until it is placed, DRC reports one unconnected +3V3_Tk item per cell.

**Ruling question:** the 04_power 8.10 rule wants GND within 10 mm of every test point, and V10 adds no GND
pad in the cells. Measured from C1k44 to the nearest GND test pad or GND mounting hole:

| Cell | Distance | Nearest GND |
|---|---|---|
| 4 | 9.7 mm | TP423 |
| 2 | 14.7 mm | H405 |
| 6 | 14.7 mm | H406 |
| 8 | 14.2 mm | TP421 |
| 5 | 22.7 mm | TP424 |
| 3 | 32.5 mm | H405 |
| 7 | 32.5 mm | H406 |
| 1 | 50.8 mm | H405 |

Either the rule is waived for the cell pads (hand probe on any GND via or the shield ring), or each cell
gets a GND pad, which is a schematic change.

### 1.3 Open review findings

- **rf_si-5 / V7, ring via.** Add the shield-ring GND via that is missing beside the ADC decouplers at
  cell-local (14.0, 0.25), which is board (55.0, 14.25) in cell 1, (95.0, 14.25) in cell 2 and so on. Move
  the silk references C1k27, C1k35, C1k36 and C1k41 off the ring at x 11.5-16.5 (cell-local). The ring
  report shows `vias_skipped: 1` per cell.
- **dfm_assembly-5 / V9, LDO body ring.** U1k04 (WSON-6; cell 1 at (65.5, 16.6)) has neighbours inside
  1.0 mm: C1k46 at 0.65 mm, C1k45 at 0.79 mm, C1k43 at 0.90 mm. Move them to >= 1.0 mm and correct the
  compliance claim in cell.md.
- **power_thermal-1 / V13, decoupling at the pin** (target <= 1.5 mm, pad edge to pad edge):
  - R860 U1k01 pin 11 to C1k06: 3.30 mm. Pin 2 to C1k05: 2.47 mm.
  - RTL2832U U1k02 pin 43 to C1k28: 2.70 mm. Pin 44 to C1k35: 2.89 mm. Pin 47 to C1k35: 2.59 mm.
  - U1k02 pin 34: 2.17 mm.
  - C1k28 and C1k35 are also in the V3 list above. Move the capacitor and its via together.
- **power_thermal-5 / V15, LDO exposed pad.** Add two more GND vias at the U1k04 exposed pad (EP_VIAS).
  Pulling back the integration copper in cells 2, 3, 5 and 6 belongs to the integrator (section 5). The
  50 mm2 rule is waived.
- **power_thermal-9 / V18.** No layout action. First-article thermocouples go on Y1401 (177.8, 29.4) and
  Y1501 (182.2, 75.6), and must read <= 65 C at 35 C ambient.
- **Known router note (not a failure).** "U1k02.26 [+3V3_RTL_Tk]: escape stub blocked". The pin is joined
  by hand copper.

## 2. RF (blocks/rf.py)

### 2.1 V3 (1)

| Via | Land | Web | Fix |
|---|---|---|---|
| GND at (115.70, 53.75) | C12.2 | 0.059 mm | rf.py places it with the C12 vias "to the south-west, clear of the RF_T5 line" (LPF C12 at (116.30, 53.00, 270)). Move it about 0.05 mm further from C12.2. |

### 2.2 Open review findings

- **rf_si-3 / V5, S26 cut-out stitching.** No gap over 2.5 mm is allowed along the cut-out outline. Two gaps
  fail today:
  - the east edge from (14.85, 59.50) to (13.10, 62.86), where LNA_IN leaves the cut-out at C2 (crossing
    near (14.85, 60.9));
  - (11.0, 62.38) to (9.43, 63.10).

  Add GND vias near (15.4, 61.6) and (14.0, 63.4), on both sides of the LNA_IN exit.
- **rf_si-4 / V6, star island in the match model.** This is a tools change, not a layout move. Add the
  island copper of zone 'rf:star island' (RF_STAR, centred at (120.0, 52.5), about +1.6 pF) to
  design/standalone/rf/tools/antenna_match.py. Restate the figures: 9.83 dB UHF, 8.35 dB band III, 7.79 dB
  in the tolerance run. L9 stays 13 nH.
- **New `silk_overlap` from the V11 widening.** C3 / D3 at (16.49-17.71, 61.26-61.54), gaps 0.13 and
  0.148 mm. These are outlines only, so V11 accepts them. Nudge D3 (DNP) if it is cheap.
- Grid notes only: J1 at (7.78, 52.5), TP406 / TP407 / TP421 at x 35.56.

## 3. USB (blocks/usb.py root; blocks/usb_leaves_a.py, usb_leaves_b.py, usb_leaves_geo.py leaves)

### 3.1 Leaves: V1, parts in the 3.0 mm long-edge bands (24; dfm_assembly-1)

The courtyard is the body proxy, and it is the binding side every time (lands are 0.19-0.20 mm further
away). Source: usb_leaves_a.py `ROW_Y = 2.2` and `STRAP_Y = 3.5`, `Y0 - 2.9` for C335; the B leaf mirror
and `STRAP_YB = 1.6`.

| Row | Refs (centre) | Courtyard / lands to the edge |
|---|---|---|
| Leaf B strap row, y = 103.4 | R359 (125.1), R358 (126.3), R356 (127.5), R365 (128.7), R364 (129.9) | **0.625 / 0.82 mm** to y = 105 |
| Leaf A north row, y = 2.2 | C321 (136.2), C334 (138.75), R394 (141.7), R384 (144.15), C384 (146.1) | 1.685-1.695 / 1.88-1.89 mm to y = 0 |
| Leaf B mirror row, y = 102.8 | C388 (132.4), R388 (134.35), R398 (136.8), C354 (139.75), C322 (142.3) | 1.685-1.695 / 1.88-1.89 mm to y = 105 |
| Leaf A strap row, y = 3.5 | R339 (154.6), R338 (155.8), R336 (157.0), R345 (158.2), R344 (159.4) | 2.525 / 2.72 mm to y = 0 |
| Leaf A, single | C335 (135.0, 3.6) | 2.645 / 2.84 mm to y = 0 |
| Leaf B, single | C355 (143.5, 101.4) | 2.645 / 2.84 mm to y = 105 |
| Leaf A, single | R393 (144.0, 3.5) | 2.985 / 3.18 mm (lands pass, courtyard fails by 0.015 mm) |
| Leaf B, single | R397 (134.5, 101.5) | 2.985 / 3.18 mm (as R393) |

Fix: move the rows to y >= 3.0 + half the courtyard height, and mirror the change in leaf B. The band is
then part-free and holds the hub-to-hub lanes (V2). Moving C334/C354 and C335/C355 also touches V13 and V3
below.

### 3.2 Leaves: V2, HUBA / HUBB too close to the L2 plane edge (2; rf_si-2)

The L2 GND plane edge is 0.30 mm inside the board edge.

| Pair | Minimum (outer line to plane edge) | At | Track closer than 1.0 mm |
|---|---|---|---|
| /USB/HUBA | 0.22 mm (HUBA_N) | (132.65, 0.66) | 140.2 mm (lanes along y 0.66 / 1.14, x 132.7-201.5) |
| /USB/HUBB | 0.21 mm (HUBB_P) | (150.29, 104.30) | 105.5 mm (lanes along y 103.76 / 104.24, x 151.7-201.5) |

Fix: the outer line's edge moves to y >= 1.30 (north) and y <= 103.70 (south). The pair centre then sits
at about y >= 1.68 / <= 103.32 with 0.28 mm lines and 0.20 mm gap. Add an L1 GND strip, stitched at
<= 3 mm pitch, between the pair and the edge where it fits (V2, V19). All other USB90 pairs pass: the
closest is USB_CONN at 1.50 mm.

### 3.3 Leaves: V3, vias at the hub and decoupling lands (14; dfm_assembly-2)

| Via [net] | At | Land | Web |
|---|---|---|---|
| +3V3_HUB1 | (134.65, 4.19) | C335.1 | **-0.21** (via in the land opening) |
| +3V3_HUB2 | (143.85, 100.81) | C355.1 | **-0.21** |
| +3V3_HUB1 | (139.25, 9.905) | U302.5 | -0.045 (ring over the land) |
| +3V3_HUB2 | (139.25, 95.095) | U303.5 | -0.045 |
| GND | (127.65, 6.15) | Y302.4 | 0.00 |
| GND | (150.85, 98.85) | Y303.4 | 0.00 |
| +3V3_HUB1 | (142.75, 8.50) / (142.75, 6.00) | U302.10 / U302.15 | 0.05 |
| +3V3_HUB2 | (135.75, 96.50) / (135.75, 99.00) | U303.10 / U303.15 | 0.05 |
| +3V3_HUB1 | (139.85, 2.15) | C334.1 | 0.09 |
| +3V3_HUB2 | (138.65, 102.85) | C354.1 | 0.09 |
| +3V3 | (151.55, 8.15) | FB331.1 | 0.09 |
| +3V3 | (126.95, 96.85) | FB351.1 | 0.09 |

Fix: pull every via back until it has >= 0.10 mm of mask from the land opening. That is a via copper edge
>= 0.125 mm from the land, the router's 0.13 mm. The pin-5 escape uses 1.46 of the 1.5 mm B1 waiver
(usb_leaves.md), so a longer pin-5 stub must stay within it.

### 3.4 Leaves: V4, twist return paths (10; rf_si-1)

| Item | Now | Rule |
|---|---|---|
| HUBA_N via (131.95, 1.71) | nearest GND via 1.80 mm | a GND via 0.60-1.00 mm away, on the L3 island |
| HUBA_N via (131.95, 2.31) | nearest 1.39 mm | as above |
| HUBA_P via (131.95, 4.44) | nearest 1.50 mm | as above |
| HUBA_P via (133.05, 1.71) | 0.751 mm, passes | - |
| HUBA L3 island (130.45..133.80, 1.00..5.05) | 3 GND vias | >= 4 |
| HUBA L4 ring | 238 of 238 points in the L4 GND fill, 1 piece: passes | - |
| HUBB_N vias (149.69, 103.20), (150.29, 103.20) | nearest 1.95 / 1.57 mm | 0.60-1.00 mm |
| HUBB_P vias (147.56, 103.20), (150.29, 104.30) | nearest 1.30 / 2.58 mm | 0.60-1.00 mm |
| HUBB L3 island (146.75..151.35, 101.70..104.70) | 2 GND vias | >= 4 |
| HUBB L4 ring | **0 of 238 points in the L4 GND fill** (first miss at (147.90, 103.84)). /USB/LEAFB_EN on L4 borders the gap. | L4 GND continuous around the L4 pieces |

Fix:
- Call `blk.twist(..., gnd_vias=True)` in usb_leaves_a.py:266 and usb_leaves_b.py:223. That gives four GND
  vias at 0.76-0.81 mm, as proven on the demo. Or place equivalent vias by hand.
- Re-route LEAFB_EN. usb_leaves_b.py runs it on L4 "along the board edge ... over the HUBB twist". It must
  leave the L4 pour room around the HUBB L4 pieces (0.5 mm ring).
- This needs the V1/V2 moves first, because the twists sit in the edge band.

### 3.5 Leaves: other open findings

- **power_thermal-1 / V13.** Leaf pin 5 VDD33 to C336 / C356: 3.81 mm (target 1.5 mm, where V1/V2 leave
  room). PLLFILT pin 34 to C338 / C358: 2.95 mm. CRFILT pin 14 to C337 / C357: 3.79 mm. Both of those are
  optional capacitors and come last.
- **rf_si-6 / V8.** Accepted. Action: spread USB_T1/T2 (x 100.45-136.64, y 10.24-11.44) and USB_T7/T8
  (x 100.5-137.05, y 93.35) from 0.60 mm to 0.9 mm where V1/V2 leave room.
- **power_thermal-7 / V17.** The surge path is accepted. Action:
  - Move LEAFB_EN >= 1.5 mm from VIN_RP / VIN_FUSED copper.
  - Today it runs 0.63 mm from VIN_RP for 3.4 mm at TP402 (206.0, 46.0) on L1 (the integrator hop at
    x = 203.45, y 44.0-46.2).
  - It also runs 1.2 mm from VIN_FUSED on L4 in the corridor.
  - Owner: usb_leaves_b.py with the integrator's hop.
- **New `silk_overlap` from V11.** C382 / C383 (152.49, 4.96-5.24) and C386 / C387 (outlines, accepted).
  The existing leaf overlaps are C337 / R392 / R342, C332 / R391, R393 / R383, R392 / R343, C338 / C336 /
  R331 (outlines, accepted).

### 3.6 Root (blocks/usb.py)

- **V1-V4:** no failure. USB_CONN is 1.50 mm and USB_UP 16.46 mm from the plane edge; no root via is below
  the 0.10 mm web.
- **power_thermal-1 / V13.**
  - Root pin 36 +3V3_HUB0 to C316: 2.62 mm.
  - U301 pins 10 / 15 / 14: 2.24 / 2.02 / 1.99 mm. Pin 5: 1.69 mm.
  - U306 pin 3: 1.94 mm.
  - U301 pin 34 PLLFILT to C318: 4.08 mm (optional capacitor, last).
- **dfm_assembly-5 / V9.** U301 to C315 is 0.80 mm. Move it to >= 1.0 mm if that costs < 0.5 mm of
  decoupling distance; otherwise 0.80 mm is accepted (>= 0.65).
- **dfm_assembly-6 / V10.** TP303 to U306 (1.25 mm) and TP301 to D310 (1.31 mm) pass the hand-probe
  0.8 mm. The TP301-TP305 row at a 2.35 mm pitch (y 32.6) is accepted.
- **New V11 `silk_overlap` with text.** The U306 reference field crosses a U305 outline segment at
  (220.70, 27.70), 0.145 mm. V11 accepts outlines only, so move the U306 reference. Accepted outlines:
  R320 / D310 / D311 at (236.85, 29.6-30.4) and R312-R315 at x 201.996, y 28.2-30.6.
- **V8 (accepted):** Y301 0.72-0.97 mm from a pair. **V19:** around J301 the footprint sets the gaps.
- Grid note only: J301 at (236.81, 21.0).

## 4. Power (blocks/power.py, power_geo.py)

### 4.1 V3 (15; dfm_assembly-2 secondary items)

| Via [net] | At | Land | Web |
|---|---|---|---|
| VIN_PROT | (210.65, 54.55), (210.65, 55.65) | FB401.2 | 0.026 |
| VMID | (214.29, 37.65) | FB403.1 | 0.038 |
| VIN_PROT | (222.01, 89.20), (222.01, 90.10) | C431.1 | 0.035 |
| GND | (228.20, 35.10), (230.60, 35.10), (233.00, 35.10), (235.40, 35.10), (237.80, 35.10) | C421.2, C422.2, C422.2, C424.2, C424.2 | 0.050 |
| GND | (228.20, 42.90), (230.60, 42.90), (233.00, 42.90), (235.40, 42.90), (237.80, 42.90) | C425.2, C426.2, C426.2, C429.2, C429.2 | 0.050 |

Fix: pull the vias back to >= 0.125 mm of copper gap from the land. The FB401.2 pair is redone anyway
under V14 (below).

The C421-C429 GND vias are the VMID bank rows:
- Each 0.45 mm via sits in the 0.60 mm gap between two neighbouring 22 uF GND pads. The pads are 1.8 mm
  wide on a 2.4 mm pitch, at y 35.17 and 42.83, so the via keeps only 0.075 mm of copper to each side.
- Option 1: move the vias out of the pad rows, to y <= 34.25 (north row) or y >= 43.76 (south row).
- Option 2: open the capacitor pitch to >= 2.5 mm, a 0.70 mm gap.

### 4.2 V10: place TP413 / TP414 (2 parked pads, 2 DRC unconnected)

The ruling's positions, "about (219, 62)" and "about (215, 40)", were checked against the board:
- **TP413 at about (219, 62) works.** It gives GND within 10 mm of TP403 (224.4, 66.5) at 7.0 mm, TP405
  (225.0, 59.3) at 6.6 mm and TP409 (214.6, 57.6) at 6.2 mm.
- **TP414 at (215, 40) does not.**
  - It lies inside the L401 body (F.Fab 214.95-227.65 x 38.5-51.5). L401 is a power inductor, so V10 asks
    for >= 2.0 mm.
  - From there it is 10.8 mm from TP402 (206.0, 46.0) and 11.2 mm from TP404 (225.4, 35.75).
  - TP402 and TP404 are 21.9 mm apart, so **no single GND pad can be within 10 mm of both.**

  The nearest existing GND pad, TP411 (212.9, 35.4), is 12.6 mm from TP402 and 12.5 mm from TP404.
  Proposal (power owner's call):
  1. Put TP414 at about (211, 42), 6.4 mm from TP402 and >= 3.9 mm from L401.
  2. Move TP404 west to x <= 222.9 (y 35.75), within 10 mm of TP411, still >= 2.0 mm from L401.

  Otherwise put TP414 at about (221, 36) for TP404 and move TP402. If neither works, the architect must
  restate V10 (a third GND pad).
- Today the power test pads without GND within 10 mm are: TP402 12.6 mm, TP403 13.5 mm, TP404 12.5 mm,
  TP405 10.5 mm and TP409 20.9 mm.

### 4.3 V10: test pads beside tall parts (>= 2.0 mm required; dfm_assembly-6)

| Pad | Tall part | Pad edge to body | Required |
|---|---|---|---|
| TP410 (235.5, 58.85) GND | C404 220 uF can (229.4-237.8 x 60.6-69.0) | **1.0 mm** | 2.0 mm |
| TP412 (215.9, 92.6) GND | J402 fan header (207.0-214.5 x 94.1-99.95) | **1.3 mm** | 2.0 mm |
| TP404 (225.4, 35.75) VMID | L401 | 2.0 mm (at the limit) | 2.0 mm |
| TP401 (220.5, 81.5) | L403 | 2.5 mm | passes |

TP402 to D401 (0.80 mm), TP409 to C415 (0.90), TP411 to FB403 (1.05) and TP405 to R413 (1.08) pass the
hand-probe 0.8 mm.

### 4.4 Open review findings

- **power_thermal-2 / V14, FB401.**
  - Extend the FB401.2 VIN_PROT island (x 209.5-211.1, y 54.1-56.0; 2.9 mm2) north or east by about 1 mm.
  - Give it >= 4 vias of 0.60/0.30 into the L4 VIN_PROT strap. Today it has 2, at (210.65, 54.55 / 55.65),
    and those also fail V3.
  - There is room north of the island, beside the anti-pad hole at x 210.15-211.15.
- **power_thermal-3 / V14, BUCK1 U401 (221.3, 56).**
  - Turn C412 (213.05, 55) and C411 (229.55, 55) so their GND terminals face PGND pads 9 / 11 at
    (222.75 / 219.85, 54.4).
  - Add one 0.45/0.20 GND via per PGND side within 1.5 mm.
  - Move CBOOT C415 (216.9, 57.0-58.3) next to pins 13 / 14, keeping SW under the device. Today it sits at
    the end of a 7.71 mm boot trace.
- **power_thermal-4 / V14, BUCK2 U402 (225.5, 87.5).**
  - Put C432 directly across pins 3 / 4.
  - Replace the 0.30 mm VIN track ((224.76, 87.75)-(223.825, 87.75)-(222.925, 89.275)) with copper >= 1.0 mm
    wide.
  - Add two GND vias at pin 4 / C432.2.
  - Turn C431 so its GND pad faces pin 4. Its VIN_PROT vias at (222.01, 89.2 / 90.1) also fail V3.
- **dfm_assembly-5 / V9.** U404 to C454 is 0.80 mm and to C452 0.95 mm; U401 to R411 is 0.988 mm. Move them
  to >= 1.0 mm where that costs < 0.5 mm of decoupling, otherwise >= 0.65 mm is accepted (all of these pass
  that fallback).
- **power_thermal-1 / V13.** U402 pin 3 is 1.83 mm from its capacitor (covered by the C432 move). U401 pin 2
  VCC is 1.74 mm.
- **dfm_assembly-1 / V1.** C404 at 1.4 mm from x = 240 is accepted (no rail there).
- **New V11 `silk_overlap`** (outlines, accepted): R416 / R418 (223.55, 61.9-62.2), R431 / R432
  (222.6, 85.4), R434 / R436 (227.0, 85.1).
- **power_thermal-8** (a) and (b) are done in the schematic (V10, phase 3d PART A). Placement is open: see
  4.2 here and 1.2 in the cell section.

## 5. Integrator (design/pcb/layout.py, octopcb/floorplan.py)

- **V4 / rf_si-1, HUBB L4 pour.** The L4 GND fill has no copper at all within 0.5 mm of the HUBB twist's L4
  pieces (0 of 238 points; first at (147.90, 103.84)). After the leaf B re-routes LEAFB_EN (3.4), check that
  the L4 GND plane flows round the pieces, inside the 0.5 mm edge band. If it does not, open the plane there.
  The HUBA ring passes.
- **V2 / V19, plane side.** The L2 plane edge stays 0.30 mm inside the board edge. The fix is the leaves'
  lane move (3.2). The L1 GND strip and its stitching at <= 3 mm between lane and edge are integrator
  stitching. Elsewhere stitching is <= 5 mm; around J1, J301 and J401 the footprints set the gaps.
- **power_thermal-5 / V15.** In cells 2, 3, 5 and 6, pull the integration copper (VMID ties, PWR_EN) back by
  about 0.5 mm around U1204 (105.5, 16.6), U1304 (145.5, 16.6), U1504 (174.5, 88.4) and U1604 (134.5, 88.4).
  This opens the LDO GND island (today about 18 mm2, against 38 mm2 in cells 1, 4, 7 and 8).
- **power_thermal-6 / V16, +5V5_PRE link.**
  - The run is on L4, from the power port (206, 103) to the rf port (38, 100), `layout.P5_W = 0.50`.
  - Widen it to >= 1.0 mm wherever the L4 route allows. The target drop is <= 20 mV at 150 mA; today it is
    33 mV (209.3 mm of 0.50 mm plus 21.8 mm of 0.80 mm).
  - Record the drop in the S15/S23 headroom budget.
- **dfm_assembly-3 / V12, stencil (phase 4).** The F.Paste output must omit every DNP pad: 152 pads of 52
  parts, including C1x15, C1x22, C435, D3, R1x04, R1x08, R1x22, R3, R5 and U1103-U1803. This is a plot or
  toolkit step, not a block change.
- **V1 exemption to confirm (ruling question).** The stats check exempts the mounting holes H401-H406
  (MountingHole library; NPTH or plated, at the corners). They lie within 3.0 mm of the long edges by
  design. Confirm or overrule.
- **DRC unconnected.** The 10 unconnected items are the parked V10 pads (1.2, 4.2). The silk overlap of the
  parked TP413 / TP414 reference fields at (25.75 / 28.45, 134.30) goes away with them.

## 6. Toolkit notes for every block

- `build stats` now fails on V1 / V2 / V3 / V4 / V11 (README section 0.1). The message names the ref or net,
  the coordinates and the ruling.
- The router's own-net via-to-land gap is 0.13 mm (`shapes.VIA_PAD_GAP` = mask expansion 0.025 + web 0.10 +
  0.005). Hand-placed vias should use the same figure. The 0.10 mm used before gave webs of 0.073-0.076 mm.
- V11: footprint silk strokes are widened to 0.15 mm when the board is built (2044 strokes, 886 footprints).
  kicad-cli 9.0.9 does not flag the width as `lib_footprint_mismatch`. The visible cost is 29 more
  `silk_overlap` warnings between 0402/0603 outlines, which V11 accepts. The U306 text case (3.6) is the
  only one that involves text.
