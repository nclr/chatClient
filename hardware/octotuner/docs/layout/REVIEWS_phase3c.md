# Layout reviews, phase 3c (full board: DRC 0 errors, 0 unconnected, parity 0)
Three independent reviewers measured the integrated board (kicad/octotuner.kicad_pcb as of the phase-3c commit). The judge's rulings on these findings are ARCHITECTURE.md section 12 (V1-V19).

## RF and signal integrity

### Verdict

RF / signal-integrity review of kicad/octotuner.kicad_pcb (md5 6e0a76c7b1e53ea8f81ff3d69c686b55, unchanged by me). I measured everything with my own pcbnew/shapely scripts and kicad-cli PDF crops, which I looked at. Scripts and renders are in <reviewer scratch>

**DRC** (my run: `kicad-cli pcb drc --schematic-parity --severity-all` on the toolkit-staged copy):
- 57 violations, all warnings: 47 silk_overlap and 10 lib_footprint_mismatch.
- 0 errors, 0 unconnected items, 0 schematic-parity issues.
- Zone fills are current: a refill of a scratch copy with the project .kicad_pro/.kicad_dru changed 0 of 60 zones.

**Verdict:**
- No blocker and no major in the RF/SI scope. The controlled-impedance geometry, L2 continuity, pour clearances, B1 waivers, S26 cut-out construction, star, branches, fences, the cell input, crystal and switcher placement, and the IF pair all meet M2 and rulings B1-B9.
- Six minor findings:
  1. The B3 twists lack the ground-return vias within 1 mm that B3 requires through spec 03 rule 4.
  2. The two hub-to-hub pairs hug the board edge with the L2 plane edge 0.22 mm away.
  3. There is a 5.1 mm stitching gap on the S26 cut-out edge exactly where the signal leaves.
  4. About 1.6 pF of star-island copper is missing from the match model; worst UHF return loss 10.03 becomes 9.83 dB.
  5. One ring via is missing in every cell next to the ADC decouplers (5.0 mm pitch).
  6. Several spec-03 spacing and length rules are broken with no ruling to cover them; my estimates say they are harmless.

### rf_si-1 [minor] B3 twists: HUBA vias at (131.95,1.71), (131.95,2.31), (133.05,1.71), (131.95,4.44); HUBB vias at (150.29,103.2), (149.69,103.2), (147.56,103.2), (150.29,104.3); L3 GND islands under the twists

**Problem.** B3 requires the twists to be built per spec 03 section 6.2 rule 4, which asks for a ground via within 1 mm of each signal via. Only one of the eight twist vias has one. The L2-to-L3 return transition therefore goes through stitching vias 1.3-2.6 mm away. The HUBB island is tied down by only 2 GND vias. On L4, LEAFB_EN encircles the HUBB twist, so the L4 GND pour inside that loop is removed as an island; the render shows bare laminate around the twist pieces.

**Evidence.** Nearest GND via, centre to centre:
- HUBA_N (131.95,1.71): 1.80 mm
- HUBA_N (131.95,2.31): 1.39 mm
- HUBA_P (131.95,4.44): 1.50 mm
- HUBA_P (133.05,1.71): 0.75 mm (the only one that passes)
- HUBB_N (150.29,103.2): 1.57 mm
- HUBB_N (149.69,103.2): 1.95 mm
- HUBB_P (147.56,103.2): 1.30 mm
- HUBB_P (150.29,104.3): 2.58 mm

The HUBB island's GND vias are only (147.7,101.91) and (151.1,101.85).

Cavity via-pair estimate, L = (mu0*h/2pi)*ln(s^2/r^2) with h = 1.065 mm and r = 0.1 mm: 1.38 nH at 2.58 mm against 0.98 nH at 1 mm. That is about +0.4 nH, or roughly 4 ps (L/2Z) against 500 ps HS edges. The effect is small but asymmetric between P and N, so there is some mode conversion.

Render: png/twists_L4.png.

**Proposed fix.** Add a 0.45/0.20 GND via within 1 mm of each twist via:
- centre at least 0.60 mm from the signal via so the pads keep 0.15 mm clearance;
- landing on the L3 GND island;
- at least two more on the HUBB island.

Then extend the toolkit's B3 stats check to verify the 1 mm return-via condition, which it does not test today.

### rf_si-2 [minor] HUBA_N/HUBA_P along the top edge (y 0.66/1.14, x 132.7-201.5); HUBB_N/HUBB_P along the bottom edge (y 103.76/104.24, x 151.7-201.5)

**Problem.** Spec 03 rule 2 says no plane edge within 2 mm of an HS pair. No ARCH ruling covers these runs; BOARD.md I5 mentions them only as stitching gaps. Here the L2 plane ends 0.22 mm beyond the outer line, with no ground copper or stitching between the pair and the routed edge. The outer line loses part of its reference, the pair becomes unbalanced, and about 120 mm of 480 Mb/s pair is exposed at the board edge (EMI and ESD coupling).

**Evidence.** Length within 2 mm of the L2 outer edge, from pcbnew fills:
- HUBA_N 72.4 mm, HUBA_P 70.7 mm
- HUBB_N 59.6 mm, HUBB_P 58.2 mm

Geometry:
- L2 starts at y = 0.300 (saved fill and project refill agree);
- the HUBA_N outer copper edge is at y = 0.52, so the nearest plane edge is 0.22 mm away.

My 2-D quasi-static FD solve of the full cross-section with the plane cut 0.26 mm beyond the line, compared with an interior pair:
- Zdiff 93.29 Ω against 92.89 Ω;
- outer-line self impedance 58.14 Ω against 56.69 Ω (2.5 % P/N asymmetry).

**Proposed fix.** Move both edge lanes inward by at least 1.5 mm, or put a stitched L1 GND guard between the pair and the edge. If the floorplan cannot give the room, record an ARCH ruling with these numbers, since the impedance effect itself is small.

### rf_si-3 [minor] S26 antenna cut-out, east edge from (14.85,59.50) to (13.10,62.86), where LNA_IN leaves the cut-out at C2 (crossing at about (14.85,60.9)); a second gap from (11.0,62.38) to (9.43,63.10)

**Problem.** The GND vias around the cut-out are specified at 2.5 mm pitch or less (ARCH S26 / docs/footprints/rf.md section 7). The largest gap, 5.11 mm along the outline, sits exactly where the RF signal crosses from the cut-out onto the L2-referenced line. The return current there must detour to reach L2.

**Evidence.** - 27 GND vias sit 0.52-0.61 mm outside the outline.
- Largest gaps along the outline: 5.11 mm and 2.55 mm.
- The nearest GND via to the signal crossing is (15.4,59.5), 1.50 mm away.
- Rough loop-inductance estimate: about +0.3-0.5 nH in the return at the C2/LNA_IN transition.
- Everything else in the cut-out matches the spec: lands 0.75 mm margin (D1.1 0.65, R2.1 0.68, C2.1 0.20 by spec), no L1 pour, L3/L4 GND.

**Proposed fix.** Add one or two GND vias 0.3-0.6 mm outside the east edge, either side of where LNA_IN leaves (for example near (15.4,61.6) and (14.0,63.4), subject to the LNA_IN 0.6 mm rule). Add one in the (11.0,62.38)-(9.43,63.10) gap.

### rf_si-4 [minor] Star island RF_STAR (zone 'rf:star island') centred at (120.0,52.5); match model design/standalone/rf/tools/antenna_match.py

**Problem.** B7 accepted the star island size, but the match model that ARCH section 11 relies on (worst RL 10.03 dB) only counts the land capacitance at the star node (1.272 pF). The island copper adds about 1.6 pF more, which nothing models.

**Evidence.** Island copper: 12.66 mm2, 4.26 x 4.36 mm, perimeter 19.65 mm.
- Plate capacitance: e0*4.4*12.66 mm2 / 0.2104 mm = 2.34 pF.
- With fringe, about 2.9 pF in total, so about 1.6 pF is unmodelled.

I re-ran a patched copy of antenna_match.py (FINAL topology B, L9 = 13 nH, link 90.4 mm) with the extra capacitance as Cstar_x:

| Cstar_x | Worst UHF RL | Worst VHF RL |
|---|---|---|
| 0 | 10.03 dB | 8.54 dB |
| +1.0 pF | 9.96 dB | 8.42 dB |
| +1.6 pF | 9.83 dB | 8.35 dB |
| +2.0 pF | 9.74 dB | 8.30 dB |

Also with +1.6 pF:
- gain -0.12 dB at 650 MHz;
- 600-run tolerance analysis: worst case 7.89 -> 7.79 dB, 5th-percentile point 8.84 -> 8.67 dB.

**Proposed fix.** Add the island capacitance to the model, or shrink the island toward the land ring, and restate the S24/section-11 figures. Keep 15 nH as the first L9 tuning step at the first article.

### rf_si-5 [minor] Shield ring (T9) of every cell, cell-local x 11.5-16.5 on the USB-side edge. Board (52.5-57.5, 14.0) in cell 1, (92.5-97.5, 14.0) and so on in the top row, and (67.5-62.5, 91.0) and so on in the bottom row. RTL2832U ADC decouplers C1127/C1136/C1141/C1135 (and their counterparts in each cell)

**Problem.** The ring is specified at 2.5 mm via pitch (spec 05 sections 4.6/6.4, ARCH L6). One ring via is missing in all eight cells, under the silk reference text of the cap row. The four ADC-supply decouplers whose GND pads touch the ring at that spot therefore return to L2 through 0.7-2.4 mm of L1 copper.

**Evidence.** - Ring pieces: 2 x 1.0 mm tracks per cell, 127.5 mm in total, 56 vias.
- Port gaps are 3.0 mm (RF) and 5.5 mm (USB), as decreed.
- The largest straight via-to-via gap is 5.00 mm, the same in all 8 cells. The corners measure 3.05 mm along the ring but only 2.16 mm straight.
- GND pads at y 14.82, with the ring vias at y 14.25. Nearest GND via:
  - C1127 1.79 mm
  - C1136 2.42 mm
  - C1141 1.51 mm
  - C1135 0.73 mm

Render: png/ringgap.png shows the silk text over the empty via position.

**Proposed fix.** Move the C1127/C1136/C1141/C1135 silk references off the ring line and place the omitted ring via at cell-local (14.0, 0.25), board (55.0, 14.25) in cell 1, in every cell.

### rf_si-6 [minor] USB_T1/USB_T2 (x 100.45-136.64, y 10.24-11.44); USB_T7/USB_T8 (x 100.5-137.05, y 93.35); HUBA/HUBB at the root fan-out (y 24.99, x 201.40-203.75); hub crystals Y301/Y302/Y303 and their X_OUT/X_IN nets; HUBB link

**Problem.** These deviate from spec 03 and no ARCH ruling covers them (B9 accepts only a pair-to-pair stretch inside the B1 zone and the root crystal's distance from its pins):
- Rule 6 asks for 0.9 mm or more to another pair; T1/T2 and T7/T8 run at a 0.60 mm edge gap for about 36 mm each, and HUBA/HUBB run at 0.24 mm for 2.35 mm outside ESCAPE_U301.
- Rule 6 also asks for 2 mm or more to crystals; the three hub crystals are 0.72-0.97 mm from a pair.
- Rule 3 limits U301 to leaf at 120 mm; HUBB is 148.49 mm.
- Rule 10 asks for the crystal within 5 mm of its pins; the leaf X_IN pads are 7.95 mm from pin 33, more than even B9's 6.5 mm root allowance.

**Evidence.** Pair spacing:
- T1/T2 edge gap 0.60 mm over 36.2 mm outside the escape zones; T7/T8 0.60 mm over 36.5 mm.
- 2-D 4-conductor estimate at 500 ps edges: NEXT -45 dB, FEXT -55 dB. That is about 2 mV on 400 mV, against a 100-150 mV squelch threshold.

Crystals:
- Crystal pad outline to the nearest pair: Y301-USB_UP 0.97 mm, Y302-HUBA 0.72 mm, Y303-HUBB 0.86 mm.
- X_OUT copper is 0.24-0.27 mm from the pair (inside the B1 zones), and 5.9-7.2 mm of pair centreline lies within 1 mm of X_OUT.

Lengths:
- HUBA 107.3 mm and HUBB 148.49 mm, both with 0 skew.
- Estimated HUBB loss at 0.5 dB/100 mm (240 MHz): about 0.75 dB.
- Leaf X1_IN/X2_IN track 9.59 mm, roughly 0.85 pF stray (0.088 pF/mm), which pulls the crystal frequency by a few ppm.

All of these are harmless by estimate.

**Proposed fix.** Record a ruling that accepts these with the estimates above. Where strip room allows, spread T1/T2 and T7/T8 to a 0.9 mm edge gap. No layout change is needed for the HUBB length or the crystal pulling.

### Checked and found in order

- DRC (my run, staged copy, --schematic-parity --severity-all): 0 errors, 57 warnings (47 silk_overlap, 10 lib_footprint_mismatch), 0 unconnected, 0 parity issues.
- Zone fills are current: a scratch-copy refill with the project rules changed 0 of 60 zones.
- Track widths per M2:
- RF75: 69 segments, all 0.14 mm, 371.171 mm, F.Cu only.
- RF50: 17 segments, all 0.35 mm, 99.175 mm.
- USB90: 0.28 mm on F.Cu, 1288.02 mm.
- USB90 neck-downs 0.20/0.15: 41.161 mm in total, at most 1.79 mm per pin (2 mm or less).
- USB90 on B.Cu: only the twist pieces, 7.571 mm.
- Pair geometry and vias:
- Pair gap 0.20 mm along about 98 % of every pair; necks at 0.15 mm.
- Intra-pair skew 0.000 mm on every pair.
- The only vias on controlled nets are the 8 twist vias.
- L2 is one GND piece of 24458 mm2. The only openings under controlled tracks are:
- the S26 cut-out and J1 antipad under RF_ANT (3.66 mm);
- the twists' own-net antipads;
- the +3V3_HUB1/2 via antipad at (139.25, 9.905)/(139.25, 95.095), whose edge is 0.049 mm beside the USB_T2_P/T3_N (T6_P/T7_N) edges (an allowed antipad, negligible).
- Pour clearance: every L1 pour is at least 0.400 mm from all RF75/RF50/USB90 tracks. RF node zones are at least 0.401 mm away, and 0.75 mm inside the cut-out. Pads keep 0.15 mm by design.
- B1 waived proximities, all 1.5 mm or less (length waived, then distance from the controlled track):
- U1k01 TUN_VCC23: 0.453 mm at 0.349 mm (x8 cells)
- U1k02 +1V2_USB: 1.400 mm at 0.225 mm (x8)
- U301 +3V3_HUB0: 1.078 mm at 0.207 mm
- U301 X0_OUT: 0.484 mm at 0.266 mm
- U302 +3V3_HUB1: 1.460 mm at 0.227 mm
- U302 X1_OUT: 1.386 mm at 0.270 mm
- U303 +3V3_HUB2: 1.460 mm
- U303 X2_OUT: 1.386 mm
- No violating proximity lies outside an ESCAPE zone.
- B3 twist construction (apart from the return vias in finding 1):
- 2 vias per line.
- HUBA L4 pieces 3.186 mm (P) and 0.6 mm (N); HUBB under 4 mm.
- Every L4 piece lies over its L3 GND island (HUBA x 130.45-133.80, y 1.0-5.05; HUBB x 146.75-151.35, y 101.7-104.7).
- Straight-line distance to the leaf hub pin is 9.84 mm or less.
- S26 cut-out construction:
- Rule area 41.03 mm2 against my rebuild of the spec at 41.14 mm2.
- Land margins 0.75 mm (L9.2 0.913; D1.1 0.65, R2.1 0.68 at the C2 centre-line edge; C2.1 0.20 by spec).
- No L1 pour inside; L1 pour 0.65-1.29 mm from the lands.
- L3 GND covers the outline plus 2 mm, except the J1 leg thermal gaps of 3.27 and 1.6 mm2. L4 is GND throughout.
- J1 antipads 19.58 mm2 (5.0 mm) on all four layers.
- RF_ANT is at least 0.90 mm from all non-ground copper; the 0.90 mm is C1's own land gap, accepted by B7.
- LNA isolation:
- LNA_IN and LNA_OUT copper are 2.29 mm apart, with 1.79 mm of the GND tab between them.
- Input goes west, output east; RF_LINK50 is 6.8 mm from LNA_IN.
- Shunt-part ground vias:
- Front-end shunts have 2 or more each: GDT1 4, R1 5, D1 2, R2 3, L2 3, L3 2, C5 2, C6 3, C10 4, C11 3, C12 3, R19 2, C7 3, C8 3.
- The cell BAV99 (D1101) has its own vias on both GND pins (3 and 1).
- Star: centre (120.0, 52.5), ten radial slots at a 1.95 mm radius, 36 degrees apart, symmetric.
- Branches: T1/T4/T5/T8 61.703 mm and T2/T3/T6/T7 22.762 mm, in equal pairs, all 100 mm or less. Arcs R 2-3 mm, port bends R 2/0.8 mm. RF_LINK50 is 90.419 mm (S25 allows 85-100).
- Fences:
- RF_LINK50: 60 and 70 GND vias, 0.93-1.89 mm offset, largest gap 2.50/3.04 mm.
- Branches: largest gap 2.50-4.89 mm; the 4.89 mm is at the outer side of the T1/T4 port bends, within spec 05's 5 mm.
- Rows at y 46.3/48.0/50.75/54.25/57.0/58.7 are at 2.5 mm pitch.
- T2-to-T1 edge gap 1.86 mm and link-to-T1/T8 3.255 mm, with fence rows between.
- Cell input (cell 1):
- TUN_RFIN is 2.83 mm.
- The only other-net L1 copper within 1.5 mm is adjacent R860 pins (TUN_VCC23 0.25 mm, B1-waived; NC 0.30; +3V3_TUN 0.705; TF1P 0.75).
- The L4 +3V3_TUN track 0.30 mm from TUN_RFIN in plan is shielded by L2 GND and L3, and lies outside the 'no L4 under RF input' rule area.
- Crystal Y1101:
- 10 GND vias within 3 mm (B8 asks for 6 or more); body 2.98 mm from R860 pins 8/9.
- No L4 copper under the crystal; L3 VMID beneath.
- Only the slow I2C lines run nearby on L1.
- Cell 1.2 V switcher:
- SW_LX 3.95 mm by 0.4 mm.
- Distance from SW_LX: crystal pads 2.91 mm, XTAL_YI 2.35 mm, R860 pin 24 10.99 mm (10 mm or more), RF_A/B 12.89 mm, IF 8.2 mm, USB_T1 pair 5.22 mm.
- Output cap C1129's GND via is 1.14 mm away; C1124 sits 1.1 mm from pins 25/26.
- IF pair: P 21.686 mm, N 19.57 mm (difference 2.12 mm; B8 accepts 2.35), coupled at 0.5 mm pitch.
- Hub crystals: 5 (Y301), 7 (Y302) and 6 (Y303) GND vias within 3 mm; no other-net L4 copper within 1 mm; L3 +3V3 beneath.
- USB aggressors:
- Buck and cell switch nodes are at least 5.82 mm from the T pairs and 11.7 mm from HUBA/HUBB.
- PWR_EN lines are at least 0.51 mm away on L1.
- L4 crossings under the pairs (LEAFA_EN 74 mm, LEAFB_EN 52 mm, PWR_EN_1 27 mm, PWR_EN_8 24 mm) have L2 GND between, as B5 allows.
- L3 splits under L1 controlled tracks (all with solid L2 GND 0.21 mm below the tracks, so no SI effect):
- HUBB_N runs 17.75 mm along the VMID/+3V3 split at x = 200.21.
- USB_T2_P 11.7 mm and USB_T8_N 9.25 mm.
- Branch port crossings are perpendicular, 0.3 mm.
- ARCH 7.1 allows this because L2 is the reference; it conflicts only with the L3 row of the older spec 05 section 2.1 table.
- +5V5_PRE: 0.5 mm on L4 only, under L3 VMID for 200 mm, within 0.5 mm of an L3 split for 164 mm. It crosses under HUBB/T5 with L2 and L3 between. It is a DC line: about 30 pF to L3 gives microvolt-level coupling.

### Not checked

- Full-wave and 3-D behaviour of the J1 launch, the S26 cut-out, the star junction and the twist via transitions. I only made quasi-static 2-D solves and lumped estimates.
- The real R860 input impedance and the in-cell match. The branch, cell and port interaction was not simulated.
- Emission spectra of the RTL2832U 1.2 V switcher (its frequency is unpublished), BUCK1 and BUCK2, and their radiated coupling into RF_LINK50 and the branches. Only distances were measured.
- USB eye diagrams and compliance. Only impedance, skew and crosstalk estimates were made.
- As-fabricated impedance with JLC's real etch, copper and mask. My solver reads about +2.5 % against spec 05, so I used only relative deltas.
- PGA-103+ stability with the layout parasitics, and the effect of the shield frame (no can is fitted).
- Detailed cell checks (input chain, crystal, switcher, IF) were measured on cell 1 only. Cells 2-8 are transform copies; the board-wide scans (widths, pours, rings, fences, crossings, L3 splits) covered all eight.
- Thermal behaviour and current density on power copper; these are outside the RF/SI scope.

## Manufacturability and assembly (JLCPCB)

### Verdict

My DRC rerun (kicad-cli 9.0.9, pcb drc --schematic-parity --severity-all on a staged copy, because the direct run segfaults on ${SHEETNAME}) gives 0 errors, 57 warnings (47 silk_overlap, 10 lib_footprint_mismatch: U1102-U1802 x8, J1, J401), 0 unconnected items and 0 parity problems. The result is the same with --all-track-errors and after a fresh pcbnew zone refill. Turning on the checks that are ignored by default adds only one item, a benign footprint_type_mismatch on J301. My own geometry checks against the JLC limits in spec 05 section 1 all pass. They cover track and space, drills and annular rings, hole-to-hole, copper to edge, inner-layer hole clearance, mask web, tenting, exposed-pad vias against EP_VIAS on all 30 parts, stencil area ratio, fiducials, outline, BOM/DNP/pos in both directions, and reference designators. I found no blocker. There are 2 major findings: (1) a row of strap resistors 0.82 mm from the south long edge, and 10 more parts at 1.88 mm, on the only edges that can take panel rails; (2) a via in the pad of C335.1 and C355.1, partly open to solder. There are 4 minor findings: paste on all 152 DNP pads, footprint silk strokes at 0.12 mm, 0.65-0.99 mm gaps inside the 1.0 mm QFN/WSON ring, and test pads 0.8-1.3 mm from part bodies. Scratch work is in <reviewer scratch> (DRC JSON drc_mine.json, drc_refill.json, drc_strict.json; renders under r/; Gerbers, drills and pos under fab/; pin-1 data in polar.json; spacing data in spacing_viol.json).

### dfm_assembly-1 [major] South long edge (y=105): R356, R358, R359, R364, R365 at x 125.1-129.9, y 103.4 (leaf B strap row; design/pcb/blocks/usb_leaves_b.py STRAP_YB = 1.6). North edge (y=0): R384, R394, C321, C334, C384 at y 2.2 (usb_leaves_a.py ROW_Y = 2.2). South mirror of that row: R388, R398, C322, C354, C388 at y 102.8. Also R336, R338, R339, R344, R345 (usb_leaves_a.py STRAP_Y = 3.5), C335, C355 and the C404 can on the east edge.

**Problem.** Parts sit inside JLC's 2.5 mm keep-out from the board edge (TERMS, DFM item 3) and inside the project's own ≥3.0 mm rule for the long edges. Panel rails can only go on the long edges: the J1 thread sticks out about 19.7 mm past the west edge, and J301 and J401 overhang the east edge. Every one of these parts therefore sits next to the rail break line. The worst row is 0.82 mm from the edge, and six of the 1.88 mm parts are MLCCs, which are the parts most prone to flex cracks at depanelling. JLC will either refuse the parts or add rails, and breaking off those rails stresses exactly these parts.

**Evidence.** Measured from the courtyard/fab body and land of each part to the Edge.Cuts outline (scratch edge.py, render r/edgeB2.png):
- R356, R358, R359, R364, R365: 0.82 mm to y=105.
- R384, R394, C321, C334, C384 and R388, R398, C322, C354, C388: 1.88-1.89 mm.
- R336, R338, R339, R344, R345: 2.72 mm.
- C335, C355: 2.84 mm.
- C404 (220 µF can): 1.40 mm to x=240.
- R320, R321: 2.22 mm; D310, D311: 2.28 mm.
- C424, C429: 2.5 mm; GDT1: 2.55 mm.
The L3 +3V3 plane and the GND pours stop 0.30 mm from the long edges. That is fine for routed or mouse-bite separation (JLC 0.2 mm) but below the 0.4 mm copper clearance JLC asks for at a V-cut.

**Proposed fix.** Move the strap and decoupling rows to ≥3.0 mm from y=0 and y=105: raise STRAP_YB, ROW_Y and STRAP_Y and mirror the change in the B leaf. The space is there because the street between the hub and the edge is routed on L1/L4. Keep C404 at least 2.5 mm from the east edge, or accept it explicitly, since no rail goes there. Specify mouse-bite (routed) rails, not V-cut, on the long edges in the order notes.

### dfm_assembly-2 [major] C335 pad 1, via at (134.65, 4.19); C355 pad 1, via at (143.85, 100.81). Placed by usb_leaves_a.py (C335 at (135.0, Y0-2.9, 90), GND/rail via at pad.y - 0.72) and the B leaf mirror. Secondary: U302 pad 5 via at (139.25, 9.905) and U303 pad 5 via at (139.25, 95.095); FB401.2 vias at (210.65, 54.55/55.65); C431.1 vias at (222.01, 89.2/90.1); FB403.1 via at (214.29, 37.65).

**Problem.** Untented, unfilled via-in-pad on a small passive. This breaks spec 05 section 3.6 rule 3 (no via in an SMD pad). The open drill hole pulls solder out of the land during reflow, so the joint is starved and the part can tombstone. On the secondary items the via copper merges with the land or sits a fraction of the 0.10 mm mask web from the pad opening, so the mask dam that keeps solder out of the via is too thin to be made reliably.

**Evidence.** Scratch viapad.py / viapad2.py, render r/c335.png:
- 39 % of the 0.20 mm hole area lies inside the land's F.Mask opening, 24 % under the paste aperture, and 34 % of the via ring is under paste.
- Hole volume through 1.6 mm ≈ 0.05 mm³ against about 0.035 mm³ of paste on the land, so the hole can take all of the land's solder.
- U302.5 / U303.5: the via ring overlaps the land copper; the hole is fully covered by mask (0 % open). Render r/u302p5.png.
- FB401, C431, FB403: the via ring edge is 0.026-0.037 mm from the pad's mask opening.
- Y302 / Y303 GND vias come within 0.025 mm of pad 4 copper; holes covered.

**Proposed fix.** Move the C335 and C355 GND vias out until the via copper has ≥0.10 mm of mask from the land opening, for example 0.15-0.2 mm further from pad 1. Pull the U302.5 / U303.5, FB401, C431 and FB403 vias back by the same rule. Ordering via-in-pad filling and capping (POFV) from JLC would also fix it, but that is a paid option for only two pads.

### dfm_assembly-3 [minor] F.Paste of all 52 DNP parts (152 pads), including C1x15, C1x22, C435, D3, R1x04, R1x08, R1x22, R3, R5 and the SOIC-8 U1103-U1803.

**Problem.** Paste apertures are produced for parts that will not be placed. The stencil prints solder onto the bare lands, which reflows into domes. That makes later hand-fitting or rework of the options harder and can leave loose solder balls on the SOIC-8 rows.

**Evidence.** Plotted F.Paste Gerber (scratch paste.py, fab/): 2766 flashes = 2614 fitted pads + 152 pads of the 52 DNP parts. Every DNP part is correctly excluded from pos.csv (879 rows) and from the BOM, so only the paste layer is affected.

**Proposed fix.** Remove F.Paste from DNP footprints in the generator: drop the paste layer from their pads, or give them a large negative paste margin, before plotting the stencil. Alternatively ask JLC to block those apertures.

### dfm_assembly-4 [minor] Footprint F.Silkscreen strokes across the board, including the LED, diode and crystal polarity brackets.

**Problem.** 2025 silk line segments are 0.12 mm wide, below the JLC minimum silk line of 0.15 mm (spec 05 section 1.4). Thin lines can be dropped or broken, and the polarity brackets are the marks a checker needs. The project DRC rule only checks text, so this is not flagged.

**Evidence.** Scratch silk.py: 2025 footprint silk strokes at 0.12 mm. All 148 front texts are ≥1.0 mm high with ≥0.15 mm strokes. Filled pin-1 triangles and the 0.4 mm QFN-48 dot are unaffected. No silk overlaps a mask opening or the outline.

**Proposed fix.** Set footprint silk line width to 0.15 mm in the footprint generator or the library copies, and add a DRC silk-line minimum of 0.15 mm.

### dfm_assembly-5 [minor] WSON-6 U1104-U1804 (all 8 cells), U404, U301, U401.

**Problem.** Neighbours sit inside the 1.0 mm body-to-body ring that spec 05 section 4.6 requires around leadless QFN/WSON packages, which is there for AOI and X-ray access and rework. The cell layout notes claim compliance.

**Evidence.** Scratch spacing3.py, body hulls from F.Fab shrunk by half the line width:
- U1x04: C1x46 0.65 mm, C1x45 0.79 mm, C1x43 0.90 mm, the same in all 8 cells.
- U404: C454 0.80 mm, C452 0.95 mm.
- U301: C315 0.80 mm.
- U401: R411 0.988 mm.
The RTL2832U (minimum 1.025 mm), the R860 and the leaf hubs comply.

**Proposed fix.** Push those capacitors out to ≥1.0 mm, or record an explicit spec waiver (the capacitor gaps are wide enough for placement) and correct the claim in cell.md.

### dfm_assembly-6 [minor] TP402, TP409, TP410, TP411, TP405, TP303, TP301, TP412; the TP301-TP305 row.

**Problem.** These test pads are closer than the 1.5 mm part-body clearance spec 05 section 7.1 requires for probe and pogo access. TP410 sits next to the 10 mm-high C404 can.

**Evidence.** Scratch tp.py, pad edge to the nearest component body:
- TP402 to D401: 0.80 mm
- TP409 to C415: 0.90 mm
- TP410 to C404: 1.00 mm
- TP411 to FB403: 1.05 mm
- TP405 to R413: 1.08 mm
- TP303 to U306: 1.25 mm
- TP301 to D310: 1.31 mm
- TP412 to J402: 1.32 mm
The TP301-305 row is on a 2.35 mm pitch (1.35 mm gaps). Every S17 test net is present, bare (no paste) and labelled.

**Proposed fix.** Shift these pads to clear 1.5 mm from the nearest body, prioritising TP410 at the tall can and TP402. Alternatively accept hand-probe-only access and drop any bed-of-nails plan.

### Checked and found in order

- DRC rerun: 0 errors, 57 warnings (47 silk_overlap, 10 lib_footprint_mismatch: U1x02 x8, J1, J401 modified on purpose), 0 unconnected, 0 parity. Same result with --all-track-errors and after a pcbnew ZONE_FILLER refill. Default-ignored checks add only J301 footprint_type_mismatch (benign). Files: <reviewer scratch>, drc_refill.json, drc_strict.json.
- Outline: 240 x 105 mm, R2 corners, closed (4 arcs + 4 lines). No copper outside it. Copper to edge ≥0.30 mm on all four layers (JLC 0.2, project 0.3).
- Track and space: minimum width 0.14 mm on F.Cu and 0.12 mm on B.Cu (36 leaf-strap segments); no tracks on L2/L3. Minimum different-net clearance 0.150 mm on F.Cu, 0.1505 mm on inner layers (true arcs modelled). All above JLC 0.09 mm.
- Vias: 2869 at 0.45/0.20 and 323 at 0.60/0.30, all through; annular ring ≥0.125 mm. Via hole to via hole ≥0.213 mm (JLC 0.2). Pad hole to any hole ≥0.835 mm (oval holes modelled with GetEffectiveHoleShape).
- Inner layers: via hole to foreign copper ≥0.275 mm (JLC 0.2); PTH hole to foreign copper ≥0.50 mm (JLC 0.3).
- THT annular rings: J1 0.305 mm centre and 0.52 mm legs; J401 0.5 mm; J402 0.35 mm; J301 slots 0.3 mm, plus 2 NPTH of 0.6 mm; M3 holes 6.0/3.2 mm. J1 legs are solid on L2 and thermal-relieved on L1/L3/L4, as spec 4.4 requires.
- Solder mask: minimum web 0.150 mm measured on the board (QFN-48, USB-C, SOT-583) and 0.15 mm in the plotted F.Mask Gerber, against JLC 0.10. F.Mask is regions only. B.Mask has 22 openings, all THT pads or holes, so every via is tented.
- Exposed pads: on all 30 QFN/WSON/EP parts the via count equals EP_VIAS within 5 µm placement (QFN-48 x8 = 9, QFN-24 x8 = 5, QFN-36 x3 = 9, WSON-6 x10 = 2, U1 = 7). All vias are GND 0.45/0.20 and sit only in the masked streets (0.60 mm), with ≥0.075 mm to a mask window and ≥0.10 mm to paste. EP paste coverage 53-59 %.
- Stencil: area ratio ≥0.66 for all 2766 apertures (worst is a QFN-48 land: 0.82 at 0.10 mm stencil, 0.69 at 0.12 mm). No paste on test pads or fiducials; B.Paste is empty.
- Silk text: 148 front texts, all ≥1.0 mm high with 0.15 mm strokes. No silk over pads or holes, none outside the outline. B.Silk carries only the JLC order-number placeholder.
- Reference designators: all within the policy ranges. The 8 tuner cells have identical 86-part sets with matching numbering. ICs, diodes, crystals, connectors and test pads are labelled on silk; passives are labelled on F.Fab.
- BOM / DNP / CPL: 879 fitted parts = 879 BOM designators on 99 lines; value, footprint and LCSC number match in both directions. 52 DNP parts = the dnp.csv list; all have pads and none is in pos.csv. pos.csv has 879 rows, all top side. The 30 non-BOM items (FID x3, H x6, TP x21) are excluded correctly.
- Fiducials: at (8, 12), (232, 12) and (8, 93), in an asymmetric L. Each is a 1.0 mm pad with a 2.0 mm mask opening and 3.0 mm copper clearance, 8 mm from the edges. This meets JLC and the 3x-diameter guideline.
- Mounting holes: 6 x M3 (3.2 mm drill, 6.0 mm pad); the nearest part is ≥5.0 mm from each centre (H406 to C387), which meets the 4.5 mm rule.
- Connectors: J301 fab 0.54 mm (courtyard 0.74 mm) past x=240, accepted under B9; J401 and J1 0.05 mm. No component under any connector body or the F-connector thread. No SMT within 3 mm of J401/J402. J1 neighbours (GDT1 0.79 mm, D1 1.62 mm, C1 2.16 mm, L9 2.65 mm) are accepted by B7, with free solder access from the bottom.
- Spec 4.6 spacing table: every class passes except the leadless-package ring (reported as a finding). Tall parts were checked: R433 0.78 mm from J401, C436/C437 0.6 mm from L402, C401 0.63 mm from L403, D402/F401 0.6 mm from Q401. Spec 05 gives no number for these, so they are not reported as findings.
- Polarity marks: every polarised family carries a mark. The rotational-symmetry test flagged only QFN-48 as symmetric, and it has the board-level 0.4 mm dot at local (-3.0, -3.5) at the pin-1 corner, visible and not clipped. Montage: <reviewer scratch>
- Pin-1 table, part 1 (CPL check; full data in <reviewer scratch>). Format: family, rotation, pin-1 side, parts at the pin-1 position.
- CP_Elec, 0, W: C404 (230.35, 64.8)
- SOD-882, 90, S: D1 (13.85, 59.9)
- SOD-882, -90, N: D3 (DNP)
- SOD-882, 180, E: D301 (228.15, 23.55), D302 (228.15, 17.25)
- SOD-123 / SMB, 0, W: D401 (205.65, 49.6), D402 (206.55, 57.75)
- SOT-23, 180, ES: D1101-D1401, U306 (222.24, 31.25)
- SOT-23, 0, WN: D1501-D1801
- LED 0603, 0, W: D1102-D1402, D310, D311, D331, D351
- LED 0603, 180, E: D1502-D1802
- LED 0805, 180, E: D403 (219.14, 66.2)
- Pin-1 table, part 2 (connectors and magnetics). Format: family, rotation, pin-1 side, parts.
- F connector, 0: J1, centre pin at (7.78, 52.5)
- USB-C, 90: J301
- Barrel jack, 90: J401, pin 1 at (226.3, 78.0)
- JST XH, 0: J402, pin 1 at (209.5, 96.5)
- ACM2012, 180, ES: L301 (219.03, 20.9)
- ACM7060, 180, ES: L403 (217.6, 78.0)
- TO-252, -90, EN: Q401, gate at (210.49, 60.75)
- SOT-89, 90, WS: U1 (23.95, 59.66)
- Pin-1 table, part 3 (ICs and crystals). Format: family, rotation, pin-1 side, parts.
- QFN-24, 180, ES: U1101-U1401
- QFN-24, 0, WN: U1501-U1801
- QFN-48, 0, WN: U1102-U1402
- QFN-48, 180, ES: U1502-U1802
- SOIC-8 (DNP), 0, WN: U1103-U1403
- SOIC-8 (DNP), 180, ES: U1503-U1803
- WSON-6, -90, EN: U1104-U1404, U403
- WSON-6, 90, WS: U1504-U1804
- WSON-6, 0, WN: U404
- QFN-36, 0, WN: U301
- QFN-36, 90, WS: U302
- QFN-36, -90, EN: U303
- SOT-23-6, 180, ES: U304
- SC-70-5, 0, WN: U305
- VQFN-HR-14, 90, WS: U401
- SOT-583-8, 0, WN: U402
- Crystal 3225, 0, WS: Y1101-Y1401, Y301, Y302
- Crystal 3225, 180, EN: Y1501-Y1801, Y303
- Test-pad coverage: every net on the S17 list has a bare, labelled test pad. Placement problems are reported in the findings.

### Not checked

- JLC's online DFM and Gerber viewer: not run, because no upload was made. My check is limited to my own plots in <reviewer scratch>
- CPL rotation offsets against JLC's part-library zero orientation. This needs the JLC placement preview; the pin-1 table above is the input for it.
- QFN-48 lands of 0.20 mm against JLC's commonly quoted 0.25 mm minimum SMD pad width. Spec 05 marks this UNVERIFIED and I could not confirm the current JLC limit.
- Whether JLC will demand rails or a panel at all for a 240 x 105 mm single board, and which rail method it would use. The edge finding assumes rails on the long edges.
- Tombstone risk from the thermal imbalance of solid pad-to-pour connections on small passives. That needs a thermal and paste simulation, not a geometry check.
- AOI shadowing by tall parts (C404 can, L402, L403, J401, Q401). Spec 05 gives no numeric rule.
- How JLC handles paste-in-hole or wave soldering for the J301 shell slots and the J1, J401, J402 THT legs. That depends on their process choice.
- J401's 1.6 mm round holes against the real blade terminals (accepted deviation in docs/footprints/power.md), and the J402 circuit-1 polarity (UNVERIFIED in the footprint notes).
- 3D and enclosure clearances, and connector mating heights.
- Electrical function, RF and impedance performance, and schematic correctness: outside this manufacturability review.

## Power integrity and thermal

### Verdict

My own DRC run (kicad-cli pcb drc --schematic-parity --severity-all on the staged board, refilled) gives 0 errors, 57 warnings (47 silk_overlap and 10 lib_footprint_mismatch), 0 unconnected and 0 parity issues. --all-track-errors gives the same. This matches the integrator.

I found no blocker or major issue in power integrity or thermal. I measured everything on /home/user/chatClient/hardware/octotuner/kicad/octotuner.kicad_pcb with my own pcbnew, shapely and numpy scripts, solvers and renders, all in <reviewer scratch> (dcdrop.py, run_vmid.py, run_3v3.py, plate.py, decap.py, creep.py, swdist.py, surge.py, l2.py, render.py, plus renders rv_buck1.png, rv_jack.png and rv_surge.png).

Rail drops, from a 3-layer raster DC solve:
- VMID: 17.5 mV below the sense point at the farthest cell (T8) at 20 C, about 20 mV at 60 C, inside the 30 mV allowance.
- +3V3: 7.1 mV worst (leaf B) at 435 mA.
- +5V5_PRE: 33 mV at 150 mA (38 mV hot).

Integrator claims I confirmed:
- +3V3 erosion neck 1.518 mm.
- VMID tie B minimum 2.02 mm. Tie A minimum is 2.32 mm.
- Tie vias: 6 + 10 (tie A) and 6 + 8 (tie B).

The L2 ground plane is one piece with no tracks on it.

Switch nodes and power inductors meet the 60 mm and 25 mm rules (nearest IF pair 28.5 mm). Minimum clearance from the 20 V nets to any other net is 0.20 mm on every layer, against 0.10 mm required by IPC-2221B for 16–30 V.

The 2-D thermal model (12 W, h = 23 W/m2K) gives a mean board rise of 20.7 K. At 35 C ambient the hottest crystal (cell 4) sits at about 61 C typical and 68 C at all-maximum dissipation, against its +70 C rating. So P6 holds, but with a thin margin.

Nine minor findings follow, in order:
1. Supply pins whose decoupling capacitors are more than 1.5 mm away.
2. All input current passing through two vias at FB401.
3. BUCK1: bulk-capacitor ground terminals, PGND via count and CBOOT distance.
4. BUCK2: input-capacitor loop.
5. Copper around the cell LDO exposed pads below the 50 mm2 rule.
6. The +5V5_PRE link drop eating into the RF LDO headroom.
7. The surge path running beside the HUBB USB pair.
8. Missing +3V3_Tn test pads, and ground pads more than 10 mm away.
9. The thin crystal margin under P6.

### power_thermal-1 [minor] Supply pins in all 8 cells (U1k01 R860, U1k02 RTL2832U), the hubs U301/U302/U303 and U402. Spec: 01_tuner_core rule 9 (each 100 nF within 1.5 mm of its pin).

**Problem.** 21 of the 58 distinct supply pins (cells counted once) have their nearest same-net capacitor more than 1.5 mm away, measured pad edge to pad edge. 27 are more than 1.0 mm away. Several of these are on the tuner and hub core supplies, and every cell repeats the pattern 8 times.

**Evidence.** decap.py: nearest non-DNP capacitor on the same net, pad-edge gap, then that capacitor's GND pad to the nearest GND via. Worst ten:
- U301 pin 34 PLLFILT, C318: 4.08 / 0.33 mm (optional cap per datasheet).
- U302/U303 pin 5 VDD33 (+3V3_HUB1/2), C336/C356: 3.81 / 0.44 mm.
- U302/U303 pin 14 CRFILT, C337/C357: 3.79 / 1.25 mm (optional cap per datasheet).
- R860 U1k01 pin 11 +3V3_TUN, C1k06: 3.30 / 0.33 mm.
- U302/U303 pin 34 PLLFILT, C338/C358: 2.95 / 0.44 mm.
- RTL U1k02 pin 44 +1V2_ADC, C1k35: 2.89 / 0.38 mm.
- U1k02 pin 43 +3V3_ADC, C1k28: 2.70 / 0.40 mm.
- U301 pin 36 +3V3_HUB0, C316: 2.62 / 1.33 mm.
- U1k02 pin 47 +1V2_ADC, C1k35: 2.59 / 0.38 mm.
- U1k01 pin 2 +3V3_TUN, C1k05: 2.47 / 0.33 mm.
Also over 1.5 mm: U1k02 pin 34 (2.17), U301 pins 10/15/14 (2.24/2.02/1.99), U306 pin 3 (1.94), U402 pin 3 (1.83), U401 pin 2 VCC (1.74), U301 pin 5 (1.69).

**Proposed fix.** Move the 0402 100 nF capacitors to the pin side of their fan-out, giving a direct pin-to-cap-to-via path:
- C1k06 and C1k05 on R860 pins 11 and 2.
- C1k35 and C1k28 on RTL pins 43, 44 and 47.
- C336 and C356 on leaf-hub pin 5.
- C316 on root-hub pin 36.
The CRFILT and PLLFILT capacitors are optional per the USB2514B datasheet, so they come last.
Since the cells are copies, one cell edit fixes all eight.

### power_thermal-2 [minor] FB401 pad 2 VIN_PROT island on L1, bounds x 209.5-211.1, y 54.1-56.0 (2.9 mm2); its two vias at (210.65, 54.55) and (210.65, 55.65).

**Problem.** Every amp drawn from the input (BUCK1, BUCK2, fan, C404) leaves the FB401 L1 island through only two 0.6/0.3 mm vias into the L4 VIN_PROT strap. Against the 3.5 A worst case, each via carries 1.75 A, which is above the IPC-2221 10 K rating of one via.

**Evidence.** surge.py: the L1 VIN_PROT piece touching FB401.2 is 2.9 mm2 and contains exactly 2 vias.

Calculation: IPC-2221, I = k * dT^0.44 * A^0.725, with k = 0.048 (external) and A in mil2.
- Barrel cross-section with 20 um plating on a 0.3 mm drill: pi * 0.32 * 0.02 = 0.0201 mm2 = 31.2 mil2.
- Rating at a 10 K rise: 1.60 A per via.
- At 3.5 A (1.75 A per via): about 12 K rise.
- At the 04_power design maximum of 1.81 A (0.9 A per via): about 3 K rise.

The rest of the input path is wider (rise at 3.5 A):
- VIN_CM bottleneck 3.475 mm: 3.1 K.
- VIN_RP strip 2.995 mm: 3.9 K.
- L4 VIN_PROT strap neck 2.497 mm under U401: 5.3 K.
- VIN_FUSED: 9.1 mm.

The 3.5 A case is also above F401 (3 A slow-blow) and FB401 MPZ2012S221A (3 A rated).

**Proposed fix.** Extend the FB401.2 copper east or north by about 1 mm and add 2-4 more 0.6/0.3 vias to the L4 strap, aiming for at least 4 vias (0.9 A each at 3.5 A). There is room north of the island, next to the VIN_PROT anti-pad hole at x 210.15-211.15.

### power_thermal-3 [minor] BUCK1 U401 (221.3, 56). Bulk caps C412 at (213.05, 55) and C411 at (229.55, 55). PGND pads 9 and 11 at (222.75 / 219.85, 54.4). CBOOT C415 at (216.9, 57.0-58.3).

**Problem.** The HF input caps are good (see checked_ok), but three items fall short of 04_power 7.3 / 8.2 and LM61460 datasheet section 11.1:
(a) The 10 uF 1210 bulk input caps have their GND terminals pointing away from the IC. Their loop therefore closes through L2 instead of on the top layer next to PGND.
(b) Each PGND pad has 5 GND vias within 2 mm instead of the required 6 or more. The vias are 0.45/0.20 mm, smaller than the 0.3 mm drill the 7.3 numbers assume.
(c) CBOOT C415 sits at the end of a 0.3 mm, 7.71 mm SW/boot trace, 4.18 mm from SW pin 10 and 2.52 mm from CBOOT pin 14.

**Evidence.** Seen in rv_buck1.png.
(a) C412.2 / C411.2 GND pads are 6.95 mm from the PGND pads. They have 3 and 2 GND vias within 1 mm.
(b) pgnd.py, GND vias by edge distance from pad 9 / pad 11:
- within 2 mm: 0.40, 0.68, 1.06, 1.50, 1.94 mm;
- the 6th via: 2.19 mm;
- vias at (222.50, 53.40), (223.45, 53.55), (223.00 / 223.80 / 224.60, 52.80), mirrored for pad 11.
(c) C415.1 is on B1_SW and reaches it through the trace under the package. R411 is 0.73 mm from pin 13.

**Proposed fix.** (a) Rotate C411 and C412 so their GND terminals face the PGND copper, or move them alongside C413 and C414 on the same bars.
(b) Add one 0.45/0.20 GND via per side at about 1.5 mm from pads 9 and 11.
(c) Move C415 next to pins 13 and 14, keeping the SW connection under the device as the datasheet requires, to shorten the 7.7 mm boot loop.

### power_thermal-4 [minor] BUCK2 U402 (225.5, 87.5): pin 3 VIN_PROT, pin 4 GND, input caps C432 (100 nF 50 V) and C431 (10 uF).

**Problem.** VIN pin 3 reaches its input capacitors only through a 0.3 mm L1 track about 2.7 mm long. The bulk cap's GND pad is 5.7 mm from pin 4, and pin 4 has only one GND via within 2 mm. The TPS62933F datasheet (section 12.1) asks for the 0.1 uF as close as possible to VIN/GND, with wide VIN and GND copper and vias.

**Evidence.** Track segments (224.76, 87.75)-(223.825, 87.75)-(222.925, 89.275), all 0.30 mm on L1, are the only copper from pin 3 to C432.1, C431.1 and the L4 feed vias at (222.01, 89.2 / 90.1).
- C432: VIN pad 1.83 mm from pin 3, GND pad 0.77 mm from pin 4.
- C431: VIN 2.86 mm from pin 3, GND 5.73 mm from pin 4.
- Pin 4 GND vias: (225.32, 89.85) at 1.48 mm and (224.38, 90.6) at 2.2 mm.

Estimated loop impact: about 3 nH of extra loop inductance. With about 0.45 A peak inductor current switched in about 2 ns, that gives a spike of a few hundred mV at the SW edges.

**Proposed fix.** Put C432 (0402 or 0603) directly across pins 3 and 4, at the package end. Replace the 0.3 mm VIN track with a short pour of at least 1 mm. Add 2 GND vias at the pin 4 / C432.2 copper. Rotate C431 so its GND pad faces pin 4.

### power_thermal-5 [minor] Cell LDOs U1104 ... U1804 (WSON-6 2x2, e.g. U1104 at (65.5, 16.6)).

**Problem.** The L1 GND copper tied to each exposed pad is 18-39 mm2, against the 04_power 7.3 requirement of at least 50 mm2 plus 2 exposed-pad vias. Half the cells (cells 2, 3, 5, 6) have only about 18 mm2, because the LDO's GND island is fenced in by +3V3_Tn, VMID_C_Tn and PWR_EN copper.

**Evidence.** L1 GND piece of the exposed pad, within r = 5 mm / reachable through paths at least 0.5 mm wide:
- U1104: 38.7 / 38.3 mm2
- U1204: 18.1 / 17.8 mm2
- U1304: 37.4 / 17.8 mm2
- U1404: 38.8 / 38.4 mm2
- U1504: 18.1 / 17.9 mm2
- U1604: 18.0 / 17.8 mm2
- U1704: 38.7 / 38.3 mm2
- U1804: 38.8 / 38.4 mm2
Each exposed pad has 2 GND vias (0.45/0.20) plus 2 more within 1.5 mm. By comparison, U403 has 56.8 mm2 and U404 has 57.0 mm2.

Thermal impact, from the plate.py board temperature plus P x psiJB (TLV755 DRV: 64.8 K/W):
- typical, 0.185 W: Tj about 72 C at 35 C ambient;
- worst case, 0.29 W: Tj about 86 C.
Both are far below 125 C, so this is a rule deviation rather than a thermal risk.

**Proposed fix.** Either record it as an accepted deviation with the Tj estimate, or add 2 more GND vias in or next to the exposed pad. In cells 2, 3, 5 and 6, also open the GND island by pulling the PWR_EN / VMID_C copper back by about 0.5 mm.

### power_thermal-6 [minor] +5V5_PRE link on L4, from L402 output vias (223.93, 98.1 / 99.1) to FB402 at (37.4, 77.4) and TP406.

**Problem.** The link drop is not compensated: BUCK2's sense is a 0.3 mm L4 line 16.86 mm long, taken at the buck end. The drop therefore comes straight out of the RF LDO headroom. In the datasheet worst-case corner the headroom ends below the 0.3 V that S15 states.

**Evidence.** Measured on L4: 209.32 mm of 0.50 mm track plus 21.83 mm of 0.80 mm track, 4 vias, about 0.221 ohm at 20 C. That gives:
- 33 mV at 150 mA (38 mV at 60 C);
- 26.5 mV at 120 mA.
The integrator's 186.467 mm covers only part of the 0.5 mm run; my total includes the segments inside the blocks.

Worst-case headroom:
- Pre-regulator minimum: VFB 788 mV min * (1 + 58.41k / 10.1k) = 5.345 V.
- Subtract the 38 mV link and about 7.5 mV in FB402 (BLM18PG, 50 mOhm).
- Subtract the TLV76750 maximum output of 5.05 V.
- Result: about 0.25 V. Without the link it would be 0.29 V; typical is 0.48 V.
For comparison, the DS-767 typical dropout curve reads about 0.3 V at 100 mA when hot.

**Proposed fix.** Widen the 0.50 mm L4 run to at least 1.0 mm wherever the L4 corridor allows. That halves the drop to about 17 mV. Otherwise, use the R436 tuning provision of S23 (for example 12k to 13k raises the set point by about 80 mV). Record the link drop in the S15/S23 headroom budget.

### power_thermal-7 [minor] Surge path VIN_FUSED / VIN_RP copper (L1, x 204.3-207.3, y 44-72) beside the HUBB_P / HUBB_N pair (L1, x 200.2-200.7) and LEAFB_EN.

**Problem.** 04_power 8.9 says the surge path jack -> L403 -> F401 -> Q401 -> D401 -> ground must not run under or beside signal nets. Here the protected-input copper runs parallel to the leaf-B USB pair for about 28 mm, and LEAFB_EN passes 0.63 mm from VIN_RP.

**Evidence.** surge.py on L1:
- Minimum gap 1.92 mm from VIN_FUSED / VIN_RP to HUBB_P (2.40 mm to HUBB_N).
- HUBB_P runs 29.0 mm and HUBB_N 27.0 mm within 2.6 mm of the surge-path copper.
- Between them is a 1.73 mm GND strip (cut lines at y 50, 60, 70) with a row of stitching vias at x about 203.8 (rv_surge.png).
- LEAFB_EN: 0.63 mm from VIN_RP at TP402 on L1 for 3.4 mm, and 1.2 mm from VIN_FUSED on L4.
- L2 under all of it is solid GND.

**Proposed fix.** Either accept and document this as a deviation (GND guard strip plus solid L2), or pull the west edge of the VIN_FUSED / VIN_RP pours back by about 1 mm so there is at least 3 mm to the pair, and route LEAFB_EN away from the TP402 corner.

### power_thermal-8 [minor] Test pads: power zone TP401-TP412 and cells 1-8.

**Problem.** Two gaps against the 04_power 8.10 list:
(a) +3V3_T1 ... +3V3_T8 have no test pad at all. They are absent from the netlist, and no ruling drops them.
(b) Several pads have no GND pad within 10 mm, which the rule requires for each test point.

**Evidence.** tpaudit.py, distance from each pad to the nearest GND test pad:
- TP402 VIN_RP: 12.6 mm
- TP403 VIN_PROT: 13.5 mm
- TP404 VMID: 12.5 mm
- TP405 VMID_PG: 10.5 mm
- TP409 B1_SW: 20.9 mm
The nearest GND mounting holes are more than 28 mm away.

These pass: TP401 (9.2 mm), TP406 / TP407 (5.1 mm), TP408 (7.4 mm).

Present: VIN_JACK, VIN_RP, VIN_PROT, VMID, VMID_PG, +5V5_PRE, +5V_RF, +3V3, B1_SW, GND x 7 (TP410 / 411 / 412 / 421-424). B2_SW has none, which the rule does not require.

**Proposed fix.** (a) Add a 1.5 mm test point on each +3V3_Tn at the cell LDO output. This needs a schematic change; the cell copy carries it to all 8 cells.
(b) Add two 1.5 mm GND pads:
- one at about (219, 62), within 7 mm of TP403, TP405 and TP409;
- one between TP402 and TP404, for example at about (215, 40).

### power_thermal-9 [minor] Cell crystals Y1401 (177.8, 29.4) and Y1501 (182.2, 75.6), next to the power zone and the leaf hubs. Spec: P6 free-air 35 C statement, T3 crystal rated +70 C.

**Problem.** P6 (free air up to 35 C ambient) is not contradicted at typical load. But the hottest crystals, in cells 4 and 5, keep only 9 K of margin at typical dissipation and about 2 K at all-maximum dissipation, which is smaller than the model's uncertainty.

**Evidence.** plate.py is a 2-D plate model:
- k*t taken from the real copper of all 4 layers (mean 0.0385 W/K);
- uniform h on both faces, insulated edges;
- sources from 04_power 7.1 placed on the footprints.

Results:
- h = 23 W/m2K (free air, horizontal), 12.0 W: mean rise 20.7 K. Y1401 61.1 C at 35 C ambient, Y1501 60.0 C, hottest board spot 64.6 C (cell 3 R860).
- h = 20: Y1401 64.5 C.
- Cell dissipation x 1.36 (all-maximum, 15.2 W): Y1401 68.0 C, Y1501 66.8 C.

Other parts at 35 C ambient, typical / all-maximum, are all within ratings:
- L403: 54-58 C (rated 85 C);
- leaf hubs U302 / U303: 64-71 C board (USB2514BI rated 85 C ambient);
- U401: about 62 C board.

**Proposed fix.** Nothing to change in the layout. Keep the P6 PROTO-GATE thermal soak, and put a thermocouple on Y1401 and Y1501 at 35 C ambient with all eight cells streaming. If the crystal goes above about 65 C, lower the free-air statement to 30 C or require the fan.

### Checked and found in order

- DRC, my own run: 0 errors; 57 warnings (47 silk_overlap, 10 lib_footprint_mismatch); 0 unconnected; 0 schematic parity. Identical with --all-track-errors.
- Input-path copper against 3.5 A (IPC-2221, I = k*dT^0.44*A^0.725, k = 0.048 external / 0.024 internal, A in mil2):
- J401.1 joins VIN_JACK through 2 x 0.6 mm thermal spokes on L1 only. They are about 0.3 mm long: 0.12 mOhm, so about 1.5 mW at 3.5 A. Adequate.
- VIN_CM bottleneck 3.475 mm: 3.1 K rise.
- VIN_FUSED: 9.1 mm (L1 85 mm2 + L4 75 mm2, 8 vias).
- VIN_RP strip 2.995 mm: 3.9 K rise.
- L4 VIN_PROT strap neck 2.497 mm: 5.3 K rise.
- BUCK2 and fan branches: 0.8 mm L4 tracks, about 0.1-0.2 A each.
- The L403.3 GND return lands on the 2861 mm2 L1 GND pour (270 vias) as well as its own 2 vias, so it is not a bottleneck.
- BUCK1 hot loop (LM61460 datasheet 11.1, 04_power 8.2):
- C413 / C414 100 nF 0603 sit on the VIN bars: 0.725 mm to the VIN pins, 0.76 mm to PGND, same layer, no via in the loop, 4 GND vias within 1 mm of their GND pads.
- VIN strap on L4, notched so the PGND via rows reach L4 GND.
- BUCK1 switch node and bootstrap:
- B1_SW: 25.44 mm2, L1 only, no vias.
- L2 under it is 100 % GND (25.44 / 25.44 mm2). L3 VMID and 3.3 mm2 of L4 VIN_PROT also lie under it but are shielded by the solid L2, a literal deviation from rule 8.3 only.
- The boot/SW trace runs under the package between pins 12 and 13, as the datasheet asks.
- R411 is 0.73 mm from pin 13.
- BUCK1 control and output:
- RT R413: 0.62 mm from its pin.
- VCC C416: 1.74 mm away, with a GND via 0.53 mm from it.
- FB divider R416 / R417: about 3 mm from FB pin 4, on a 0.2 mm trace 5.73 mm long.
- VMID sense: starts at the via block (239.25, 40.45), downstream of the output caps; 39 mm long, at least 3.61 mm from SW copper.
- L401.2 VMID L1 copper: 109.6 mm2 (rule: at least 100).
- Every switch node and power inductor meets 04_power 8.1:
  - B1_SW: 92 mm to RF_STAR; 33.2 / 33.5 / 28.5 mm to tuner RF input / crystal / IF pair.
  - B2_SW: 109.6 mm to RF_STAR; 48.4 / 42.5 / 37.1 mm.
  - L401: 96.3 mm; 36.3 / 37.8 / 35.1 mm.
  - L402: 110.3 mm; 49.5 / 43.2 / 37.2 mm.
  - Rule: at least 60 mm to the RF front end and 25 mm to the others.
- BUCK2 switch node, bootstrap and feedback:
- B2_SW: one 13.04 mm2 L1 pour, solid L2 GND under it.
- Boot: R435 / C433 at pins 6 / 5.
- FB: R434 / R436 / R433 / C435 next to pin 8. Sense line on L4 at 0.3 mm, starting at the output.
- VMID path:
- L1 output pour bottleneck 3.247 mm: 5.6 A at 10 K, about 2.5 K at 3.07 A.
- 8 power vias (0.6/0.3) at the via block: 0.38 A each.
- L3 in 3 pieces: north row 4741 mm2, south row 4741 mm2, power zone 2312 mm2. Cell-row cross-section at least 22.2 mm (median about 30 mm); power piece at least 57.9 mm.
- L4 ties: A minimum 2.32 mm at x 204.8 (median 3.0), B minimum 2.02 mm at x 198.7 (median 3.4). This confirms the integrator's 2.02 mm. About 0.8 K at 1.32 A per tie.
- Tie vias: 6 + 10 (tie A) and 6 + 8 (tie B).
- No L1 or L4 track crosses the L2 slots these via clusters leave (largest 9.2 mm2).
- VMID DC drop (3-layer raster solve, h = 0.2 mm, residual 1.4e-10, 330 mA per cell, 430 mA hub):
- Sense line: 5.6 mV below L401.2.
- Per cell, below the sense point: T1 15.5, T2 14.8, T3 13.5, T4 12.0, T5 13.5, T6 15.5, T7 16.8, T8 17.5 mV.
- Hub: 7.0 mV.
- Worst case is about 20 mV at 60 C, inside the 30 mV trunk allowance.
- +3V3 distribution:
- One L3 piece of 4781 mm2 feeds root, strip A and strip B, so both strips really are fed.
- Entry: a 0.6 mm L1 track from U404.1 to 2 vias at (203.3, 39.55 / 40.45), 0.22 A each.
- Necks: corridor minimum 2.42 mm at y 34.0; strip B minimum 1.77 mm over the hub-B island (x 137, about 17.5 mm long); erosion neck 1.518 mm, confirming the integrator's 1.52 mm.
- DC solve at 435 mA: root 3.3 mV, leaf A 4.2 mV, leaf B 7.1 mV.
- +5V5_PRE neighbours and coupling: on L4, PWR_EN_6 is 0.225 mm away for 11.5 mm, PWR_EN_7 0.675 mm for 28.6 mm, LEAFB_EN 0.425 mm and PWR_EN_5 0.525 mm. L4 GND covers 88 % of the band beside the track; L3 above it is VMID (80 %). The EN inputs have 1 nF each, so the coupling is negligible.
- Exposed pads of U403 and U404: 56.8 / 57.0 mm2 of L1 GND, 2 exposed-pad vias each (rule: at least 50 mm2).
- Ground (04_power 8.5 / 8.6):
- L2 (In1.Cu) is one GND piece of 24386 mm2 over the whole board, plus the 4 deliberate J1 leg islands, with zero tracks.
- Holes in it are only via anti-pads, THT pins and the S1 / S18 antenna cut-outs (RF_ANT is the only track over those).
- GND_JACK is an 85.5 mm2 L1 island (plus J401 barrel rings) that meets GND only through L403.
- The converters return through PGND vias straight into the shared L2.
- No USB, RF, IF or crystal net crosses the converter corner. The nearest is HUBB_P, 11.7 mm from B1_SW.
- Creepage of the 20 V nets (VIN_JACK, VIN_CM, VIN_FUSED, VIN_RP, VIN_PROT, FAN_V): the minimum gap to any other net is 0.200 mm on L1, L2, L3 and L4. IPC-2221B Table 6-1 for 16-30 V asks for 0.05 mm internal (B1), 0.10 mm external uncoated (B2) and 0.05 mm external with solder mask (B4). The smallest gaps are package-pitch gaps at U402 pins 2-4 and U401 pins 8 / 10.
- Fuse and TVS placement:
- Order J401 -> L403 -> F401 -> Q401 -> D401 / C403 -> FB401, as 04_power 8.9 places them.
- D401 is 35 mm in a straight line from J401.1.
- D401 GND pad: 4 vias within 1.5 mm, 9 within 3 mm. C403 GND pad: 2 vias.
- Thermal per zone (plate.py, h = 23 W/m2K free air, 12.0 W): mean rise 20.7 K; hottest spot 29.6 K (cell 3 R860); U401 26.6 K; U404 25.8 K; root hub 24.7 K; leaf hubs 29 K; L403 19.4 K. At 35 C ambient every part is inside its rating; see the crystal finding for the margin.
- Test pads present: VIN_JACK, VIN_RP, VIN_PROT, VMID, VMID_PG, +5V5_PRE, +5V_RF, +3V3, B1_SW, 7 GND pads (including the RH-5019 loops), and the S17 pads on VBUS_UP, VBUS_OK, HUB_RST_N, LEAFA_EN, LEAFB_EN and PWR_EN_1 / 4 / 5 / 8.

### Not checked

- The real temperature rise of the J401 spokes and the FB401 vias. I used the IPC-2221 formula only, with no FEM. JLC barrel plating of 20 um is assumed, not measured.
- AC and EMI behaviour: hot-loop inductance, SW ringing amplitude, and conducted or radiated emissions at 474 MHz. 04_power 8.1 calls the 67 dB isolation a measurement item.
- The thermal model's limits: 2-D, uniform h, no enclosure, no local component-to-air convection. Dissipations come from the 04_power 7.1 estimates. LDO and hub junction temperatures come from psiJB and the 04_power +22 K figure, not from simulation.
- The jack contact current rating, the F401 I2t, the D401 surge energy and the transient clamp voltage at 32 V on the converters.
- VMID and +3V3 transient dips when four cells or a leaf hub switch on together (an S22 PROTO-GATE item). Only DC drops were solved.
- Whether the 3-5 mm decoupling distances actually cost R860 or RTL2832U RF/ADC performance (ESL effect); I measured geometry only.
- DC drops of the cell-internal rails (+1V2_Tn, +3V3_TUN, ADC rails) downstream of the cell beads.
- Exposed-pad paste and voiding for the WSON / VQFN-HR parts, and solder-mask openings for the 7.2 (3) metal-case coupling option.
