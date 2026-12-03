# OctoTuner board layout: integration (240 x 105 mm, 4 layers, JLC04161H-7628)

Status: **integrated and DRC clean; phase 3d integrated (section "Phase 3d" below: rulings V1-V23 and every
review finding, with what is still open).** 8 x RTL2832U + R860 cells, the rf front end and spine, the USB root
and both leaf hubs, and the power zone are composed on one board. Every part is placed, every net is
complete, and parity with the frozen schematic (S27) is clean. All numbers below come from the final build.
That build ran without the router cache, and its geometry matched the cached iteration runs exactly.

Sources:
- `design/pcb/layout.py` is the integrator. It holds the build order, the L3 island cut-outs, the VMID
  ties, the +5V5_PRE link, the ground loops, the silkscreen, the pin-1 dots, edge-silk clipping and the
  board stitching.
- `design/pcb/octopcb/floorplan.py` holds the outline, holes, fiducials with their clear areas, and the
  L2 / L3 / L4 / L1 planes.
- The five block modules in `design/pcb/blocks/` each have their own report in this folder: cell.md,
  rf.md, usb.md, usb_leaves.md and power.md.

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build layout fill drc stats render      # about 9 min (layout 245 s, fill 27 s)
```

Outputs:
- `kicad/octotuner.kicad_pcb` (filled)
- `kicad/out/octotuner_pcb_drc.json`
- `kicad/out/octotuner_pcb_stats.{txt,json}`
- `kicad/octotuner.layout.json`, which holds the integrator report under `layout_result.integrate`
- `kicad/out/render/`, with the whole board plus 24 zooms (`layout.ZOOMS`; 9 added in phase 3d)

## Phase 3d (integration of the phase 3d blocks)

This section is current. Where a number in sections 1-13 below differs from it, this section wins. Sections
1, 3, 8 and 10 point here; the +5V5_PRE row of section 4, rows I4 and I5 of section 12 and item 6 of section
13 were rewritten for phase 3d.

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build layout fill drc stats render      # without OCTOPCB_ROUTER_CACHE; 686 s (layout 290.6, fill 29.9, render 336.9 s)
```

### P3d.1 Result of the final run

| Check | Result |
|---|---|
| kicad-cli DRC, project rules, schematic parity | **0 errors, 0 unconnected items, 0 parity differences**, RESULT PASS |
| Warnings | **68** = 58 `silk_overlap` + 10 `lib_footprint_mismatch` (justified below) |
| Region check / net check | PASS / PASS |
| `build stats` | **PROBLEMS none** |
| Footprints | **971 of 971 placed, 0 parked**: the V10 pads TP1101-TP1801 (cell), TP413 and TP414 (power) are in |
| Track segments / vias | 5346 / **3298** vias: 2989 x 0.45/0.20, 309 x 0.60/0.30; by class Default 2887, Power 403, USB90 8 |
| V1 (stats) | 965 parts checked, 0 closer than 3.0 mm to y = 0 / 105; closest R397 3.335 mm. H401-H406 exempt (see P3d.4, ruling question) |
| V2 (stats) | HUBA 1.039 mm, HUBB 1.040 mm from the L2 plane edge; USB_CONN 1.501; T1-T8 8.72-9.20 mm |
| V3 (stats) | 3132 vias checked, 166 EP_VIAS exempt, **0 below 0.10 mm**; smallest web 0.104 mm (GND via (204.65, 42.75) to C453.2) |
| V4 (stats + `v4ring`) | Every twist via has a GND via at 0.75-0.864 mm; L3 islands HUBA 5, HUBB 7 GND vias; L4 ring 0.5 mm round each twist's L4 pieces: **228 / 228 points in the main L4 GND piece for HUBA and for HUBB, on all four sides** (N 40, E 62, S 44, W 82) |
| V11 (stats) | 2044 strokes, all >= 0.15 mm |
| Ports | 96 published ports checked on the poured board: every track end meets its partner on the same layer, plane ports in their fills; **96 OK, 0 bad**. +5V5_PRE has no width step at either port now |
| Deliverable vs iteration | The board built without the router cache has the same 9615 tracks, vias and footprints as the cached iteration build (same SHA-1 over the sorted item list); the stats files are identical |
| Cell identity | Cells 2-8 equal cell 1 (1033 items: 498 tracks/arcs, 181 vias, 267 pads, 87 footprints) apart from board-level vias and the +5V5_PRE dips (P3d.6) |

**Warning classes, justified.**
- **58 x `silk_overlap`.** All are library outlines of neighbouring 0402 / 0603 parts (no text, no pad):
  4 per cell (32), 18 in the leaf groups, 5 in the root, 3 in the power zone. V11 accepts the class
  (the 0.15 mm widening brings neighbouring outlines 0.03 mm closer). Silk-to-pad and `silk_over_copper`
  are clean.
- **10 x `lib_footprint_mismatch`.** The integrator's deliberate library-graphics edits (I9, I10): the
  U1x02 pin-1 dot (8) and the edge-clipped silk of J1 and J401 (2). Pads and courtyards are untouched;
  V11 accepts the class.
- The 8 `silk_over_copper` warnings of the first phase 3d build (the 'Tk' LED label on D1k02 pad 2 after the
  cell moved the LED 0.7 mm east) are gone: `LED_NUM` moved to cell-local (38.0, 4.6).

### P3d.2 Rulings V1-V23 at board level

| Ruling | Status | Board evidence |
|---|---|---|
| V1 long-edge band | **closed** (H401-H406 exemption is a ruling question, P3d.4) | stats V1: 0 parts closer than 3.0 mm; closest R397 3.335 mm |
| V2 HS pairs near the edge | **closed** | HUBA 1.039 / HUBB 1.040 mm from the L2 edge; L1 GND strips stitched: 25 vias at y 0.73 (x 133.89-200.90) and 20 at y 104.27 (x 146.80-199.00), largest pitch **3.0 mm** |
| V3 no via in pad | **closed** | 0 of 3132 below 0.10 mm (smallest 0.104) |
| V4 twist return path | **closed** | GND via 0.75-0.864 mm from each twist via; islands 5 / 7 GND vias; L4 GND continuous round both twists (228 / 228 each, one piece) |
| V5 S26 cut-out stitching | **closed** (rf block) | `rf_check.py` on the board: 33 ring vias, largest gap **2.30 mm** (limit 2.5), PASS |
| V6 star island in the match model | **closed** (rf block) | RF_STAR on the board 12.6 mm2 (stats zone fill), RF_LINK50 90.419 mm, the length the match was run with (rf.md: 9.80 / 8.33 dB). L9 stays 13 nH |
| V7 cell ring via | **closed** (cell) | ring via at cell-local (15.0, 1.25) in all 8 cells (cell identity) |
| V8 spec 03 deviations | **closed, accepted** | T1/T2 0.94 mm on the lane, T7/T8 0.91 mm except 1.7 mm at 0.60 mm (V22); HUBB 147.72 mm |
| V9 body ring | **closed** (cell, power); U301-C315 0.80 mm accepted (V22) | cell 1.050 / 1.079 / 1.050 mm; U404 1.000, U401 1.000 |
| V10 test pads | **closed** | all 10 placed and connected (0 unconnected); TP410 2.30, TP412 2.51 mm from tall parts; power pads have GND <= 9.70 mm; cells per V21 |
| V11 silk strokes | **closed** | 2044 strokes >= 0.15 mm; warning classes above |
| V12 stencil | **open, phase 4** (by the ruling) | the board has 52 DNP footprints with 152 F.Paste pads; the phase 4 paste plot must drop them |
| V13 decoupling at the pin | **closed with V20** | cell pins 2 / 47 / 34 closed, root pin 36 0.54 mm, leaf pin 29 0.49 / pin 36 0.74 mm; the rest waived by V20 |
| V14 power stages | **closed** (power) | power.md 12 |
| V15 cell LDO exposed pad | **partly closed**: EP vias in all 8 cells; GND island opened in cells 2, 3, 5; **cell 6 not** | P3d.3 |
| V16 +5V5_PRE link | **closed** | **1.00 mm on L4 over the whole run, 217.50 mm; 110 mOhm; 16.5 mV at 150 mA (20 C), 19.1 mV (60 C)**; headroom P3d.3 |
| V17 LEAFB_EN clearance | **closed** (with V23) | LEAFB_EN to VIN_RP **1.505 mm** (L1, (203.34, 46.20) to the pour at x 204.85), to VIN_FUSED 1.600 mm (L4), all other layers > 10 mm |
| V18 thermal | no layout action (first-article gate on Y1401 / Y1501) | - |
| V19 stitching | **partly closed**: every border, cell edge and open area within the limit; one non-connector edge gap left | P3d.5 |
| V20 decoupling waivers | no layout action | values unchanged on the board |
| V21 cell test-pad ground | no layout action | ring strip 1.25 mm from every TP1k01 |
| V22 accepted as measured | **holds on the board** | T7/T8 0.60 mm for 1.7 mm at the PWR_EN_6 port via; C315 0.80 mm |
| V23 VIN_RP pull-back | **closed** (power) | VIN_RP L1 fill north of y 48.5 starts at x 204.85; V17 1.505 mm |

### P3d.3 Integrator work items

**V16, +5V5_PRE (power_thermal-6).** One 1.00 mm L4 line from L402's two output vias (223.925, 98.1 / 99.1)
to FB402's via (37.4, 77.4):

| Part | Route | Length at 1.00 mm |
|---|---|---|
| power block | output vias -> (222.225, 103.0) -> port (206, 103) | 21.829 mm (`PRE_W`, power engineer) |
| integrator (`layout.p5v5_path`) | (206, 103) -> north at x 205.5 to y 91.0 -> west across the corridor at **y 91.00** (north of LEAFB_EN's hop via (203.45, 92.35)) -> 45 degrees to **y 91.80** under the bottom cells' ring band -> two 0.9 mm dips to y 90.90 past the PWR_EN_5 / PWR_EN_6 port vias (177, 92) / (137, 92) -> west to the rf port | **181.386 mm** |
| rf block | port **(38, 91.44)** on the TP406 tap via -> north at x 38 -> FB402's via | 14.289 mm |
| total on L4 | | **217.504 mm, 0 narrower pieces** |

The only current-carrying copper narrower than 1.0 mm is FB402's L1 stub, 1.212 mm at 0.50 mm into the 0603
land (1.2 mOhm). The TP406 stub (0.5 mm, 2.44 mm) and the 0.3 mm sense line carry no load current.

Resistance (0.4914 mOhm per mm of 1 mm, 35 um copper at 20 C; barrel 1.37 mOhm for a 0.30 mm drill, 20 um
plating, 1.6 mm): 217.504 x 0.4914 = 106.9 mOhm + stub 1.2 + vias 2.1 (two output vias in parallel, one at
FB402) = **110.1 mOhm at 20 C, 127.4 mOhm at 60 C**.
Upper bound from the deliverable board (`v16drop.py`: every piece of the net 0.5 mm or wider in series,
3.652 mm at 0.5 mm including the TP406 stub, and all six vias of the net in series, sense branch included):
119.9 mOhm, **18.0 mV at 150 mA (20 C), 20.8 mV (60 C)**; the budget below would still be 0.259 V.

| Load | 20 C | 60 C | Phase 3c (0.50 / 0.80 mm, 0.221 Ohm) |
|---|---|---|---|
| 150 mA (V16) | **16.5 mV** | **19.1 mV** | 33 / 38 mV |
| 120 mA (U403 maximum, power.md) | 13.2 mV | 15.3 mV | 26.5 mV |

S15 / S23 headroom budget (V16 formula, worst corner with the link at 60 C, 150 mA, FB402 at its 100 mOhm
maximum): 5.345 V - 0.019 - 0.015 - 5.050 = **0.261 V >= 0.25 V**. Typical: 5.520 - 0.017 - 0.008 - 5.000 =
**0.496 V** (>= 0.48 V). power.md section 6 states its headroom without the link (120 mA, -40..150 C
reference: 0.306 V against the 5.00 V output, 0.256 V against an LDO at +1 %); with the link at 120 mA and
60 C (15.3 mV) these become **0.291 V and 0.241 V**. S15's ">= 0.3 V against 5.00 V" is therefore 9 mV short
in that reference corner (met at 0..85 C: 0.318 V); the +1 % corner stays power.md's PROTO-GATE item, and
R436 stays the tuning part (S23 / S28). Phase 3c's link took 31 mV (60 C, 120 mA) of the same budget.

To make room for the 1.0 mm line: the leaf B PWR_EN_5..7 L4 runs moved south (`Y_EN` 93.2 / 92.75 / 92.75)
and PWR_EN_7's up-via now sits at the end of its lane; the rf port moved onto the TP406 tap (8.6 mm of line
south of the tap removed).

**V15, cell LDO GND island (power_thermal-5).** L1 GND piece holding U1k04's exposed pad, area within 5 mm
of the pad centre, and the same after an opening of 0.25 mm (paths >= 0.5 mm wide only):

| LDO | Phase 3c (review) | Now | Now, >= 0.5 mm paths | What opened it |
|---|---|---|---|---|
| U1104 (65.5, 16.6) | about 38 | 41.1 | 40.8 | PWR_EN_1 via on the port |
| U1204 (105.5, 16.6) | 18.1 | **40.6** | **40.3** | T1 / T2 lanes 0.6 mm north (`Y_T1W, Y_T2W` 9.4 / 11.06), PWR_EN_2 via on the port |
| U1304 (145.5, 16.6) | 37.4 / 17.8 | **39.7** | **39.4** | PWR_EN_3 via on the port, its L1 approach shortened |
| U1404 (185.5, 16.6) | about 38 | 41.1 | 40.8 | PWR_EN_4 at y 8.0 to TP384, via + 2 mm L4 to a via on the port (was L1 down to the port) |
| U1504 (174.5, 88.4) | 18.1 | **40.1** | **39.8** | PWR_EN_5 via on the port, T5 lane 0.1 mm south (`Y_T5` 93.8) |
| U1604 (134.5, 88.4) | 18.1 | **20.6** | **20.3** | **not opened** |
| U1704 (94.5, 88.4) | about 38 | 41.0 | 40.6 | - |
| U1804 (54.5, 88.4) | about 38 | 41.0 | 40.7 | - |

Why cell 6 stays closed: the island joins the rest of the L1 ground only round the outer end of the cell's own
PWR_EN line, at the cell edge (137, 92). There, T7 passes the PWR_EN_6 port via at 0.505 mm (Y_T7 93.11), T7
is already at the V22-accepted 0.60 mm from T8 (94.47), and T8 cannot move south (hub B's lands end at y
94.95). The pour stops 0.40 mm from T7 at y 92.33, so the channel south of the line's end cap (92.25) is at
most 0.08 mm. Opening it needs a re-arranged hub B escape (T7 / T8) or a moved cell port, both outside this
phase. The V15 waiver (Tj <= 86 C worst case) covers it: cell 6's island has the same EP vias and 2 GND vias
into L2 as the other cells.

**V4 (FIXLIST 5, HUBB L4 pour).** After the leaves moved LEAFB_EN off the twist, the L4 GND fill flows round
both twists: 228 / 228 ring points (0.5 mm round the L4 pieces) in the main L4 GND piece for HUBA and for
HUBB, full on all four sides. The L4 GND fill has 6 pieces: the main one (22693 mm2) and 16.4, 5.3, 0.4, 0.2,
0.2 mm2 fragments on GND vias inside the power pours.

**V17 / V23.** Measured per layer from LEAFB_EN to VIN_RP / VIN_FUSED copper: L1 1.505 mm (VIN_RP, the hop
at (203.34, 46.20)), L4 1.600 mm (VIN_FUSED at y 63.37), L2 / L3 15.48 mm, L1 to VIN_FUSED 10.91 mm.
`power_check.py` on the board, section 15 (LEAFB_EN from the usb constants): VIN_RP L1 1.505 mm, VIN_FUSED L1 10.913 / L4 1.600 mm, westmost VIN_RP fill north of y 48.5 at x 204.850: all ok. Section 16: 217.50 mm at 1.0 mm, 106.9 mOhm (tracks only), 16.03 mV at 150 mA.

### P3d.4 Block reports' and FIXLIST section 5 items

| Source | Item | Result |
|---|---|---|
| cell | V15 pull-back | P3d.3 (cells 2, 3, 5 open; 6 not) |
| cell | V10 GND within 10 mm | settled by V21 |
| cell | re-integrate the moved parts (C1146, C1143, C1145, C1144, TP1k01, D1k02, R1k19, C1k05, C1k09, C1k36, R1k17, C1k33); no conflict at the LDO and the PWR_EN port (23, 0) | DRC 0 errors on the board; the only conflict was the 'Tk' LED label on D1k02 pad 2 (8 x `silk_over_copper`), fixed by moving `LED_NUM`. The PWR_EN port point and the cell's L1 track are unchanged; the leaf vias land on the port |
| rf | rebuild | done; RF_LINK50 90.419 mm, branches 61.703 / 22.762 mm, RF75 371.171 mm, RF50 99.175 mm, all L1, no via |
| rf | L9 15 nH gives 10.48 against 9.80 dB | for the reviewer; V6 keeps 13 nH, 15 nH is the first tuning step |
| rf | 4 of 1000 tolerance runs below 7 dB in band III | for the reviewer (S24 first-article gate) |
| rf | L1 GND pour 0.370 mm from one corner of L8.2 | a land corner, not a track: the 0.40 mm rule is for RF tracks and DRC is clean; the V6 model already uses 0.370 mm |
| usb | V17 VIN_RP pull-back | done by power (V23); 1.505 mm on the board |
| usb | L3 zones moved | `island_gaps` cuts them: +3V3 / HUB1 0.500, +3V3 / HUB2 0.500, HUB1 / GND 0.500 mm. The +3V3 plane is one piece; its narrowest neck is now **1.325 mm** (was 1.52) where the PWR_EN_3 / PWR_EN_6 port-via anti-pads meet the strip edge beside the rail islands (x 143 top, x 137 bottom); about 0.15 A of leaf current crosses each |
| usb | hub-link lengths | HUBA **106.083 mm**, HUBB **147.719 mm** (stats), skew 0 |
| usb | PWR_EN_6 port | V22, unchanged |
| power | V16 widening | P3d.3 |
| power | parked TP413 / TP414 copies | gone: 971 / 971 placed, 0 unconnected |
| power | V23 against the LEAFB_EN constants | `power_check.py` section 15 on the board: 1.505 mm (VIN_RP, L1), 1.600 mm (VIN_FUSED, L4), VIN_RP fill westmost x 204.850: ok |
| FIXLIST 5 | V4 HUBB L4 pour | closed (P3d.3) |
| FIXLIST 5 | V2 / V19 L1 GND strip stitching | 25 + 20 vias at <= 3.0 mm pitch (the leaves placed them); the integrator's stitching adds the rest (P3d.5) |
| FIXLIST 5 | V15 | P3d.3 |
| FIXLIST 5 | V16 and the S15 / S23 budget | P3d.3 |
| FIXLIST 5 | dfm_assembly-3 / V12 stencil | phase 4 plot step (52 DNP parts, 152 paste pads on this board) |
| FIXLIST 5 | V1 exemption of H401-H406 | **open ruling question**: the stats check exempts them; they are plated GND M3 holes with 6 mm pads, centres 4.0 / 4.5 mm from the long edges, so pads and holes reach 1.0-1.5 mm from the edge. They carry no assembled part, but the JLC rail and its mouse bites will sit next to them. Confirm or overrule |
| FIXLIST 5 | DRC unconnected from the parked pads | gone (0 unconnected) |
| (observed) | `power_check.py` section 14 run on the whole board applies "a GND pad within 10 mm" to every test pad on it | The power pads pass. The cell pads TP1k01 fail it and are covered by V21. **The usb pads TP301-TP305 (11.7-21.0 mm to TP411) and TP381 / TP385 / TP388 (14.7-32.2 mm) have no GND pad within 10 mm and no ruling covers them**; a GND pad would be a schematic change (frozen). For the architect |
| (observed) | `rf_check.py` run on the whole board reports the branch ends "WRONG" | Expected on the board: the branches continue into the cells to C1k01, so their free ends are no longer at the ports. The ports check (96 OK) covers the joins; lengths 61.703 / 22.762 mm as standalone |

### P3d.5 Stitching (V19)

Integrator stitching vias now: edge 185, zone borders 67, **port gaps 8, fixed sites 4 (new)**, open-area grid
231 (each grid point now tries 16 offsets up to 1 mm when the point itself is refused). Measured with every
GND via and plated GND hole (a hole counts when its barrel reaches the band):

| Where | Limit | Largest gap now | Was |
|---|---|---|---|
| zone borders (x 40, x 200, x 204, y 34, the corridor) | 5 mm | **4.47 mm** | 7.6 mm at TIE_B (x 204, y 82.2-89.8) |
| cell edges (y 13, 46, 59, 92 and x 40-200) | 5 mm | **5.00 mm** | 7.5 mm at the bottom cells' ports (x 55-62.5, 95-102.5, 135-142.5) |
| open areas (L1 pour outside the cells, eroded 1 mm) | 3.54 mm to the nearest via (a 5 mm grid) | **3.39 mm** (median 1.12, p95 2.16) | 4.39 mm at (208, 88), 8 places over 3.54 |
| board edges, band 3 mm | 5 mm | see below | corners 5.5, x 240 y 7.5-15 7.5, y 105 12.5 and 7.5 |

Fixes:
- **Port gaps**: one GND via per cell at cell-local (21.0, 1.25) (`PORT_GAP`), on the ring row between the
  cell's USB pair and its PWR_EN port; 0.40 mm from the pair's P line (GND is exempt from the USB90 0.5 mm
  rule), 0.33 mm from the +5V5_PRE lane in the bottom row. All 8 cells get it, so they stay alike.
- **TIE_B**: (204.2, 83.7) and (204.4, 88.35) beside the VMID band (largest gap 4.65 mm across it).
- **y = 105**: (116.25, 102.1) west of H406 and (139.25, 103.2) under hub B's south band.
- **x = 240, y 7.5-15**: the 'USB' text moved 0.5 mm west (x 236.0), so the edge walk places its vias at
  x 239.1, y 10.0 / 12.5.
- The corners and H405 / H406 were a measuring artefact: the plated barrels of the M3 holes (centre 4.0-4.5
  mm from the edge) sit inside the band and now count.

**Gaps over 5 mm that remain (all on the board edge):**

| Edge | Gap | Cause |
|---|---|---|
| x = 0, y 48.69-56.31 | 7.62 mm | J1 (F-connector) footprint; its GND barrels are the stitch points |
| x = 240, y 16.68-25.32 | 8.65 mm | J301 (USB-C) footprint |
| x = 240, y 72.5-83.5 | 11.0 mm | J401 (barrel jack) footprint |
| x = 240, y 35.0-42.5 | **7.5 mm** | **not a connector**: the power block's VMID output via block (8 x 0.60 / 0.30 at x 238.35 / 239.25, y 37.45-40.45, in the L1 VMID pour that reaches x 239.7) and the VMID Kelvin sense line on L1 at x 239.35. C424 / C429 VMID lands end at x 237.5, so the block cannot move west without re-arranging the bank. Left for the power owner; a GND via here would need the via block and sense start 1.2 mm further west |

### P3d.6 Cell identity (inverse transform)

Cell 1: 1033 items (498 tracks / arcs, 181 vias, 267 pads, 87 footprints). Every pad, footprint, track and
cell via of cells 2-8 equals cell 1. The differences are board items only:

| Cell | Difference against cell 1 |
|---|---|
| 1-8 | the new `PORT_GAP` via is in every cell (no difference) |
| 2, 3 | no corner stitching via at local (0, 0) |
| 4 | + tie A's 10 VMID vias; + 2 stitching vias (local (39.7, 0), (40, 33)); - corner via |
| 5 | + tie B's 8 VMID vias; + the three +5V5_PRE dip segments (L4); + 1 stitching via; - corner via |
| 6 | + the three +5V5_PRE dip segments (L4); - corner via |
| 7, 8 | no PWR_EN port via (leaf B enters these ports on L1 from a via in the strip); - corner via |

Cells 1-6 carry the leaf's PWR_EN via on the port at local (23, 0) (phase 3d moved 1-5 there).

### P3d.7 Integrator changes in phase 3d (every block change recorded)

| File | Change | Why |
|---|---|---|
| `layout.py` | `P5_W` 0.50 -> **1.00**; new `p5v5_path()`: lane y 91.45 -> **91.80**, corridor crossing at y 91.00, two dips to y 90.90 at x 177 and 137, end at the rf port (38, 91.44) (was south at x 48 to (38, 100)); report adds `r_mohm_20c` | V16 |
| `layout.py` | stitching: `PORT_GAP` (8 vias), `STITCH_EXTRA` (4 sites), `GRID_ALT` offsets for refused grid points; report keys `port`, `extra` | V19 |
| `layout.py` | `USB_TEXT` x 236.5 -> 236.0; `LED_NUM` (37.9, 3.5) -> (38.0, 4.6) | V19 edge vias; 8 x `silk_over_copper` |
| `layout.py` | `ZOOMS`: 9 phase 3d zooms (p5v5_east, p5v5_west, dip5, dip6, ldo2, ldo3, pwr_en4, tie_b_stitch, edge_h406) | renders |
| `blocks/rf.py` | `PRE_PORT` (38, 100) -> **(38, 91.44)** (the TP406 tap via); `PRE_W` 0.50 -> **1.00** for the L4 run to FB402's via; the line ends at the tap | V16 (**port moved**) |
| `blocks/usb_leaves_a.py` | `Y_T1W, Y_T2W` 10.0 / 11.66 -> **9.4 / 11.06**; `Y_ENV` 12.6 / 12.77 / 12.6 -> **13.0** (PWR_EN_1..3 vias on the ports, no L1 stub); PWR_EN_3's approach ends with a 45 degree step into the via; new `Y_EN4 = 8.0`: PWR_EN_4 on L1 east at y 8.0 into TP384, then a via 1.0 mm south, 2 mm of L4 and a via on the port (was L1 all the way) | V15 (cells 2, 3, 4 GND channel) |
| `blocks/usb_leaves_b.py` | `Y_T5` 93.7 -> **93.8**; `Y_EN` 5..7 93.0 / 92.45 / 92.6 -> **93.2 / 92.75 / 92.75**; PWR_EN_5 via on its port (was 92.45), PWR_EN_7 via at the end of its lane (was 92.6); stub only when the via is off the port | V15 (cell 5), V16 (room for the 1.0 mm link) |
| `blocks/power.py` | comment of `PRE_PORT` only (names the new rf port) | documentation |

Rejected on the way: `Y_T4` 11.3 -> 11.25 gave a DRC `diff_pair_gap_out_of_range` on USB_T4 (0.37 mm at its
jog), so T4 stays at 11.3 (cell 3's channel is 0.545 mm with the via on the port).

Lengths that moved with the lanes (stats, leaf pin to RTL pin): T1 **87.916**, T2 **49.122** (+0.85 each:
0.6 mm lane shift, both ends), T3 / T6 9.204, T4 / T5 47.263, T7 46.819, T8 86.044 mm; all <= 100 mm (B5),
skew 0.000. HUBA 106.083, HUBB 147.719 mm.

### P3d.8 Review findings

| Finding | Ruling | Status on the board |
|---|---|---|
| rf_si-1 twists (vias, islands) | V4 | **closed**: GND via 0.75-0.864 mm from every twist via, islands 5 / 7 GND vias, L4 ring complete |
| rf_si-2 hub pairs along the edges | V2 | **closed**: 1.039 / 1.040 mm from the plane edge, strips stitched at 3.0 mm |
| rf_si-3 S26 cut-out stitching | V5 | **closed** (rf block; largest gap 2.30 mm on the board) |
| rf_si-4 star island in the match | V6 | **closed** (rf block; island in the model, 9.80 / 8.33 dB) |
| rf_si-5 cell ring via | V7 | **closed** (all 8 cells) |
| rf_si-6 pair spacing, crystals, HUBB length | V8, V22 | **accepted**; spread to 0.91-0.94 mm where V1 / V2 leave room |
| dfm_assembly-1 parts at the long edges | V1 | **closed**: 0 parts within 3.0 mm (closest 3.335); hole exemption open (P3d.4) |
| dfm_assembly-2 vias in pads | V3 | **closed**: 0 webs below 0.10 mm |
| dfm_assembly-3 DNP paste | V12 | **open, phase 4** (52 parts, 152 pads) |
| dfm_assembly-4 silk strokes | V11 | **closed** |
| dfm_assembly-5 leadless body ring | V9, V22 | **closed** (cell 1.05 mm, U404 / U401 1.00 mm; C315 0.80 accepted) |
| dfm_assembly-6 test pads near tall parts | V10 | **closed** (TP410 2.30, TP412 2.51 mm) |
| power_thermal-1 decoupling at the pin | V13, V20 | **closed with waivers** (V20 values unchanged on the board); root pins 10 / 15 / 5 and U306 pin 3 (2.17 / 2.00 / 1.69 / 1.94 mm) are not named by V13 and were not worked (usb.md) |
| power_thermal-2 FB401 | V14 | **closed** (power: 6 vias, 6.42 mm2) |
| power_thermal-3 BUCK1 | V14 | **closed** (power) |
| power_thermal-4 BUCK2 | V14 | **closed** (power) |
| power_thermal-5 cell LDO | V15 | **partly**: EP vias x 8; islands 39.7-41.1 mm2 in cells 1-5, 7, 8; **cell 6 20.6 mm2** (waived Tj) |
| power_thermal-6 +5V5_PRE link | V16 | **closed**: 1.00 mm, 16.5 / 19.1 mV at 150 mA, budget 0.261 V >= 0.25 V |
| power_thermal-7 surge path, LEAFB_EN | V17, V23 | **closed**: 1.505 mm |
| power_thermal-8 test pads | V10, V21 | **closed** |
| power_thermal-9 crystal temperature | V18 | first-article gate, no layout action |

### P3d.9 Renders looked at (kicad/out/render, final build)

Whole board top / routes / all four copper layers, and the zooms p5v5_east, p5v5_west, dip5, dip6, ldo2, ldo3,
pwr_en4, tie_b_stitch, edge_h406 (new), plus cell 6's LDO and the USB text corner from the scratch renders.
Checked: the 1.0 mm +5V5_PRE line along the ring band with its two dips clear of the port vias and of the
new port-gap vias; the rf end on TP406's tap and the FB402 via; PWR_EN_1..5 vias on the ports with the cells'
L1 tracks starting there; PWR_EN_4's TP384 run and the 2 mm L4 drop; the L1 ground channels north of
U1204 / U1304 / U1404 / U1504 and the closed one at U1604; the TIE_B border vias; the H406 and hub-B edge
vias; 'USB' text clear of the edge vias; the 'Tk' LED labels off D1k02's pads. Nothing a reviewer would
reject was found beyond the open items above.

## 1. Result of the final run

(Phase 3c run. The phase 3d run is in P3d.1.)

| Check | Result |
|---|---|
| kicad-cli DRC with the project rules (`octotuner.kicad_dru`) and schematic parity | **0 errors, 0 unconnected items, 0 parity differences**, RESULT PASS |
| Warnings | 57 = 47 `silk_overlap` + 10 `lib_footprint_mismatch` (both justified below) |
| Region check / net check (copper re-netted by KiCad) | PASS / PASS |
| `build stats` PROBLEMS | **none** |
| Footprints | 961 placed, 0 parked |
| Track segments / vias | 5420 / **3192** vias: 2869 x 0.45/0.20 and 323 x 0.60/0.30 (power). By class: Default 2770, Power 414, USB90 8 |
| Zones poured | 58 |
| Track length per class (mm) | Default 5088.9 (L1 3445.8, L4 1643.1). Power 3178.8 (L1 2179.3, L4 999.5). RF75 371.2 (L1 only). RF50 99.2 (L1 only). USB90 1336.8 (L1 1329.2, L4 7.6) |

### Warning classes, justified

- **47 x `silk_overlap`.** Every one is a pair of library silk lines between two adjacent 0402 parts at
  0.95 mm pitch: C-C 32, C-R 11, R-R 4. The split is 4 per cell (x 8 = 32) and 15 in the leaf groups.
  - The libraries draw a silk bar along each long side of an 0402. At the placement pitch the authors chose,
    the bars of neighbours touch.
  - No silk crosses a pad. The silk-to-pad rule (0.15 mm) and `silk_over_copper` are both clean, so JLC prints
    these as one line.
  - Moving the parts apart would undo the decoupling placements the block engineers proved.
- **10 x `lib_footprint_mismatch`.** These are the integrator's own deliberate edits of library graphics
  (section 8, items I9 and I10):
  - U1102, U1202 ... U1802 (8): the RTL2832U pin-1 arrow is replaced by a dot.
  - J1 and J401 (2): their silk is clipped 0.25 mm inside the board edge.
  - KiCad flags any footprint whose graphics differ from the library copy. Pads and courtyards are untouched.

Two warning classes the blocks reported standalone are **gone on the board**:
- B7's 2 + power's 3 `silk_edge_clearance` (J1 and J401 silk on or past the edge). The edge silk is now
  clipped.
- The power block's `track_dangling` / `isolated_copper` at its ports. The ports are now joined.

## 2. Stack-up and layer usage

JLC04161H-7628: L1-L2 and L3-L4 are 7628 prepreg 0.2104 mm (Dk 4.4), with a 1.065 mm core between L2 and L3.
Outer copper is 1 oz, inner 0.5 oz.

| Layer | Use |
|---|---|
| **L1 F.Cu** | All parts. RF75 / RF50 / USB90 tracks, short local routes. GND pour: 0.15 mm general clearance, **0.40 mm from every RF75 / RF50 / USB90 track** (DRC rule "Controlled-impedance tracks to copper pours"; the filler obeys it). Fiducial clear areas (rule areas, 3 mm). |
| **L2 In1.Cu** | **Solid GND, no tracks** (0 track segments). Openings: the S1/S18 cut-out under J1 / RF_ANT (S26, 41.03 mm2), J1's centre-pin antipad (19.58 mm2), and via antipads. Nothing else. |
| **L3 In2.Cu** | Split planes per ARCHITECTURE 7.1: GND (rf zone and spine), VMID (both cell rows and the power zone), +3V3 (strips A / B, root, corridor). Also the leaf blocks' four islands: two hub rails, two twist GND islands. No tracks. |
| **L4 B.Cu** | GND pour. Slow signals (straps, enables, I2C, LED lines) and power links (+5V5_PRE, VIN_PROT, the VMID ties, cell supply hops). The L4 pieces of the two B3 twists. |

**Controlled impedance and L3.**
- Every RF75, RF50 and USB90 track except the twist pieces is on L1 and references the **L2** GND plane,
  which has no split.
- No controlled-impedance track depends on L3. The only exception is the four L4 pieces of the two B3
  twists (7.571 mm in total). Each lies entirely over an L3 **GND** island, 0.2104 mm away: the same
  geometry as L1 over L2, so 0.28 / 0.20 mm is 90 ohm there too.
- RF75 off L1 and USB90 vias other than the twists are DRC errors / stats PROBLEMS. There are none.

## 3. Plane map (filled areas measured on the poured board)

(Phase 3c. Phase 3d: the +3V3 plane is still one piece, 4712.9 mm2; its narrowest neck is 1.325 mm at the
PWR_EN_3 / PWR_EN_6 port-via anti-pads beside the rail islands (x 143 top, x 137 bottom), about 0.15 A
across each; L3 split gaps +3V3 / HUB1, +3V3 / HUB2, HUB1 / GND 0.500 mm, VMID 0.600 mm. P3d.4.)

| Layer | Net | Pieces | Area mm2 | Notes |
|---|---|---|---|---|
| L1 | GND | 173 | 18627 | Pour between parts and tracks. Island removal "always", so every piece touches a GND pad or via. Largest 6905. |
| L2 | GND | **1** | 24458 | Solid. Openings: S26 cut-out and J1 antipad only (plus via antipads). |
| L3 | GND | 3 | 6056 | rf zone + spine 6032. Twist islands HUBA 12.03 (x 130.45-133.80, y 1.0-5.05) and HUBB 11.82 (x 146.75-151.35, y 101.7-105.0). |
| L3 | VMID | 3 | 11794 | Top cell row 4741, bottom cell row 4741, power zone 2312. Joined by the L4 ties (section 4). |
| L3 | +3V3 | **1** | 4781 | Strip A + root + corridor + strip B as one C-shaped piece. Narrowest connecting neck **1.52 mm** (all 9 +3V3 vias stay connected on the fill eroded by 0.759 mm; the neck is at about (204.45, 28.25) in the root). |
| L3 | +3V3_HUB1 / +3V3_HUB2 | 1 / 1 | 135 / 134 | Leaf hub rail islands (blocks' zones, priority 12) inside the +3V3 plane. |
| L4 | GND | 8 | 22750 | Main piece 22745. The other seven (4.07 mm2 and six of 0.15-0.36 mm2) are small GND fill fragments, each on a GND via, inside the VMID ties / power pours. |

L3 split gaps, measured between fills:

| Pair | Gap |
|---|---|
| GND / +3V3 | 0.500 mm |
| GND / VMID | 0.600 mm |
| +3V3 / VMID | 0.600 mm |
| +3V3 / hub islands | 0.500 mm |
| GND twist island / hub-1 island | 0.500 mm |
| GND / hub-2 island | 2.550 mm |

Every split is ≥ 0.5 mm. The split width is `SPLIT_GAP = 0.60` (floorplan `split_gap`) and the island gap
is `ISLAND_GAP = 0.50`.

**Power capacity of the planes.**
- **+3V3 (L3, 0.5 oz).** The 1.52 mm neck carries about 1 A at 10 °C rise (IPC-2152 estimate). The load
  through it is the three hubs, about 425 mA (power report).
- **VMID.** See the ties in section 4.

## 4. Inter-block links (ARCHITECTURE 7.3, PORTS to PORTS)

All **96 published ports** were checked on the poured board:
- Every track port meets the other block's track end at the same point and on the same layer.
- Every width is equal, except the two deliberate width steps listed below.
- Every plane port lies in its fill.

**Result: 96 OK, 0 bad.**

| Link | Route | Measured |
|---|---|---|
| **+5V5_PRE** (phase 3d) | power port (206, 103) L4 → rf port **(38, 91.44)** L4 (the TP406 tap). North at x 205.5 to y 91.0, west across the corridor at y 91.00, 45 degrees to **y 91.80** under the ring band of the four bottom cells, 0.9 mm dips to y 90.90 past the PWR_EN_5 / PWR_EN_6 port vias (177, 92) / (137, 92), west to the rf port. | **181.386 mm, 1.00 mm, L4 only** (whole link 217.504 mm at 1.00 mm, 110 mOhm, 16.5 mV at 150 mA; P3d.3). No width step at either port. |
| **+3V3** | Power port (204, 40) L1 0.5 mm = usb root's +3V3 entry 0.6 mm. Then the root's power vias into the L3 +3V3 plane, which reaches the leaf bead vias LEAFA_3V3 (151.55, 8.15) and LEAFB_3V3 (126.95, 96.85); 9 +3V3 vias in all. | One L3 piece, 4781 mm2, neck ≥ 1.52 mm (section 3). Width step 0.5 / 0.6 at (204, 40). |
| **VMID** | Each cell: two port vias (cell ports, e.g. T1 at (69.5, 17.65)) into its row's L3 VMID piece. Rows joined to the power zone by two L4 ties (below). | 56 VMID vias. All 8 cell VMID ports land in the fill. |
| **VMID tie A** | L4 zone (priority 25) from the power block's VMID_A pad (x 204-207.6) west across the corridor (y 42.0-45.5) into cell 4's free south-east corner (x 193.0-198.3, y 41.9-44.3, between EEPROM U1403 and the ring). **10 power vias** 0.60/0.30 at y 42.6 / 43.7, x 193.6-197.6. | Copper cross-section ≥ 3.0 mm in the corridor, 2.65 mm where the cell's ring via pierces it, ≥ 2.375 mm inside the cell. |
| **VMID tie B** | L4 zone x 194.0-204.3, y 84.3-87.7, into the empty band inside cell 5's east ring. **8 power vias** at y 85.4 / 86.6, x 194.6-197.6. | ≥ 3.0 mm in the corridor, **2.02 mm** at the ring via (198.7, 86.9). |
| **LEAFA_EN** | Drawn by leaf A on L4 along the board edge to the root port (200, 12) L4. | Port OK, 0.20 mm. 3 vias on the net. |
| **LEAFB_EN** | Root: L4 down the corridor stub at x 202.3, via at (203.45, 41.30), L1 to the port (203.45, 44). Leaf B: L1 to (203.45, 46.2), L4 down the corridor, **L1 again from y 83.75 to 92.35** (so that tie B and +5V5_PRE cross on L4), L4 to the leaf B pocket. | Port OK on L1, 0.20 mm. 7 vias on the net. L1 pieces 2.7 + 2.2 + 8.6 mm, ≥ 2.5 mm from HUBB. |
| **USB pairs** | 8 cell pairs and HUBA / HUBB at the root ports. | Every end at its port with 0 offset, 0.28 / 0.20 mm. |
| **PWR_EN** | PWR_EN_1..8 at the cell ports. | 0.20 mm. PWR_EN_6 arrives on L4 with its via exactly on the port (137, 92); the cell's L1 track starts there. |
| **RF branches** | RF_T1..8 at the cell RF_IN ports (x, 46) / (x, 59). | 0.14 mm, 0 offset. |
| **Ground loops** | TP423 (190, 6), TP424 (190, 99): the cell-bank loops no block places. Each has 0.50 mm GND tracks to two GND vias at ±2.65 mm, with 'GND' on the silk. | |

The VMID tie copper is below the power report's "≥ 3 mm" inside the cells (deviation I3). The current is
about 1.75 A per row. On 1 oz outer copper, 2.0 mm carries more than 3 A at 10 °C rise (IPC-2221
external), and 10 / 8 power vias of 0.30 mm drill are far beyond 1.75 A.

## 5. Controlled impedance

| Class | Width used | Length | Layers | Vias |
|---|---|---|---|---|
| RF75 | **0.14 mm** only | 371.171 mm | L1 only | 0 |
| RF50 | **0.35 mm** only | 99.175 mm | L1 only | 0 |
| USB90 | **0.28 mm** (1295.591 mm) + 0.20 mm pin neck-down (41.161 mm) | 1336.752 mm | L1, plus L4 7.571 mm (the two B3 twists only) | 8 (2 per line, HUBA_P/N, HUBB_P/N) |

- **No controlled-impedance net leaves L1 except the B3 twists.** The stats list shows "layers F.Cu, vias 0"
  for every RF75 / RF50 / USB90 net. The only exceptions are HUBA_P/N and HUBB_P/N, each with 2 vias,
  whitelisted as "hub-to-hub twist, ruling B3".
- **Reference plane.**
  - Every controlled track was checked against the fill under it. L1 tracks were checked over the L2 GND
    fill. The twists' L4 pieces were checked over the L3 GND fill, excluding the antipads of the track's own
    vias. Arcs were discretised exactly.
  - 46 nets passed, 0 bad.
  - The only track off its reference is RF_ANT, for 3.55 mm of centreline (0.497 mm2 of ribbon). It lies
    inside the S26 cut-out, where the plane is opened on purpose.
- **Pour clearance.** The L1 GND pour is exactly **0.40 mm** from the nearest RF75 (LNA_IN), RF50
  (RF_LINK50) and USB90 (HUBA_N) edge. It is 0.75 mm inside the S26 cut-out (rf block, B6).
- **Twists (B3).**

  | Pair | L4 per line (mm) | Vias per line | Over L3 GND | Farthest via from the leaf hub pin (limit 10 mm) |
  |---|---|---|---|---|
  | HUBA | P 3.186, N 0.600 | 2 | yes | 5.51 (U302.31), 5.92 (U302.30) |
  | HUBB | P 3.186, N 0.600 | 2 | yes | **9.84** (U303.31), 9.08 (U303.30) |

  The twist primitive logs "L3 GND island: NO" at layout time. The leaf engineer calls it with
  `island=False` and draws the island zone himself; the poured check above is the one that counts.

### B1 waived pin escapes

These are other-net copper inside an ESCAPE zone, closer to an RF75 / USB90 track than the class rule.
The limit is 1.5 mm per IC and net. 22 entries; the 8 cells are identical.

| IC | Net | Length | Min gap | Beside |
|---|---|---|---|---|
| U1k01 (x 8) | TUN_VCC23_Tk | 0.449 mm | 0.350 mm (rule 0.6) | TUN_RFIN_Tk |
| U1k02 (x 8) | +1V2_USB_Tk | 1.400 mm | 0.225 mm (rule 0.5) | USB_Tk_N |
| U301 | +3V3_HUB0 | 1.076 mm | 0.211 mm | HUBB_P, USB_UP_N |
| U301 | X0_OUT | 0.484 mm | 0.267 mm | USB_UP_P |
| U302 | +3V3_HUB1 | 1.460 mm | 0.227 mm | HUBA_N, USB_T2_P, USB_T3_N |
| U302 | X1_OUT | 1.381 mm | 0.270 mm | HUBA_P |
| U303 | +3V3_HUB2 | 1.460 mm | 0.227 mm | HUBB_N, USB_T6_P, USB_T7_N |
| U303 | X2_OUT | 1.381 mm | 0.270 mm | HUBB_P |

Power neck-downs (ARCHITECTURE L2, limit 3.0 mm per pad): 257 pads. The longest is **2.9 mm** at U1k02.44
(+1V2_ADC). No net-tied copper lines.

## 6. Lengths and skew

### RF branches

Measured from the star resistor pad to the cell's C1k01 pad, on L1, with no vias.

| Branch | Length (mm) | Branch | Length (mm) |
|---|---|---|---|
| RF_T1 (R11 → C1101) | 61.703 | RF_T5 (R15 → C1501) | 61.703 |
| RF_T2 (R12 → C1201) | 22.762 | RF_T6 (R16 → C1601) | 22.762 |
| RF_T3 (R13 → C1301) | 22.762 | RF_T7 (R17 → C1701) | 22.762 |
| RF_T4 (R14 → C1401) | 61.703 | RF_T8 (R18 → C1801) | 61.703 |

- The outer and inner pairs are equal by construction (B7: equal treatment, not equal length).
- RF_LINK50 is 90.419 mm, the length the section 11 match was run with (L9 stays 13 nH).
- Inside each cell, TUN_RFIN_Tk is 2.828 mm.

### USB pairs

Measured pin to pin along the track graph.

| Pair | From → to | Length P / N (mm) | Skew |
|---|---|---|---|
| USB_T1 | U302.2/.1 → U1102.40/.41 | 87.810 / 87.810 | 0.000 |
| USB_T2 | U302.4/.3 → U1202 | 49.048 / 49.048 | 0.000 |
| USB_T3 | U302.7/.6 → U1302 | 9.554 / 9.554 | 0.000 |
| USB_T4 | U302.9/.8 → U1402 | 47.613 / 47.613 | 0.000 |
| USB_T5 | U303.2/.1 → U1502 | 47.613 / 47.613 | 0.000 |
| USB_T6 | U303.4/.3 → U1602 | 9.554 / 9.554 | 0.000 |
| USB_T7 | U303.7/.6 → U1702 | 47.351 / 47.351 | 0.000 |
| USB_T8 | U303.9/.8 → U1802 | 86.324 / 86.324 | 0.000 |
| HUBA (hub to hub) | U301 → U302.31/.30 | 107.297 / 107.297 | 0.000 |
| HUBB (hub to hub) | U301 → U303.31/.30 | 148.492 / 148.492 | 0.000 |
| USB_CONN | J301 → U304 → L301 | 16.232 / 16.232 | 0.000 |
| USB_UP | L301 → U301.31/.30 | 11.488 / 11.488 | 0.000 |

- Every leaf-pin to RTL-pin pair meets the B5 target (≤ 100 mm). The longest is T1 at 87.8 mm.
- The hub-to-hub links fall outside B5. HUBB is 148.5 mm, about 0.9 ns on this stack-up, which is well
  within what USB 2.0 High-Speed tolerates on a board. It is listed under open items for the reviewer.
- The DRC skew rule (0.25 mm) passes everywhere.

## 7. Manufacturing minimums actually used

| Item | Minimum used | Where | JLC / project rule |
|---|---|---|---|
| Via | 0.45 / 0.20 mm (2869) and 0.60 / 0.30 mm (323) | all | 0.45 / 0.20 (no surcharge) |
| Annular ring | **0.125 mm** | 0.45 / 0.20 vias | ≥ 0.125 (project), JLC 0.10 |
| Track width | **0.12 mm** | leaf straps on L4 (CFG_SEL0 and siblings) | ≥ 0.10 (project), JLC 0.09 |
| Copper clearance, different nets | **0.15 mm** | L1: USB_T8 pair at its 0.20 mm pin neck-down (pair gap). L2-L4: VBUS_SENSE via to GND via at (218.6, 25.75) | ≥ 0.15 (Default class), JLC 0.10 |
| Zone fill | clearance 0.15 mm, 0.40 mm to RF / USB tracks, minimum width 0.15 mm | all pours | |
| Via hole to hole | ≥ 0.20 mm | | JLC 0.20 |
| Copper to edge | ≥ 0.30 mm (pours), ≥ 0.50 mm (tracks) | | DRC clean |

## 8. Stitching, holes, fiducials

(Phase 3c numbers; the phase 3d stitching and its gaps are in P3d.5.)

- **GND vias on the board: 2495.** The integrator added 442 of them:
  - 189 along the edge, candidates every 2.5 mm at offsets 0 to ±1.8 mm;
  - 68 along the zone borders;
  - 185 on a 5 mm grid in open areas.
- Candidates are dropped where they would land:
  - under a courtyard;
  - in a rule area (+0.3 mm);
  - in a non-GND outer pour (+0.4 mm);
  - under a silk text (+0.3 mm);
  - too close to copper.
- **Open areas** (L1 pour eroded by 1 mm, outside the cells; sampled every 0.5 mm):
  - Distance to the nearest GND via: median **1.12 mm**, 95th percentile 2.30 mm, maximum 4.39 mm.
  - The maximum is at (208, 88) in the power zone, beside the vertical fan text. The next worst point is
    under the 'USB' text at (236, 10.5).
- **Edges (target ≤ 3 mm).** Gaps beyond 3 mm all sit at a connector, a hole or a pair that hugs the edge:

  | Location | Gap | Cause |
  |---|---|---|
  | x = 0 | 14.25 mm | J1 (y 45-59) |
  | x = 240 | 12.5 mm | J301 (y 13-25.5) |
  | x = 240 | 12.2 mm | J401 (y 70.5-82.7) |
  | y = 105 | 12.5 mm | HUBB along the edge (x 145-157.5) |
  | y = 105 | 7.5 mm | Corridor foot (x 197.5-205: HUBB's turn into strip B, +5V5_PRE at x 205.5) |
  | y = 105 | 6.8 mm | Leaf B group / H406 |
  | y = 0 | 6.7 mm | HUBA lane at y 0.9 (x 155.8-162.5) |
  | corners | 5.5 mm | The holes |

- **Zone borders (target ≤ 3 mm).**
  - x = 40 and x = 200: ≤ 2.6 mm everywhere. y = 46 and y = 59: ≤ 2.5 mm.
  - y = 34: 4.1 mm.
  - x = 204: **6.45 mm** at the tie A crossing, **7.6 mm** at tie B. These are VMID copper on L4, where
    a GND via would only punch a hole.
  - y = 13 and y = 92: **7.5 mm** at every cell port. This is the decreed ring gap x 18.5-24 local plus the
    pair and PWR_EN clearances.
- **Mounting holes** (keep 4.5 mm radius free of parts): the nearest courtyard to each centre is:

  | Hole | Nearest courtyard | Distance |
  |---|---|---|
  | H401 | FID401 | 7.70 mm |
  | H402 | FID402 | 7.70 mm |
  | H403 | FID403 | 7.70 mm |
  | H404 | L402 | 5.58 mm |
  | H405 | Y302 | 7.64 mm |
  | H406 | C387 | 5.00 mm |

- **Fiducials** (decree "3 mm clear of other copper"): each has a 3 mm diameter L1 rule area (no pour,
  track or via). The nearest other F.Cu copper is **1.51 mm** from each centre, for FID401, FID402 and
  FID403.

## 9. Silkscreen

**Placed by the integrator** (all text ≥ 1.0 mm high, 0.15 mm stroke):
- 'OctoTuner rev A' (2 mm) at (20, 24) in the rf zone.
- 'T1'..'T8' (2 mm) in every cell at cell-local (3.8, 14). The top row reads T1-T4 west to east, the bottom
  row T8-T5 west to east, so the numbers run clockwise (B4).
- 'Tk' (1 mm) beside every activity LED D1k02.
- 'USB' (1.5 mm) at J301.
- 'GND' at the two ground loops.
- **'JLCJLCJLCJLC' on B.SilkS** (1 mm, mirrored) at (20, 32.95), under the rf zone. This is JLC's order-number
  placeholder: small, on the bottom, and clear of everything.

**From the blocks** (checked present):
- 'ANT 75R' at J1.
- The P5 jack text '12 V DC (9-20 V), centre +'.
- The S16 fan text 'FAN = VIN (9-20 V)  1 = +  2 = -'.
- Test-pad names: +5V_RF, +5V5_PRE, GND, +3V3, VMID, VIN_RP, VIN_JACK, VIN_PROT, VMID_PG, B1_SW, RST, VOK,
  ENA, ENB, VBUS, EN1/EN4/EN5/EN8, HOST / HS.

**Pin-1 marks.**
- Every one of the 43 ICs has silk nearer pad 1 than any other pad: checked by script on the final board,
  0 missing.
- U1x02 carries the integrator's 0.4 mm dot (I9). Every other IC keeps its library mark.

**Not on the silk:** no personal names and no date. The revision letter 'A' is the only version mark.

## 10. Cell identity (inverse transform)

(Phase 3c; phase 3d in P3d.6.)

Every track, via and pad inside each cell box was mapped back with the inverse of that cell's transform.
Bottom row: local = (400 - 40k - x, 92 - y). The results were compared with cell 1, with reference and net
names normalised.

Cell 1 has 948 items (501 tracks, 181 vias, 266 pads). **Cells 2-8 are identical** except for board items
that are not cell content:

| Cell | Difference |
|---|---|
| 2, 3, 7 | No board stitching via on the box corner (cell 1 has one at local (0, 0)) |
| 4 | + tie A's 10 VMID vias at local (33.6-37.6, 29.6 / 30.7); + 2 corner stitching vias |
| 5 | + tie B's 8 VMID vias at local (2.4-5.4, 5.4 / 6.6); + 1 corner via |
| 6 | + the three +5V5_PRE dip segments on L4; + PWR_EN_6's port via at local (23, 0) (leaf B's, on the port) |
| 8 | + 1 corner via |

No pad, track or cell via differs.

## 11. Renders looked at (kicad/out/render)

- **Whole board:** top, routes (L1 red over L4 blue), each copper layer and 3D.
- **Zooms:** rf_front, star, cell1, cell8, hub_a, hub_b, twist_a, twist_b, root, power, j1, j301,
  j401_j402, tie_a, tie_b.

What I checked:
- the title, T-labels and LED labels;
- the bottom JLC mark (B.SilkS over B.Cu);
- J1 / J401 edge silk;
- the fiducial clear areas;
- the L3 split map (islands, corridor, ring of +3V3);
- the +5V5_PRE lane under the bottom cells;
- the tie crossings with LEAFB_EN on L1;
- the twist vias over their islands.

**Fixed after review:**
- U1x02 pin-1 arrow clipped by a mask opening: replaced by a dot.
- TP424's 'GND' text on its own outline: moved 2.5 mm away.
- J1 / J401 silk beyond the edge: clipped.
- Stitching vias under the silk texts: kept out.
- Fiducials with the pour 1.1 mm from the centre: the clear areas were added.

## 12. Deviations and integrator changes

### From ARCHITECTURE sections 7 and 11 (integration level)

| # | Deviation | Reason |
|---|---|---|
| I1 | **LEAFB_EN is not on L4 all the way.** It runs on L1 for 2.7 + 2.2 mm at the root port (port moved from (202.3, 44) L4 to **(203.45, 44) L1**) and for 8.6 mm at y 83.75-92.35, with 7 vias in total. | Both VMID ties and +5V5_PRE must cross the 4 mm corridor on L4, and LEAFB_EN ran down that corridor on L4. It is a static enable line; on L1 it keeps ≥ 2.5 mm from HUBB and has the L1 pour round it. |
| I2 | **Tie vias inside cells 4 and 5** (10 + 8 power vias in their free corners). | The corridor (x 200-204) is +3V3 on L3, so VMID vias there would hit the wrong plane. The cells' L3 is VMID. The cells stay identical in content (section 10). |
| I3 | **Tie copper 2.0-2.65 mm** where the cells' ring vias pierce it and 2.375 mm inside cell 4, against the power report's "≥ 3 mm". It is ≥ 3.0 mm in the corridor. | The free corner of cell 4 is 2.4 mm high (EEPROM to ring), and the ring vias are cell content. 2.0 mm of 1 oz copper carries more than 3 A for a 1.75 A load. |
| I4 | **+5V5_PRE runs under the bottom-cell ring band**, not along strip B. Phase 3d: 1.00 mm at y 91.80 (copper y 91.30-92.30), dips to y 90.90 at the PWR_EN_5 / _6 port vias, no width step. | Strip B's L4 is taken by PWR_EN_5..8 and the leaf B group (PWR_EN_5..7 moved 0.2-0.3 mm south for the 1.0 mm line). The line keeps 0.325 mm from the ring vias and the port-gap vias at y 90.75 (Power class 0.20). It is DC, with L2 GND and L3 VMID between it and the cell's L1. |
| I5 | **Stitching gaps over 5 mm (V19), phase 3d:** only on the board edge, at J1 (7.62), J301 (8.65), J401 (11.0) and the power block's VMID via block at x 240, y 35-42.5 (7.5 mm, not a connector; P3d.5). Borders and cell edges <= 5.0 mm, open areas <= 3.39 mm. | Connector footprints, and the power block's VMID output via block with its Kelvin sense line at the edge. |
| I6 | **Fiducial clear area read as a 3 mm diameter circle** (1.5 mm radius from the centre, 0.5 mm beyond the 2 mm mask opening). | Usual practice for a 1 mm dot (clear area = 3 x dot), and the toolkit's FIDUCIAL_CLEAR = 3.0. The decree's "3 mm clear of other copper" could also be read as a 3 mm radius (a 6 mm circle, about 21 mm2 more pour removed per fiducial). Not done; easy to change in `floorplan.FIDUCIAL_CLEAR` if the reviewer wants it. |
| I7 | **HUBB hub-to-hub link 148.5 mm.** HUBB's twist vias are 9.84 mm from U303 against the 10 mm limit. | Not covered by B5's per-pair limit, which applies to leaf to RTL. It is set by the floorplan: root at x 200-240, leaf B at x 128-151. |

### Changes the integrator made to blocks and to the toolkit

Each change is also commented in its file.

| # | File | Change |
|---|---|---|
| I8 | `blocks/usb.py` | LEAFB_EN_PORT (203.45, 44) on F.Cu. New `LEAFB_EN_RUN_X = 202.3` and `LEAFB_EN_HOP = (203.45, 41.30)`: the L4 run ends at a via and the last 2.7 mm are on L1. |
| I8 | `blocks/usb_leaves_b.py` | `LEAF_EN_PORT = (203.45, 44)` F.Cu. L1 from the port to `LEAF_EN_HOP_TOP` (46.2) and between `LEAF_EN_HOP_LOW` (83.75, 92.35), with 3 vias. The rest is unchanged. |
| I9 | `layout.py` (acting on the cell block's parts) | U1x02's QFN-48 library pin-1 arrow polygon is removed. It sat between C1x17 / C1x18 and was clipped by C1x17's mask opening (8 x `silk_over_copper`). A filled 0.4 mm silk dot replaces it at footprint-local (-3.0, -3.5). |
| I10 | `layout.py` (acting on the rf block's J1 and the power block's J401) | Library silk clipped 0.25 mm inside the outline; one J401 segment past x = 240 removed. B7 had accepted the overhang; it is now gone. |
| I11 | `layout.py` | The leaf blocks' twist A GND island is trimmed back to x 130.45-133.80 (was 134.1), to keep 0.5 mm from the HUB1 rail island at 134.3. Its L4 pieces stay fully covered (section 5). |
| I12 | `layout.py` | The +3V3 plane is opened by 0.30 mm after the island cut-outs (`PLANE_OPEN`: copper narrower than 0.6 mm removed). No slivers are left between holes or at the board edge. |
| I13 | `octopcb/floorplan.py` | `planes(split_gap=)`: L3 is built from explicit per-zone pieces with a 0.6 mm split. `fiducials()` now draws the FIDUCIAL_CLEAR (3.0 mm) rule area that was defined but not used. |
| I14 | `octopcb/router.py` | Optional disk cache of router solutions (`OCTOPCB_ROUTER_CACHE`), an iteration aid. It is off unless the variable is set. The deliverable is built without it, and the result is identical. |

## 13. Open items

1. **Router "partial" notes are cosmetic, but they appear in every log.** The cell router prints
   "+3V3_RTL_Tk: U1k02.26: escape stub blocked" (x 8). The leaf router prints "+3V3_HUB1/2: U302.5 / U303.5
   no free source terminal" (x 2). In every case the pin is joined by the block's hand-drawn copper, and
   DRC finds 0 unconnected. A reviewer should not mistake these lines for open nets.
2. **First article.** Check these on the board:
   - VMID tie temperature at full load (I3);
   - HUBB link signal quality (I7);
   - the section 11 match (L9 13 nH, 15 nH as the first tuning step) on the real J1 / S26 geometry.
3. **JLC order.** Order with impedance control on JLC04161H-7628 ("specify stack-up"). The bottom-silk
   'JLCJLCJLCJLC' only works if the "order number at a specified position" option is selected.
4. **Gerbers, drill, position and BOM files for JLC are not generated by this step.** The board file, DRC
   and stats are the deliverable here.
5. The lone `User.Comments` texts "parked: sheet ..." below the outline (y > 105) come from the board
   skeleton. They are on a non-fabricated layer, outside the board, and do not plot to Gerbers.
6. **Phase 3d open items** (details in the Phase 3d section): V15 cell 6's LDO GND island is 20.6 mm2
   (needs a re-arranged hub B escape); the V19 edge gap of 7.5 mm at the power block's VMID via block (x 240,
   y 35-42.5); V12 DNP paste (phase 4); the V1 exemption of H401-H406 (ruling question); S15's 0.3 V
   headroom is 9 mV short in the -40..150 C corner (R436); the usb test pads TP301-TP305, TP381, TP385 and
   TP388 have no GND pad within 10 mm (no ruling covers them).
