# OctoTuner board layout: integration (240 x 105 mm, 4 layers, JLC04161H-7628)

Status: **integrated and DRC clean.** 8 x RTL2832U + R860 cells, the rf front end and spine, the USB root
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
- `kicad/out/render/`, with the whole board plus 15 zooms (`layout.ZOOMS`)

## 1. Result of the final run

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
| **+5V5_PRE** | power port (206, 103) L4 → rf port (38, 100) L4. North at x 205.5 (west of the fan header), west at **y 91.45** under the ring band of the four bottom cells, then a 0.15 mm dip to y 91.30 for x 135.75-139.15 round PWR_EN_6's port via at (137, 92). South at x 48 to y 99, west to (38, 100). It passes H406 8.55 mm north of its centre. | **186.467 mm, 0.50 mm, L4 only.** About 0.18 ohm, about 22 mV at 120 mA. Width step 0.80 → 0.50 at the power port. |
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
| I4 | **+5V5_PRE runs under the bottom-cell ring band (y 91.45)**, not along strip B. Width step 0.8 → 0.5 at the power port. | Strip B's L4 is taken by PWR_EN_5..8 and the leaf B group. The ring band has no L4 copper of the cells within 0.2 mm (ring vias 0.225 mm). It is DC, with L2 GND and L3 VMID between it and the cell's L1. |
| I5 | **Stitching gaps beyond the 3 mm edge / border target** at J1, J301, J401, the edge-hugging hub pairs, the holes, the tie crossings and the cell-port ring gaps (section 8). | Connectors, pairs or decreed port geometry occupy the band. Inside the open areas the 95th percentile is 2.3 mm. |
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
