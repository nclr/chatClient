# Layout: RF front end and RF spine (block `rf`)

Zones (ARCHITECTURE 7.1): RF front end x 0-40 / y 0-105 and RF spine x 40-200 / y 46-59, one L-shaped
block region. Rulings applied: R4, S1, S8, S18, S19, S20, S24, S25, S26, M2, L2, L3, and of section 11:
B1 (grown escape zone, other-net vias near RF75 tracks), B4 (bottom-row order), B6 (node joins), B7
(accepted deviations, test points TP406 / TP407 / TP421 assigned to this block); phase 3d: V3, V5, V6 and the
C3 / D3 silk note (section "Phase 3d fixes").

| file | what |
|---|---|
| `design/pcb/blocks/rf.py` | the block: placement, RF waypoints, node copper, cut-out, regulator group, test points, fences, stitching |
| `design/pcb/blocks/rf_check.py` | measurements DRC cannot make (pour gaps at RF copper, RF_ANT clearance, cut-out, fences, lengths, corners, B4 port check and branch spacing, via distances to RF tracks, test points, V5 ring gaps along the S26 outline and the vias at the row exit, shunt-inductor body gaps of spec 02 rule 4); `--render` writes the silk + fab views |
| `design/pcb/blocks/rf_match.py` | re-run of `design/standalone/rf/tools/antenna_match.py` with the routed lengths and the RF_STAR island copper measured on the board (V6); prints only, writes nothing |
| `design/standalone/rf/tools/antenna_match.py` | the match model; phase 3d added `island_c()` and the parameter `Cisl` (V6). The default `Cisl = 0` keeps its own report `out/antenna_match.txt` as it was (not rewritten) |
| `design/pcb/standalone/rf/` | generated standalone board, DRC / stats reports, `render/` images (not for commit, ruling L7) |

Reproduce (from `design/pcb`, about 12 s for the build, 3 s for each script):

```
python3 -m octopcb.build standalone rf
python3 blocks/rf_check.py --render
python3 blocks/rf_match.py
```

Nothing was committed; the schematic, the netlist, the toolkit core (`octopcb/`) and `kicad/octotuner.kicad_pcb`
were not touched.

## Phase 3d fixes (FIXLIST_phase3d section 2; every number from the last run)

| id | what changed | measured result |
|---|---|---|
| **V5 / rf_si-3**, S26 cut-out stitching | `rf.py`. **L2** moves from below the row, (15.75, 62.25) at 270 deg, to above it, **(16.20, 59.55) at 90 deg**. **L3** moves east, x **18.05 -> 18.60** (y 59.90 unchanged). Below the row, R2.1 (land edge x 14.17) and the old L2 stem (x 15.425) left 1.26 mm; a via there needs 1.35 mm (0.50 mm S1 margin to the land + 0.45 mm via + 0.40 mm to the node copper). Two **exit vias at (15.20, 59.95) and (15.20, 61.85)**: 0.35 mm outside the C2 centre line, 0.95 mm along the outline either side of the row (y 60.90). Four **gap fillers** at (9.70, 59.10), (12.40, 59.10), (10.40, 62.70) and (12.55, 63.40), chosen by `cutout()`: every sub-gap <= 2.0 mm where there is room, then the most spacing. Walk vias within 0.75 mm of an exit via are dropped. `cutout()` measures the gaps along the closed outline (`ring_gaps`) and stops the build if one exceeds 2.5 mm. | Outline 35.82 mm. Ring vias (GND, centre 0.25-0.65 mm outside the outline): **27 -> 33**, measured 0.325-0.609 mm outside. Largest gap **5.11 -> 2.30 mm**. The 2.30 mm gap is the RF_ANT entry under the J1 courtyard, (6.20, 57.50)-(8.60, 57.50), unchanged. The next gaps are 1.95, 1.90 (the exit pair), 1.86 and 1.75 mm. The second failing gap, (11.00, 62.90)-(9.95, 63.10), goes 2.55 -> 1.95 mm with the filler at (10.40, 62.70). `rf_check.py` "ruling V5": PASS. |
| "LNA_IN 0.6 mm rule" (kept) | My reading: the L1 no-pour around C2 pad 1 grown by 0.60 mm (`cutout()`, S1: L1 ground >= 0.5 mm from the cut-out lands) is unchanged, and no new GND copper comes closer to that land than 0.6 mm. That box keeps pour out, not vias; the exit-via annuli reach into its corners. | Exit-via copper **0.619 mm** from C2.1 and **0.415 mm** from the HPF_N1 node copper (keep-clear 0.40). L1 pour to C2.1 0.66 mm, unchanged. |
| spec 02 rule 4 (follows from V5) | L2 / L3 / L4 still alternate 90 deg | Body gaps (F.Fab): L2 / L3 **2.02 -> 1.50 mm** (limit 1.5), L3 / L4 3.15 -> 2.60 mm. L2 / L4 5.69 -> 5.20 mm, parallel as before, with L3 between them. Node joins: L2.1 sits 0.44 mm from the row lands (as before, now above); L3.1 sits straight above R4.1, 0.355 mm. HPF_N1 fill 1.397 -> 1.387 mm2, HPF_N2 2.304 -> 2.349 mm2. |
| **V3**, C12.2 | The two C12 GND vias move 0.10 mm west, x **115.70 -> 115.60** (y 53.75 / 54.45). `rf.py` now derives x from the pad edge: `VIA_PAD_GAP` 0.13 + via radius + 0.025. | Mask web to C12.2 **0.059 -> 0.156 mm**. stats V3: 899 vias checked, 9 EP_VIAS exempt, **0 below 0.10 mm**. |
| silk_overlap C3 / D3 | D3 (DNP) moves 0.05 mm south, y **62.35 -> 62.40** | C3 / D3 silk, edge to edge: **0.13 -> 0.18 mm** (min_silk_clearance 0.15). Standalone DRC has no silk item. |
| **V6 / rf_si-4**, star island in the match model | `antenna_match.py`: new `island_c()`, which adds the parallel plate to L2 over the stack-up to a fringe term per mm of outline. The fringe comes from the same 2-D solver (`fd_cprime`) for a strip as wide as the island, with the pour at the measured gap. New parameter `Cisl` (the whole RF_STAR copper): it replaces the land sum at the star when > 0, is part of the downstream cache key, and varies +-10 % in the tolerance run (drawn last). The default 0 leaves the tool's own report unchanged: re-run into a scratch folder, it was identical apart from the run time. `rf_match.py` measures the island on the board and runs every case with and without it. | RF_STAR on F.Cu (fill + 10 pads): 12.662 mm2, outline 19.647 mm, 4.26 x 4.37 mm. The pour is 0.370 mm from the edge at the L8.2 corner and 0.40 mm elsewhere; 0.37 is used. C = 0.1852 x 12.662 + 0.0349 x 19.647 = 2.345 + 0.685 = **3.030 pF**. The model had 1.272 pF of lands, so the island adds **+1.758 pF** (the review estimated +1.6). |

V6, the match re-run (`rf_match.py`): S18 cut-out, final values, L9 13 nH, routed RF_LINK50 90.4 mm (90.419).

| return loss at J1 / gain to a tuner port, dB | 174 | 230 | 470 | 650 | 800 | 862 MHz | min 470-862 | min 174-230 |
|---|---|---|---|---|---|---|---|---|
| lands only (phase 3c), branch 60.2 | 12.00 / +11.1 | 8.80 / +10.7 | 11.03 / +8.1 | 12.34 / +5.5 | 13.63 / +3.7 | 13.46 / +2.7 | 10.03 (530) | 8.54 |
| **with the island (3.030 pF)**, branch 60.2 | 12.25 / +11.1 | 8.57 / +10.6 | 11.31 / +8.1 | 11.43 / +5.4 | 14.63 / +3.5 | 14.42 / +2.8 | **9.80 (560)** | **8.33** |
| with the island, branch 21.3 | 12.25 / +11.2 | 8.57 / +10.7 | 11.31 / +8.2 | 11.43 / +5.5 | 14.63 / +3.7 | 14.43 / +3.0 | 9.80 (560) | 8.33 |
| with the island, link + LNA_OUT + C9 = 96.2 | 12.02 / +11.1 | 8.78 / +10.6 | 11.33 / +8.1 | 12.80 / +5.3 | 17.87 / +3.5 | 16.38 / +2.8 | 10.21 (530) | 8.45 |

- **Gain change from the island:** 0.00 / -0.05 / 0.00 / -0.14 / -0.11 / +0.09 dB at the six frequencies.
- **Island sweep (min 470-862 / 174-230 MHz):** with +1.6 pF the run gives 9.83 / 8.35 dB, so the ruling's figures reproduce. The computed +1.758 pF gives **9.80 / 8.33**; +-10 % on it gives 9.87 / 8.37 to 9.73 / 8.29.
- **Link length (min 470-862 MHz, with the island):** 85.4 mm 9.47, 87.9 mm 9.62, 90.4 mm 9.80, 92.9 mm 10.01, 95.4 mm 10.16, 96.2 mm 10.21 dB.
- **L9 (min 470-862 / 174-230 MHz, with the island):**
  - at 90.4 mm: 10 nH 7.95 / 8.26, 11 nH 8.48 / 8.26, 12 nH 9.08 / 8.28, **13 nH 9.80 / 8.33**, 15 nH 10.48 / 8.29;
  - at 96.2 mm: 13 nH 10.21 / 8.45, 15 nH 11.63 / 8.40.
- **Tolerance run** (rf.md 7.4 method, 1000 runs, the model's seed, link 90.4 +-5 mm, island +-10 %), worst / 5 % point / median:
  - 470-862 MHz: **7.79** / 8.57 / 9.64 dB (lands only 7.76 / 8.83 / 9.89);
  - 174-230 MHz: **6.68** / 7.42 / 8.26 dB (lands only 7.17 / 7.62 / 8.45);
  - runs below the S24 first-article gate (8 / 7 dB): 3 / 4 of 1000 (lands only 2 / 0).

**Result:** L9 stays 13 nH, as ruled. For the reviewer, two points:
- With the island, 15 nH (same land, C98055) has the better UHF minimum (10.48 against 9.80 dB) for 0.04 dB less in band III. 15 nH remains the first tuning step at the first article.
- In band III the tolerance worst case is now below the 7 dB gate in 4 runs of 1000.

**Not changed:** no part value, no port, nothing outside x 9-20 / y 57-64 except the two C12 vias (0.10 mm). The front-end changes are at least 20 mm from x 40, the only edge of the front end that borders another block. GND vias 900 -> 906 (+2 exit, +4 fillers); the rest of the stitching count is unchanged. DRC 0 errors / 0 unconnected / 0 parity; region and net check PASS; stats PROBLEMS none (V1 closest TP406 12.264 mm, V3 0 below, V11 all strokes >= 0.15 mm). The build is deterministic: a second build gave the same board file (md5). The integration trial was not re-run this round.

Toolkit limits met in this round, worked around in my files (core untouched):
- stats has no check of the S26 ring. `rf.py` measures the ring and stops the build on a gap over 2.5 mm, and `rf_check.py` prints it.
- The exit vias and fillers go through `blk._try_vias` (private) after my own `keep_clear` filter, as before.
- Vias placed by hand keep the 0.13 mm router gap to lands by construction (the C12 pair).

## 0. What changed in this round (continuation after rulings B1-B10)

1. **B4, bottom-row branches.** The cell ports come from `floorplan.cell_port(k, 'RF_IN')` (no hand-computed
   formula any more): RF_T5 (180, 59), RF_T6 (140, 59), RF_T7 (100, 59), RF_T8 (60, 59). The eight lines keep
   their geometry exactly; only the nets and the star resistors behind them moved: the south-west slot (216
   degrees) now carries R18 / RF_T8 to (60, 59), 252 degrees R17 / RF_T7 to (100, 59), 288 degrees R16 / RF_T6 to
   (140, 59), 324 degrees R15 / RF_T5 to (180, 59). The bottom row is again the mirror of the top row about the
   spine centre (T1 / T8, T2 / T7, T3 / T6, T4 / T5 face each other), no line crosses another (smallest
   edge-to-edge distance between two different branches 1.675 mm), every end sits on its port (checked by
   `rf_check.py` against `floorplan.cell_port`). The PORTS direction is derived from `cell_port` (inverted:
   `cell_port` gives the way the line enters the cell).
2. **B7, test points.** TP407 (+5V_RF), TP421 (GND loop RH-5019, Place "RF front end") and TP406 (+5V5_PRE) are
   placed and connected in a column below the regulator group, labelled on silk (section 2.6).
3. **B1, rule file.** The rebuild under the new rule file (other-net vias count in "RF75 to other nets" /
   "RF75 to RF75", escape zone = courtyard + 1.0 mm) fired nothing: 0 errors before and after the changes above.
   The only non-GND vias of the block are the two +5V5_PRE power vias, 24.4 mm and more from any RF track;
   ESCAPE_U1 encloses no other-net copper closer to LNA_IN / LNA_OUT than the rule (stats: 0 waived rows). The
   900 GND vias all keep >= 0.405 mm edge to edge from every RF75 / RF50 track (measured, `rf_check.py`).
4. Stitching vias are now also kept out from under silkscreen text (labels and references), so no via sits
   under a printed character.
5. **Match re-run** with the routed RF_LINK50 (unchanged at 90.419 mm): identical figures, **L9 stays 13 nH**
   (section 6).

## 1. Result (last run, all numbers from that run)

| check | result |
|---|---|
| DRC, project rules (`standalone/rf/rf.kicad_dru` identical to `kicad/octotuner.kicad_dru`), schematic parity | **0 errors**, 0 unconnected items, 0 parity differences; 11 warnings: 9 `track_dangling` (the 8 branch ends at the cell RF ports and the +5V5_PRE L4 end at its port, all expected in standalone) and 2 `silk_edge_clearance` (J1 library silk outline on the board edge, accepted by B7) |
| region check / net check | PASS / PASS |
| `stats` | **PROBLEMS none** (phase 3d checks included: V1 closest part TP406 12.264 mm from y 105; V3 899 vias checked, 9 EP_VIAS exempt, 0 below 0.10 mm; V11 89 strokes, all >= 0.15 mm); RF75 336.784 mm, RF50 99.175 mm, all on F.Cu, widths 0.14 / 0.35 only, no via on any RF net; one net changes layer: +5V5_PRE (two 0.60 / 0.30 vias: FB402 and TP406); no Power neck-down; no net-tied copper; pin-escape zone ESCAPE_U1, 0 waived rows |
| router | 3 nets (+5V_RF 4.847 mm, +5V5_F 8.863 mm, GND 1.45 mm of the regulator group), all routed, 15.16 mm, 0 vias, 0.2 s |
| RF_LINK50 routed length | **90.4 mm** (90.419 mm; target 90, S25 window 85-100) |
| branch lengths | RF_T1 / T4 / T5 / T8 **60.233 mm**, RF_T2 / T3 / T6 / T7 **21.292 mm**, all <= 100 mm; T5 = T8 and T6 = T7 (B4) |
| branch ends (B4) | all eight at `floorplan.cell_port(k, 'RF_IN')`: PASS; no crossing (min 1.675 mm edge to edge, RF_T2 / RF_T3 at the star, equal by symmetry for RF_T6 / RF_T7) |
| L1 GND pour to RF tracks | 0.400-0.401 mm for every RF75 / RF50 track (RF_ANT 1.152 mm), measured on the fill |
| L1 GND pour to the nine cut-out lands | GDT1.1 0.75, R1.1 0.75, C1.1 0.75, C1.2 1.04, L9.1 1.15, L9.2 1.29, D1.1 0.65, R2.1 0.68, C2.1 0.66 mm (S1: >= 0.5) |
| L2 copper inside the cut-out / L3 copper under it | 0.000 mm2 / 41.028 of 41.028 mm2 (solid); J1 antipad: 0.000 mm2 on L2 and L3 |
| fences | largest spacing of GND vias beside every branch and the link (centre 0.5-2.0 mm from the line): 2.50 mm on every side of every line |
| vias beside RF tracks | 906 GND vias, nearest 0.405 mm edge to edge (RF_T2 / RF_T7 fence rows), none below 0.40 mm; 2 other-net vias, nearest 24.43 mm |
| S26 ring (V5) | 33 GND vias 0.325-0.609 mm outside the outline; largest gap along the outline 2.30 mm (RF_ANT entry); the row exit has a via 0.95 mm either side |
| total vias | 908 (906 x 0.45 / 0.20 GND, 2 x 0.60 / 0.30 +5V5_PRE) |
| integration trial (scratch board, real `layout.py` with blocks `cell` + `rf`, `--no-route`) | region / net check PASS, **0 errors**, 0 parity differences; RF_T1..RF_T8 complete from R11-R18 to C1101-C1801 (no unconnected item and no dangling end on any RF_Tk), i.e. the B4 ports meet the cells' RF_IN lines; the unconnected items there are the unrouted cell nets, the regulator nets (router off) and the parked USB / power parts |

## 2. Placement rationale

All coordinates are board mm (the block is instantiated once, unrotated, at the origin). Every position in
`rf.py` derives from five anchors: J1 contact (7.78, 52.5), protection row `PATH_Y` 60.90, LNA centre y 57.60,
star centre (120, 52.5), slot radius 1.95 mm; the rest is placed relative to pads.

### 2.1 Connector and protection

**J1** at (7.78, 52.5), rotation 0: footprint front face 7.78 mm in front of the contact, so the face lies on
the board edge x = 0 (rf.md 2.1 / 7.7-1: "board edge at or behind the body front face"); courtyard x 0.005-15.355.
RF_ANT leaves the contact in +y (inside the body recess, between the leg pairs) and runs straight down 5.4 mm
(pad edge 53.4 to tube land 58.8) to GDT1, as modelled (rf.md 7.1: 3.8 mm from the 5.0 mm antipad edge).

**Protection cluster** (rf.md 7.2, spec 02 rule 3): GDT1 rotation 180 at (5.55, 60.90), its courtyard touching
J1's; pad 1 (RF_ANT) directly under the contact, pad 2 (GND) towards the front leg pad 3 (0.8 mm gap, joined by
the L1 pour) with 4 GND vias beside it towards the edge. R1 (1206) hangs below the tube land, C1 (0805) continues
the row east. The lands of one net are joined by node copper as wide as the smaller land and short (ruling B6;
GDT1.1-C1.1 0.50 mm, GDT1.1-R1.1 0.525 mm, C1.2-L9.1 0.50 mm, L9.2-C2.1 0.44 mm; rf.md 7.2-5 asks <= 0.6).
L9 is in line with the path; the RF_B node is a cross: L9.2 west, C2.1 east, D1 above (clear of the J1
courtyard), R2 below.

### 2.2 High-pass, pad, LNA

Series parts C2 C3 R4 C4 on the row with touching courtyards, shunt parts at the nodes: L2 vertical **above**
the row at (16.20, 59.55) (phase 3d, V5: below the row it left no room for a ring via beside the row exit; at
right angles to L9), L3 horizontal above R4 at (18.60, 59.90) (at right angles to L2, bodies 1.50 mm apart),
D3 / R3 (DNP) below HPF_N2 (D3 at y 62.40), R5 (DNP) below ATT_N, L4 vertical with its pad 1 on the LNA_IN line (zero stub), R6 and C5 above
it (stabiliser, AN-60-064). Shunt inductors L2 / L3 / L4 alternate 90 degrees.

**U1 PGA-103+** rotation 90 at (25.45, 57.60): leads south, pin 1 west, pin 3 east, tab and the seven EP_VIAS
north. LNA_IN leaves pin 1 south and turns west; LNA_OUT leaves pin 3 south and turns east (rf.md 7.7-2,
spec 02 rule 5). A column of 5 GND vias at x 25.45, y 61.2-64.8 under pin 2 separates input and output
side; the input chain is west of it, the whole output / bias network east of x 27.9. The footprint's GND window
is the board L1 pour (solder-mask covered, pad 2 solid); two rule areas keep that pour 0.25 mm from lands 1 and 3
as the footprint description asks.

### 2.3 Bias network and RF regulator

**Bias network** (Mini-Circuits application circuit / spec 02 rule 5): L5 (0805 choke) vertical, its pad 1
on the LNA_OUT line; C9 (DC block) at the end of LNA_OUT; +5V_LNA bus 0.5 mm below the choke with C6 (100 p,
0.5 mm from the cold end of L5), C7 (100 n), C8 (10 u) on it in that order, then FB1 to +5V_RF.

**RF regulator** (ruling S8): U403 TLV76750 rotation 270 at (35.95, 68.20), OUT / SNS north towards FB1, IN / EN
south; C444 (100 n) at pin 1 and C443 (10 u) at pins 1/2, C442 (100 n) at pin 6 and C441 (10 u) beside it, FB402
below; capacitor bodies >= 1.0 mm from the WSON body (spec 05 4.6). Both EP_VIAS vias placed. +5V5_PRE arrives
on L4 from the port (38, 100) and comes up through one 0.60 / 0.30 via to FB402 pad 1. Every capacitor ground
land of the group has two GND vias. The U403 silk reference now sits west of the TP407 line (it lay on it).

### 2.4 Spine

RF_LINK50 runs from C9 pad 2 north, 1.4 mm past the spine centre, back to y = 52.5 at x 37.5 and along the spine
centre to the low-pass; the 1.4 mm excursion is the only detour and gives the S25 target length. Low-pass /
step right at the star: L6 (horizontal) - L7 (vertical) - L8 (horizontal, in the star's 180 degree slot),
1.5-1.6 mm between inductor bodies; C10, C11, C12 each with pad 1 on the line (zero stub) and two GND vias.

**Star** at (120, 52.5): ten radial 0402 slots at 36 degree pitch, pad-1 centres on a 1.95 mm radius, courtyards
touching. Slot assignment after ruling B4 (degrees, counter-clockwise from east):

| slot | 0 | 36 | 72 | 108 | 144 | 180 | 216 | 252 | 288 | 324 |
|---|---|---|---|---|---|---|---|---|---|---|
| part | R19 | R14 | R13 | R12 | R11 | L8 | **R18** | **R17** | **R16** | **R15** |
| net at pad 2 | GND | RF_T4 | RF_T3 | RF_T2 | RF_T1 | (LPF_2) | **RF_T8** | **RF_T7** | **RF_T6** | **RF_T5** |
| cell port | - | (180, 46) | (140, 46) | (100, 46) | (60, 46) | - | (60, 59) | (100, 59) | (140, 59) | (180, 59) |

(before B4 the four bottom slots held R15 / R16 / R17 / R18 in the order 216 / 252 / 288 / 324). The island is a
copper disc of **3.56 mm diameter** joined to the ten inner lands (fill 4.26 x 4.37 mm including the inner halves
of the pad-1 lands, 12.65 mm2; accepted by B7).

**Branches**: each leaves its resistor radially, bends (arc radius 3 mm at 36 degrees, 2 mm at 72 degrees) onto a
straight run parallel to the spine and bends (radius 2 mm, or 0.8 mm for the 1 mm approaches of the inner
cells) into the decreed cell port. Runs: T2 / T3 at y 47.0 and T7 / T6 at 58.0 (next to the cell edges, inner
cells), T1 / T4 at 49.0 and T8 / T5 at 56.0 (nearer the link, outer cells); the inner cells' lines turn off before
the outer lines pass under their ports, so no line crosses another. Equal treatment: same width, layer, bend
radii, pour gap and fence for all eight; lengths differ (21.292 / 60.233 mm), which spec 02 rule 7 and B7 allow.

### 2.5 Ground

Fence rows at y 46.30, 48.00, 50.75, 52.50 (corridor right of the star), 54.25, 57.00, 58.70, pitch 2.5 mm,
filtered so that no via comes within 0.40 mm (edge to edge) of an RF track or of a non-ground land; extra vias on
the outer side of every port bend; a fence on both sides of RF_LINK50 and LNA_OUT in the RF zone (offset 1.0 mm,
arc-aware); a 3 mm stitching grid over the rest of the RF zone, kept out of part courtyards, from under silk text,
5.0 mm from the mounting holes (4, 4) / (4, 101) and 4.5 mm from the fiducials (8, 12) / (8, 93). Counts: spine
rows 433, link fence 37, RF zone grid 341, cut-out ring 31 (25 on the walk, 2 at the row exit, 4 gap fillers;
V5), shunt / regulator / LNA / EP / test-loop vias 64.
Every shunt capacitor in the RF path has two GND vias at its ground land (R4).

### 2.6 Test points (ruling B7)

| ref | net | position (board mm) | pad | connection |
|---|---|---|---|---|
| TP407 | +5V_RF | (35.56, 81.28) | 1.5 mm round (TestPoint_Pad_D1.5mm) | 0.40 mm L1 track, 18.63 mm, from FB1 pad 1 (the +5V_RF side of the LNA bead) south, west of U403 / C442 / FB402 at x 33.8, into the pad from the north; 45 degree corners |
| TP421 | GND | (35.56, 86.36) | 3.8 x 2.0 mm (RH-5019 loop, C5199800, Place "RF front end") | L1 GND pour plus 3 GND vias 0.55 mm north and 3 south of the land with 0.30 mm straps |
| TP406 | +5V5_PRE | (35.56, 91.44) | 1.5 mm round | a 0.60 / 0.30 via on the +5V5_PRE L4 line at (38.0, 91.44) (the line is split there) and 1.69 mm of 0.50 mm L1 track into the pad |

- One column, 5.08 mm pitch, the scope ground loop in the middle: the probe reaches either rail pad 5.08 mm from
  the clip (spec 04 8 item 10: a ground pad within 10 mm of each). The column is derived from the FB402 anchor
  (2.4 mm west, 5.4 mm south) and snapped to the **2.54 mm board grid** (spec 05 7.1, bed of nails later), so the
  three parts are off the 0.05 mm placement grid (toolkit note, test pads only).
- Courtyards 2.29 mm apart, the nearest other part (FB402) 3.1 mm away; nothing taller than an 0805 within 5 mm
  (spec 05 7.1: >= 1.5 mm from part bodies). Every power track of the regulator group and the test-point feeds
  keeps >= 5.13 mm from every RF track. Free room x 24-39, y 78-96 as B7 says; nothing else of the block is
  there except stitching vias and the +5V5_PRE L4 line.
- Silk: reference and rail name right-justified left of each pad ("TP407 / +5V_RF", "TP421 / GND",
  "TP406 / +5V5_PRE"), 1.0 mm text, clear of the pad silk outline by >= 0.5 mm; no via under the text.
- TP406 and TP407 measure the regulator's input (after BUCK2, before FB402) and output (at the LNA bead): the
  PSRR / headroom measurement of S23 / S28 needs exactly these two plus a short ground.

### 2.7 Silkscreen

J1, U1, U403, L5 and the three test points have references on silk; "ANT 75R" label at J1; test-point labels as
above; pin-1 marks of U1 and U403 from the footprints; all 0402 / 0603 / 0805 / 1206 passives and GDT1 on F.Fab
only. No silk on pads (DRC).

## 3. The layer-2 cut-out (S1 / S18 / S26)

Unchanged: the union of the nine lands GDT1.1, R1.1, C1.1, C1.2, L9.1, L9.2, D1.1, R2.1, C2.1 and of the copper
joining them, each grown by 0.75 mm (square corners), cut on the C2 centre line (x 14.85). Outline bbox x
6.175-14.85, y 58.05-65.40, **41.03 mm2**; one rule area on In1.Cu only (copper pour forbidden). L3 is the
board's GND plane in the RF zone and is solid under the outline (measured 100 %); no via of another net within
the outline + 2 mm. On F.Cu a second rule area with the same outline, with the node copper as holes, keeps the
L1 ground pour out; around C2 pad 1 it extends 0.6 mm beyond the centre line so that the pour keeps >= 0.5 mm
(measured 0.66 mm) from that land. Phase 3d (V5): 31 vias placed by `cutout()` ring the outline (25 on a walk 0.55 mm
outside it, two at the row exit at (15.20, 59.95) / (15.20, 61.85), four gap fillers). Counting two other GND vias
of the block that fall in the band, 33 GND vias lie 0.325-0.609 mm outside the outline. The gaps along the outline are at most
2.30 mm, at the RF_ANT entry under the J1 courtyard; the build stops if any gap exceeds 2.5 mm. The ground lands D1.2 and R2.2 lie inside the outline: each has a
0.30 mm strap to two vias beyond the outline. J1 centre pin: 5.0 mm antipad (rule areas) on L2, L3, L4 and no L1
pour inside it (spec 05 2.6), measured 0.000 mm2 of plane copper inside on L2 and L3. J1 legs solid on L2
(local L2 zones, solid connection), thermal relief on L1 / L4 from the board planes (spec 05 4.4).

## 4. PORTS

Board coordinates (the block frame is the board frame). Every cell port comes from `floorplan.cell_port(k,
'RF_IN')`; `dir` is the way my track leaves the block.

| name | net | board x, y | layer | dir | to |
|---|---|---|---|---|---|
| RF_T1 | RF_T1 | 60.00, 46.00 | F.Cu | N | cell 1 RF_IN |
| RF_T2 | RF_T2 | 100.00, 46.00 | F.Cu | N | cell 2 RF_IN |
| RF_T3 | RF_T3 | 140.00, 46.00 | F.Cu | N | cell 3 RF_IN |
| RF_T4 | RF_T4 | 180.00, 46.00 | F.Cu | N | cell 4 RF_IN |
| RF_T5 | RF_T5 | **180.00, 59.00** | F.Cu | S | cell 5 RF_IN (B4: T5 at x 160-200) |
| RF_T6 | RF_T6 | **140.00, 59.00** | F.Cu | S | cell 6 RF_IN |
| RF_T7 | RF_T7 | **100.00, 59.00** | F.Cu | S | cell 7 RF_IN |
| RF_T8 | RF_T8 | **60.00, 59.00** | F.Cu | S | cell 8 RF_IN (B4: T8 at x 40-80) |
| +5V5_PRE | /Power/RF5V/+5V5_PRE | 38.00, 100.00 | B.Cu | E | power zone (BUCK2 output); my 0.50 mm L4 track ends here |

GND: board planes (L2 everywhere, L1 / L4 pours, L3 GND under both zones). The 50 ohm link (40, 52.5) is inside
this block (both zones are mine) and is not a port. +5V_RF stays inside the block. Nets that end at a port in
standalone: RF_T1..RF_T8 (cells) and +5V5_PRE (power); every other net of the block is complete inside it.

## 5. Critical nets

| net | class | layer | width mm | routed length mm | vias | from - to |
|---|---|---|---|---|---|---|
| /RF/RF_ANT | RF75 | F.Cu | 0.14 | 6.60 (5.4 land edge to land edge) | 0 | J1 contact - GDT1.1; then node copper GDT1.1 / C1.1 / R1.1 |
| /RF/RF_DCB, RF_B, HPF_N1, HPF_N2, ATT_N | RF75 | F.Cu | node copper (zones, B6) | lands + joins 0.33-0.525 mm long | 0 | land clusters, see 2.1 / 2.2 |
| /RF/LNA_IN | RF75 | F.Cu | 0.14 | 4.08 | 0 | C4.2 - over L4.1 - U1.1 (arc r 0.3) |
| /RF/LNA_OUT | RF50 | F.Cu | 0.35 | 4.81 | 0 | U1.3 - over L5.1 - C9.1 (arc r 0.5) |
| /RF/RF_LINK50 | RF50 | F.Cu | 0.35 | **90.42** | 0 | C9.2 - over C10.1 - L6.1; 5 arcs |
| /RF/LPF_1 | RF50 | F.Cu | 0.35 | 1.98 | 0 | L6.2 - over C11.1 - L7.1 |
| /RF/LPF_2 | RF50 | F.Cu | 0.35 | 1.98 | 0 | L7.2 - over C12.1 - L8.1 |
| /RF/RF_STAR | RF50 | F.Cu | island 3.56 mm disc | - | 0 | L8.2, R19.1, R11-R18 pad 1 |
| RF_T1 / RF_T4 | RF75 | F.Cu | 0.14 | 60.233 each | 0 | R11 / R14 pad 2 - (60, 46) / (180, 46); 2 arcs |
| RF_T2 / RF_T3 | RF75 | F.Cu | 0.14 | 21.292 each | 0 | R12 / R13 pad 2 - (100, 46) / (140, 46); 2 arcs |
| RF_T5 / RF_T8 | RF75 | F.Cu | 0.14 | 60.233 each | 0 | R15 / R18 pad 2 - (180, 59) / (60, 59); 2 arcs |
| RF_T6 / RF_T7 | RF75 | F.Cu | 0.14 | 21.292 each | 0 | R16 / R17 pad 2 - (140, 59) / (100, 59); 2 arcs |
| /RF/STAB_A, STAB_B | Default | F.Cu | 0.25 | 1.02 / 0.91 | 0 | L4.2-R6.1, R6.2-C5.1 |
| /RF/+5V_LNA | Power | F.Cu | 0.50 | 5.92 | 0 | L5.2 - C6 - C7 - C8 - FB1.2 (bus over the capacitor lands) |
| +5V_RF | Power | F.Cu | 0.30 (router) / 0.40 (TP407 line) | 4.85 (router) + 18.63 (to TP407) | 0 | FB1.1 - U403.1/2 - C444 - C443; FB1.1 - TP407 |
| /Power/RF5V/+5V5_F | Power | F.Cu | 0.30 (router; no neck-down needed at the 0.65 mm pitch WSON) | 8.86 | 0 | U403.4/6 - C441 / C442 - FB402.2 |
| /Power/RF5V/+5V5_PRE | Power | B.Cu + F.Cu | 0.50 | 22.85 on L4 + 1.21 (FB402) + 1.69 (TP406) on L1 | 2 (0.60 / 0.30) | port (38, 100) - TP406 via - FB402.1 |

Every corner of every RF net is an arc; the smallest angle between consecutive straight RF pieces is 180
degrees (no straight-to-straight corner exists). All RF nets stay on F.Cu over unbroken L2 (the only L2
openings under RF copper are the S1 / S18 cut-out and the J1 antipad).

## 6. RF_LINK50 length and the antenna match (rulings S25, B7)

Phase 3d (V6): the figures in this section count only the lands at the star. With the RF_STAR island copper
(3.030 pF), the current figures are in "Phase 3d fixes": 9.80 / 8.33 dB nominal and a tolerance worst case of
7.79 / 6.68 dB. This section is kept as the phase 3c record.

Routed: **RF_LINK50 90.4 mm** (90.419 mm, C9 pad 2 to L6 pad 1, centre line, arcs included; unchanged by this
round). The model puts C9 at the LNA; physically the LNA also sees LNA_OUT (4.8 mm) and C9 (about 1 mm) of 50 ohm
line, so 96.2 mm is reported as the upper bracket. `blocks/rf_match.py` re-run on the new board (imports
`antenna_match.py` unchanged; S18 cut-out, final values L9 13 nH, C2 22p, L2 = L3 30n, C3 10p, C4 47p):

| return loss at J1 / gain to a tuner port, dB | 174 | 230 | 470 | 650 | 800 | 862 MHz | min 470-862 | min 174-230 |
|---|---|---|---|---|---|---|---|---|
| rf.md 7.3 (85 mm link, 60 mm branch) | 12.2 / +11.2 | 8.6 / +10.7 | 11.0 / +8.1 | 11.3 / +5.5 | 11.9 / +3.7 | 11.4 / +2.7 | 9.72 (560) | 8.44 |
| as routed, link 90.4, branch 60.2 (longest) | 12.0 / +11.1 | 8.8 / +10.7 | 11.0 / +8.1 | 12.3 / +5.5 | 13.6 / +3.7 | 13.5 / +2.7 | **10.03 (530)** | **8.54** |
| as routed, link 90.4, branch 21.3 (shortest) | 12.0 / +11.2 | 8.8 / +10.8 | 11.0 / +8.2 | 12.3 / +5.7 | 13.6 / +3.8 | 13.5 / +2.9 | 10.03 (530) | 8.54 |
| link + LNA_OUT + C9 = 96.2, branch 60.2 | 11.8 / +11.1 | 9.0 / +10.7 | 11.1 / +8.1 | 13.9 / +5.4 | 16.2 / +3.6 | 16.0 / +2.7 | 10.45 (530) | 8.67 |

Minimum return loss 470-862 MHz against link length: 85.4 mm 9.75, 87.9 mm 9.89, 90.4 mm 10.03, 92.9 mm 10.19,
95.4 mm 10.38, 96.2 mm 10.45 dB. Tolerance run as rf.md 7.4 (1000 runs, link 90.4 +-5 mm): 470-862 MHz worst
7.76 dB, 5 % point 8.83 dB, median 9.89 dB; 174-230 MHz worst 7.17, 5 % point 7.62, median 8.45 dB (first-article
gate S24: >= 8 / >= 7 dB).

L9 sweep at the routed length (minimum return loss 470-862 / 174-230 MHz): at 90.4 mm 10 nH 8.20 / 8.48,
11 nH 8.73 / 8.47, 12 nH 9.32 / 8.49, **13 nH 10.03 / 8.54**, 15 nH 9.91 / 8.50; at 96.2 mm 13 nH 10.45 / 8.67,
15 nH 11.39 / 8.61.

**Result: the numbers did not change, L9 stays 13 nH** (as ruled in section 11); 15 nH (C98055, same land) remains
the first tuning step at the first article. The B4 re-assignment changes no length the model uses (the shortest
and longest branch are still 21.3 / 60.2 mm). No value was changed.

## 7. Left for the integrator

1. Route +5V5_PRE from BUCK2 (power zone) to the port (38.0, 100.0) on L4, 0.50 mm (120 mA max), as a
   continuation of my L4 track (it ends there; L3 below is GND in the RF zone, +3V3 in strip B). The net is
   open on the full board until then.
2. The cells continue RF_T1..8 from the ports with 0.14 mm on L1 (their ring gap x 18.5-21.5 local). Proven on a
   scratch board with the real `layout.py` (blocks `cell` + `rf`): every RF_Tk is complete and DRC has 0 errors
   at the eight joins. My fence rows end 0.075 mm inside the spine edge (via edge at y 46.075 / 58.925) next to
   the cell rings (GND).
3. **TP406, TP407 and TP421 are placed by this block** (ruling B7). The power block must not place them (its own
   test points TP401-TP405, TP408-TP412 and the other ground loops are unaffected).
4. Mounting holes H401 (4, 4), H403 (4, 101) and fiducials FID401 (8, 12), FID403 (8, 93) are placed by
   `layout.py`; my vias keep 5.0 mm / 4.5 mm from their centres (no DRC item on the trial board).

## 8. Deviations and items for the reviewer

Accepted by ruling B7 (unchanged, listed for completeness): J1 off the 0.05 mm grid with its library silk on the
edge (2 `silk_edge_clearance` warnings); SMT parts within 3 mm of J1's legs; C1's own 0805 land gap 0.91 mm
(RF_ANT to C1 pad 2, the nearest non-GND copper to RF_ANT); star island 3.56 mm; the 1.4 mm RF_LINK50 excursion;
unequal branch lengths. Node copper as small zones (B6).

New or still open in this round:

1. **Test points off the 0.05 mm grid** (TP406 / TP407 / TP421 at x 35.56, y 81.28 / 86.36 / 91.44): spec 05 7.1
   asks for the 2.54 mm grid where the layout allows; the 0.05 mm grid rule of the brief is for 0402 parts. Three
   toolkit notes "placed off the 0.05 mm grid" result.
2. **TP407 line length** 18.63 mm of 0.40 mm on L1 from FB1 pad 1: a DC test lead on the LNA supply side of the
   bead, after C443 / C444 and before FB1 / C6-C8 filter the LNA's bias. It runs only over solid L2 / L3 GND, more
   than 5 mm from any RF track (nearest: LNA_OUT, 5.13 mm edge to edge, measured). The router's +5V_RF trunk from
   U403 OUT now joins this line 1.7 mm (along the line) from the centre of FB1 pad 1, a T-junction on its first
   diagonal, so FB1 is fed through those 1.7 mm of 0.40 mm track; the SNS pin is joined to OUT at the pins
   (unchanged from the accepted round).
3. **TP406 via on the +5V5_PRE L4 line**: the line is split at (38.0, 91.44); one 0.60 / 0.30 via, 1.69 mm of
   0.50 mm on L1.
4. **Toolkit limits met and worked around in my files (core untouched)**: `floorplan.cell_port()` returns the
   direction in which the line enters the cell, so `rf.py` inverts it for its own PORTS; `ZONE.SetOutline` takes
   ownership of a Python object - the rule area's outline is filled in place; `blk.keepout` has no holes and rule
   areas cannot be limited to one net - the L1 no-pour area is built with holes through pcbnew; `blk.fence` /
   `blk.stitch` place vias at DRC clearance (0.15 mm) beside RF tracks and under silk text - candidates are
   filtered in `rf.py` (`keep_clear`: 0.40 mm from RF tracks, courtyards, zones, holes, fiducials, silk text) and
   handed to `blk._try_vias` (a private method); `blk.track(corner='arc')` has one radius for all corners -
   `smooth()` fillets each corner with its own radius; `blk.place(ref_text='silk')` keeps the library position
   and centre justification of the reference - `rf.py` moves it and sets right justification through pcbnew.
5. **Not verified**: the F connector underside recess for the RF_ANT track (rf.md 8, UNVERIFIED, inherited);
   the land model of the match is the RF author's 2-D estimate (+-25 %); the 0.30 / 0.40 mm +5V_RF / +5V5_F
   tracks carry 120 mA (computed adequate, not measured); the full board with all four blocks has not been
   built here (USB and power blocks are being brought up by their authors; the trial used `cell` + `rf` without
   the router).

What a reviewer should look at: the star slot table (2.4) against the netlist (R1k pad 2 = RF_Tk) and against the
cell ports of `python3 -m octopcb.build floorplan`; `render/rf_star_silkfab.png` and `render/rf_routes.png` for the
mirrored branch pattern; `render/rf_testpoints_silkcu.png` for the test-point column, its labels and the TP407 /
TP406 feeds; the `rf_check.py` lines "ruling B4" (ports, spacing), "vias beside RF tracks" and "ruling B7".
