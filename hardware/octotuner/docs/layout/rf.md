# Layout: RF front end and RF spine (block `rf`)

Zones (ARCHITECTURE 7.1): RF front end x 0-40 / y 0-105 and RF spine x 40-200 / y 46-59, one L-shaped
block region. Rulings applied: R4, S1, S8, S18, S19, S20, S24, S25, S26, M2, L2, L3.

| file | what |
|---|---|
| `design/pcb/blocks/rf.py` | the block: placement, RF waypoints, node copper, cut-out, regulator group, fences, stitching |
| `design/pcb/blocks/rf_check.py` | measurements DRC cannot make (pour gaps at RF copper, RF_ANT clearance, cut-out, fences, lengths, corners); `--render` writes the silk + fab views |
| `design/pcb/blocks/rf_match.py` | re-run of `design/standalone/rf/tools/antenna_match.py` with the routed lengths (imports the model, changes nothing, writes nothing) |
| `design/pcb/standalone/rf/` | generated standalone board, DRC / stats reports, `render/` images (not for commit, ruling L7) |

Reproduce (from `design/pcb`, about 11 s for the build):

```
python3 -m octopcb.build standalone rf
python3 blocks/rf_check.py --render
python3 blocks/rf_match.py
```

Nothing was committed; the schematic, the netlist, the toolkit and `kicad/octotuner.kicad_pcb` were not touched.
A trial of the real `layout.py` (blocks `cell`, `usb`, `power` do not exist yet) was built into a scratch
directory with `--board`: region check PASS, net check PASS, DRC 0 errors, 0 parity differences (the
unconnected items there are the 905 parked parts of the other blocks).

## 1. Result

| check | result (last run) |
|---|---|
| DRC, project rules, schematic parity | **0 errors**, 0 unconnected items, 0 parity differences; 11 warnings: 9 `track_dangling` (the 8 branch ends at the cell RF ports and the +5V5_PRE end at its port, all expected in standalone) and 2 `silk_edge_clearance` (J1 library silk outline on the board edge, see 8) |
| region check / net check | PASS / PASS |
| `stats` | PROBLEMS none; RF75 336.784 mm, RF50 98.825 mm, all on F.Cu, widths 0.14 / 0.35 only, no via on any RF net; one net changes layer: +5V5_PRE (one 0.60 / 0.30 via); no Power neck-down, no net-tied copper; pin-escape area ESCAPE_U1, 0 waived pairs |
| router | 3 nets (+5V_RF, +5V5_F, GND of the regulator group), all routed, 15.7 mm, 0 vias, 0.15 s |
| RF_LINK50 routed length | **90.4 mm** (90.419 mm; target 90, S25 window 85-100) |
| branch lengths | RF_T1 / T4 / T5 / T8 **60.2 mm**, RF_T2 / T3 / T6 / T7 **21.3 mm** (60.233 / 21.292 mm), all <= 100 mm |
| L1 GND pour to RF tracks | 0.400-0.401 mm for every RF75 / RF50 track (RF_ANT 1.152 mm), measured on the fill |
| L1 GND pour to the nine cut-out lands | GDT1.1 0.75, R1.1 0.75, C1.1 0.75, C1.2 1.04, L9.1 1.15, L9.2 1.29, D1.1 0.65, R2.1 0.68, C2.1 0.66 mm (S1: >= 0.5) |
| L2 copper inside the cut-out / L3 copper under it | 0.000 mm2 / 41.028 of 41.028 mm2 (solid) |
| fences | largest spacing of GND vias beside every branch and the link (centre 0.5-2.0 mm from the line): 2.50 mm on every side of every line |
| total vias | 908 (907 x 0.45 / 0.20 GND, 1 x 0.60 / 0.30 +5V5_PRE) |

## 2. Placement rationale

All coordinates are board mm (the block is instantiated once, unrotated, at the origin). Every position in
`rf.py` derives from five anchors: J1 contact (7.78, 52.5), protection row `PATH_Y` 60.90, LNA centre y 57.60,
star centre (120, 52.5), slot radius 1.95 mm; the rest is placed relative to pads.

**J1** at (7.78, 52.5), rotation 0: footprint front face 7.78 mm in front of the contact, so the face lies on
the board edge x = 0 (rf.md 2.1 / 7.7-1: "board edge at or behind the body front face"); courtyard x 0.005-15.355.
RF_ANT leaves the contact in +y (inside the body recess, between the leg pairs) and runs straight down 5.4 mm
(pad edge 53.4 to tube land 58.8) to GDT1, as modelled (rf.md 7.1: 3.8 mm from the 5.0 mm antipad edge).

**Protection cluster** (rf.md 7.2, spec 02 rule 3): GDT1 rotation 180 at (5.55, 60.90), its courtyard touching
J1's; pad 1 (RF_ANT) directly under the contact, pad 2 (GND) towards the front leg pad 3 (0.8 mm gap, joined by
the L1 pour) with 4 GND vias beside it towards the edge. R1 (1206) hangs below the tube land, C1 (0805) continues
the row east. The lands of one net are joined by copper as wide as the smaller land and short
(GDT1.1-C1.1 0.50 mm, GDT1.1-R1.1 0.525 mm, C1.2-L9.1 0.50 mm, L9.2-C2.1 0.44 mm; rf.md 7.2-5 asks <= 0.6).
L9 is in line with the path; the RF_B node is a cross: L9.2 west, C2.1 east, D1 above (clear of the J1
courtyard), R2 below.

**High-pass and pad** on the same row, series parts C2 C3 R4 C4 with touching courtyards, shunt parts at the
nodes: L2 vertical below (at right angles to L9, 2.0 mm from it), L3 horizontal above (at right angles to L2,
2.2 mm away), D3 / R3 (DNP) below HPF_N2, R5 (DNP) below ATT_N, L4 vertical with its pad 1 on the LNA_IN line
(zero stub), R6 and C5 above it (stabiliser, AN-60-064). Shunt inductors L2 / L3 / L4 alternate 90 degrees.

**U1 PGA-103+** rotation 90 at (25.45, 57.60): leads south, pin 1 west, pin 3 east, tab and the seven EP_VIAS
north. LNA_IN leaves pin 1 south and turns west; LNA_OUT leaves pin 3 south and turns east (rf.md 7.7-2,
spec 02 rule 5). A column of 5 GND vias at x 25.45, y 61.2-64.8 under pin 2 separates input and output
side; the input chain is west of it, the whole output / bias network east of x 27.9 (>= 3 mm from LNA_IN copper,
except the pin lands themselves, 2.29 mm apart by the package). The footprint's GND window is the board L1
pour (solder-mask covered, pad 2 solid); two rule areas keep that pour 0.25 mm from lands 1 and 3 as the
footprint description asks.

**Bias network** (Mini-Circuits application circuit / spec 02 rule 5): L5 (0805 choke) vertical, its pad 1
on the LNA_OUT line; C9 (DC block) at the end of LNA_OUT; +5V_LNA bus 0.5 mm below the choke with C6 (100 p,
0.5 mm from the cold end of L5), C7 (100 n), C8 (10 u) on it in that order, then FB1 to +5V_RF.

**RF regulator** (ruling S8, task decision): U403 TLV76750 rotation 270 at (35.95, 68.20), OUT / SNS north
towards FB1, IN / EN south; C444 (100 n) at pin 1 and C443 (10 u) at pins 1/2, C442 (100 n) at pin 6 and
C441 (10 u) beside it, FB402 below; capacitor bodies >= 1.0 mm from the WSON body (spec 05 4.6). Both EP_VIAS
vias placed. +5V5_PRE arrives on L4 from the port (38, 100) and comes up through one 0.60 / 0.30 via to FB402
pad 1. Every capacitor ground land of the group has two GND vias.

**Spine**: RF_LINK50 runs from C9 pad 2 north, 1.4 mm past the spine centre, back to y = 52.5 at x 37.5 and
along the spine centre to the low-pass; the 1.4 mm excursion is the only detour and gives the S25 target
length (2.8 mm of extra line). Low-pass / step right at the star: L6 (horizontal) - L7 (vertical) - L8
(horizontal, in the star's 180 degree slot), 1.5-1.6 mm between inductor bodies; C10, C11, C12 each with pad 1
on the line (zero stub) and two GND vias. RF50 node lines are 0.35 mm tracks.

**Star** at (120, 52.5): ten radial 0402 slots at 36 degree pitch, pad-1 centres on a 1.95 mm radius,
courtyards touching: R19 at 0, R14 36, R13 72, R12 108, R11 144, L8 180, R15 216, R16 252, R17 288, R18 324
degrees. The island is a copper disc of **3.56 mm diameter** joined to the ten inner lands (fill extent
4.26 x 4.37 mm including the inner halves of the pad-1 lands, 12.65 mm2). This is the smallest star the ten
footprints allow: with 36 degree slots the courtyards of two neighbouring 0402s touch at a pad-1 radius of
1.85 mm; 1.95 mm leaves the 0.05 mm grid its tolerance. The adjacent RF_Tk tracks leave their resistors 1.8 mm
apart (RF75-to-RF75 rule 1.5 mm).

**Branches**: each leaves its resistor radially, bends (arc radius 3 mm at 36 degrees, 2 mm at 72 degrees)
onto a straight run parallel to the spine and bends (radius 2 mm, or 0.8 mm for the 1 mm approaches of T2 / T3
/ T6 / T7) into the decreed cell port. Runs: T2 / T3 at y 47.0 and T6 / T7 at 58.0 (next to the cell edges),
T1 / T4 at 49.0 and T5 / T8 at 56.0 (nearer the link); the inner cells' lines turn off before the outer lines
pass under their ports, so no line crosses another. Equal treatment: same width, layer, bend radii, pour gap
and fence for all eight; lengths differ (21.3 / 60.2 mm), which spec 02 rule 7 allows (the source-terminated
star does not need equal lengths).

**Ground**: fence rows at y 46.30, 48.00, 50.75, 52.50 (corridor right of the star), 54.25, 57.00, 58.70,
pitch 2.5 mm, filtered so that no via comes within 0.40 mm (edge to edge) of an RF track or within 0.40 mm of a
non-ground land; extra vias on the outer side of every port bend; a fence on both sides of RF_LINK50 and LNA_OUT
in the RF zone (offset 1.0 mm, arc-aware); a 3 mm stitching grid over the rest of the RF zone, kept out of
part courtyards, 5.0 mm from the mounting holes (4, 4) / (4, 101) and 4.5 mm from the fiducials (8, 12) /
(8, 93). Counts: spine rows 433, link fence 38, RF zone grid 352, cut-out ring 25.

**Silkscreen**: J1, U1, U403, L5 references on silk; "ANT 75R" label at J1; pin-1 marks of U1 and U403 from
the footprints; all 0402 / 0603 / 0805 / 1206 passives and GDT1 on F.Fab only. No silk on pads (DRC).

## 3. The layer-2 cut-out (S1 / S18 / S26)

Built exactly as rf.md 7.2: the union of the nine lands GDT1.1, R1.1, C1.1, C1.2, L9.1, L9.2, D1.1, R2.1, C2.1
and of the copper joining them, each grown by 0.75 mm (square corners), cut on the C2 centre line (x 14.85).
Outline bbox x 6.175-14.85, y 58.05-65.40, **41.03 mm2**; one rule area on In1.Cu only (copper pour
forbidden). L3 is the board's GND plane in the RF zone and is solid under the outline (measured 100 %); no
via of another net within the outline + 2 mm. On F.Cu a second rule area with the same outline, with the node
copper as holes, keeps the L1 ground pour out (rule areas cannot be limited to one net); around C2 pad 1 it
extends 0.6 mm beyond the centre line so that the pour keeps >= 0.5 mm (measured 0.66 mm) from that land.
25 GND vias ring the outline 0.55 mm outside it, pitch <= 2.5 mm, except where the RF_ANT line enters and the
row leaves. The ground lands D1.2 and R2.2 lie inside the outline: each has a 0.30 mm strap to two vias beyond
the outline. J1 centre pin: 5.0 mm antipad (rule areas) on L2, L3, L4 and no L1 pour inside it (spec 05 2.6),
measured 0.000 mm2 of plane copper inside on L2 and L3. J1 legs solid on L2 (local L2 zones, solid
connection), thermal relief on L1 / L4 from the board planes (spec 05 4.4).

## 4. PORTS

| name | net | board x, y | layer | dir | to |
|---|---|---|---|---|---|
| RF_T1 | RF_T1 | 60.00, 46.00 | F.Cu | N | cell 1 RF_IN (local 20, 33) |
| RF_T2 | RF_T2 | 100.00, 46.00 | F.Cu | N | cell 2 RF_IN |
| RF_T3 | RF_T3 | 140.00, 46.00 | F.Cu | N | cell 3 RF_IN |
| RF_T4 | RF_T4 | 180.00, 46.00 | F.Cu | N | cell 4 RF_IN |
| RF_T5 | RF_T5 | 60.00, 59.00 | F.Cu | S | cell 5 RF_IN (rotated cell: local (20, 33) -> (40 (k-4) + 20, 59), checked against the 7.2 transform) |
| RF_T6 | RF_T6 | 100.00, 59.00 | F.Cu | S | cell 6 RF_IN |
| RF_T7 | RF_T7 | 140.00, 59.00 | F.Cu | S | cell 7 RF_IN |
| RF_T8 | RF_T8 | 180.00, 59.00 | F.Cu | S | cell 8 RF_IN |
| +5V5_PRE | /Power/RF5V/+5V5_PRE | 38.00, 100.00 | B.Cu | E | power zone (BUCK2 output); my L4 track (0.50 mm) ends here |

GND: board planes (L2 everywhere, L1 / L4 pours, L3 GND under both zones). The 50 ohm link (40, 52.5) is
inside this block (both zones are mine) and is not a port. +5V_RF stays inside the block.

## 5. Critical nets

| net | class | layer | width mm | routed length mm | vias | from - to |
|---|---|---|---|---|---|---|
| /RF/RF_ANT | RF75 | F.Cu | 0.14 | 6.60 (5.4 land edge to land edge) | 0 | J1 contact - GDT1.1; then node copper GDT1.1 / C1.1 / R1.1 |
| /RF/RF_DCB, RF_B, HPF_N1, HPF_N2, ATT_N | RF75 | F.Cu | node copper (zones) | lands + joins 0.33-0.525 mm long | 0 | land clusters, see 2 |
| /RF/LNA_IN | RF75 | F.Cu | 0.14 | 4.08 | 0 | C4.2 - over L4.1 - U1.1 (arc r 0.3) |
| /RF/LNA_OUT | RF50 | F.Cu | 0.35 | 4.81 | 0 | U1.3 - over L5.1 - C9.1 (arc r 0.5) |
| /RF/RF_LINK50 | RF50 | F.Cu | 0.35 | **90.42** | 0 | C9.2 - over C10.1 - L6.1; 5 arcs |
| /RF/LPF_1 | RF50 | F.Cu | 0.35 | 1.98 | 0 | L6.2 - over C11.1 - L7.1 |
| /RF/LPF_2 | RF50 | F.Cu | 0.35 | 1.98 | 0 | L7.2 - over C12.1 - L8.1 |
| /RF/RF_STAR | RF50 | F.Cu | island 3.56 mm disc | - | 0 | L8.2, R19.1, R11-R18 pad 1 |
| RF_T1 / RF_T4 / RF_T5 / RF_T8 | RF75 | F.Cu | 0.14 | 60.23 each | 0 | R11 / R14 / R15 / R18 pad 2 - port; 2 arcs |
| RF_T2 / RF_T3 / RF_T6 / RF_T7 | RF75 | F.Cu | 0.14 | 21.29 each | 0 | R12 / R13 / R16 / R17 pad 2 - port; 2 arcs |
| /RF/STAB_A, STAB_B | Default | F.Cu | 0.25 | 1.02 / 0.91 | 0 | L4.2-R6.1, R6.2-C5.1 |
| /RF/+5V_LNA | Power | F.Cu | 0.50 | 5.92 | 0 | L5.2 - C6 - C7 - C8 - FB1.2 (bus over the capacitor lands) |
| +5V_RF / /Power/RF5V/+5V5_F | Power | F.Cu | 0.30 (router; no neck-down needed at the 0.65 mm pitch WSON) | 5.37 / 8.86 | 0 | FB1.1 - C443 / C444 - U403.1/2; U403.4/6 - C441 / C442 - FB402.2 |
| /Power/RF5V/+5V5_PRE | Power | B.Cu + F.Cu | 0.50 | 22.85 on L4 + 1.21 on L1 | 1 (0.60 / 0.30) | port (38, 100) - FB402.1 |

Every corner of every RF net is an arc; the smallest angle between consecutive straight RF pieces is 180
degrees (no straight-to-straight corner exists). All RF nets stay on F.Cu over unbroken L2 (the only L2
openings under RF copper are the S1 / S18 cut-out and the J1 antipad).

## 6. RF_LINK50 length and the antenna match (ruling S25)

Routed: **RF_LINK50 90.4 mm** (C9 pad 2 to L6 pad 1, centre line, arcs included). The model puts C9 at the
LNA; physically the LNA also sees LNA_OUT (4.8 mm) and C9 (about 1 mm) of 50 ohm line, so 96.2 mm is reported
as the upper bracket. `blocks/rf_match.py` (imports `antenna_match.py` unchanged; S18 cut-out, final values
L9 13 nH, C2 22p, L2 = L3 30n, C3 10p, C4 47p):

| return loss at J1 / gain to a tuner port, dB | 174 | 230 | 470 | 650 | 800 | 862 MHz | min 470-862 | min 174-230 |
|---|---|---|---|---|---|---|---|---|
| rf.md 7.3 (85 mm link, 60 mm branch) | 12.2 / +11.2 | 8.6 / +10.7 | 11.0 / +8.1 | 11.3 / +5.5 | 11.9 / +3.7 | 11.4 / +2.7 | 9.72 (560) | 8.44 |
| as routed, link 90.4, branch 60.2 (longest) | 12.0 / +11.1 | 8.8 / +10.7 | 11.0 / +8.1 | 12.3 / +5.5 | 13.6 / +3.7 | 13.5 / +2.7 | **10.03 (530)** | **8.54** |
| as routed, link 90.4, branch 21.3 (shortest) | 12.0 / +11.2 | 8.8 / +10.8 | 11.0 / +8.2 | 12.3 / +5.7 | 13.6 / +3.8 | 13.5 / +2.9 | 10.03 (530) | 8.54 |
| link + LNA_OUT + C9 = 96.2, branch 60.2 | 11.8 / +11.1 | 9.0 / +10.7 | 11.1 / +8.1 | 13.9 / +5.4 | 16.2 / +3.6 | 16.0 / +2.7 | 10.45 (530) | 8.67 |

Minimum return loss 470-862 MHz against link length: 85.4 mm 9.75, 87.9 mm 9.89, 90.4 mm 10.03, 92.9 mm 10.19,
95.4 mm 10.38 dB. Tolerance run as rf.md 7.4 (1000 runs, link 90.4 +-5 mm): 470-862 MHz worst 7.76 dB,
5 % point 8.83 dB, median 9.89 dB; 174-230 MHz worst 7.17, 5 % point 7.62, median 8.45 dB (first-article
gate S24: >= 8 / >= 7 dB).

L9 sweep at the routed length (minimum return loss 470-862 / 174-230 MHz): at 90.4 mm 10 nH 8.20 / 8.48,
11 nH 8.73 / 8.47, 12 nH 9.32 / 8.49, **13 nH 10.03 / 8.54**, 15 nH 9.91 / 8.50; at 96.2 mm 13 nH 10.45 / 8.67,
15 nH 11.39 / 8.61.

**Proposal (no value changed):** keep L9 = 13 nH; it is the best stocked value for the link as modelled, and
the layout gains 0.3 dB of nominal UHF return loss over rf.md 7.3 (10.0 against 9.7 dB). If the first-article
sweep shows that the effective line is the longer bracket (LNA_OUT counted), 15 nH (C98055, same land) is
worth about +0.9 dB nominal and is the first tuning step. A re-pick of C10 / L6 / C11 / L7 / C12 / L8 for a
more robust match (S25 allows it) was not attempted here.

## 7. Left for the integrator

1. Route +5V5_PRE from BUCK2 (power zone) to the port (38.0, 100.0) on L4, 0.50 mm (120 mA max), as a
   continuation of my L4 track (it ends there; L3 below is GND in the RF zone, +3V3 in strip B). The net is
   open on the full board until then.
2. The cells must continue RF_T1..8 from the ports with 0.14 mm on L1 (their ring gap x 18.5-21.5 local);
   my fence rows end 0.075 mm inside the spine edge (via edge at y 46.075 / 58.925) next to the cell rings
   (GND), which is clearance-free for the same net.
3. Test points of the power sheet that belong to this area are not placed (not assigned to this block):
   TP407 (+5V_RF), TP406 (+5V5_PRE) and the ground loop TP421 ("Place: RF front end"). Free room for them: RF
   zone x 24-39, y 78-96 (no copper but stitching); TP407 can be joined to C443 pad 1 by a short L1 track,
   TP406 to the +5V5_PRE L4 track by a via.
4. Mounting holes H401 (4, 4), H403 (4, 101) and fiducials FID401 (8, 12), FID403 (8, 93) are placed by
   `layout.py`; my vias keep 5.0 mm / 4.5 mm from their centres. On the trial board no DRC item resulted.

## 8. Deviations and items for the reviewer

1. **RF node copper as small zones, not tracks.** An RF75 track must be exactly 0.14 mm wide and keep 1.5 mm
   from any other RF75 net's track; in a ladder of 0402 parts the two neighbouring nodes of a series part are
   1 mm apart, so no track-built ladder can pass DRC, and rf.md 7.2-5 asks for joins "as wide as the smaller
   land" anyway. Each node (RF_ANT, RF_DCB, RF_B, HPF_N1, HPF_N2, ATT_N, RF_STAR) is one F.Cu zone (priority
   20+, clearance 0.40 mm, solid) covering exactly its lands and the joins. The L1 pour keeps 0.40 mm from
   them (0.75 mm inside the cut-out). Tracks are used where a line is meant.
2. **J1 off the 0.05 mm grid** (x = 7.78) so that the body front face is exactly on the board edge. Its
   library silk outline therefore touches the edge: 2 `silk_edge_clearance` warnings (the fab clips silk at the
   edge; reshaping the silk on the board turns into `lib_footprint_mismatch`, so the library outline is kept).
3. **SMT parts within 3 mm of J1's through-hole legs** (spec 05 4.4 item 1): GDT1 pad 2 is 0.8 mm from leg
   pad 3 and the protection row runs 1.6-2.7 mm from leg pad 4 (D1 1.6, C1 2.2, L9 2.7 mm), because spec 02
   rule 3 wants the tube's ground land straight on the leg copper and rf.md 7.1 models a 5.4 mm exit track.
   The legs are soldered from L4.
4. **RF_ANT to C1 pad 2: 0.91 mm** (spec 02 rule 3: >= 1.0 mm except ground). This is the land gap of C1's own
   0805 footprint (the 1 kV DC block between RF_ANT and RF_DCB); everything else is >= 1.0 mm or ground.
5. **Star island 3.56 mm diameter** (spec 02 rule 6 / sheet note: <= 3 mm): ten 0402 parts at 36 degrees
   need a 1.85 mm pad-1 radius before their courtyards touch. With 8 resistor slots only (L8 / R19 elsewhere)
   the island would shrink to about 2.9 mm, but L8 and R19 would then need copper arms to reach it.
6. **RF_LINK50 excursion**: 1.4 mm north of the spine centre for 5 mm in the RF zone, the only detour, to
   reach 90 mm (S25). Without it the line is 87.6 mm.
7. **Vias under part bodies**: the cut-out ring has GND vias under the GDT1 body (between its lands) and under
   R1's body, where the outline runs; the ordinary stitching is kept out of all courtyards.
8. **LNA input / output separation**: the pin lands are 2.29 mm apart by the package; spec 02 rule 5's 3 mm
   applies to the rest of the output network and is met (L5 land 4.19 mm from the LNA_IN line).
9. **C443** (10 u, "at pins 1/2") sits 1.6 mm beside C444 rather than in front of pin 2: the WSON body rule
   (1.0 mm) and the 0805 size leave no room in front of pins 1-2 next to C444.
10. **Toolkit limits met and worked around (core untouched)**: `ZONE.SetOutline` takes ownership of a Python
    object (crash later in the region check) - the rule area's outline is filled in place; `blk.keepout` has no
    holes and rule areas cannot be limited to one net - the L1 no-pour area is built with holes through pcbnew;
    `blk.fence` / `blk.stitch` place vias at DRC clearance (0.15 mm) beside RF tracks - candidates are filtered
    in `rf.py` (`keep_clear`, 0.40 mm, plus courtyards, zones, holes, fiducials) and handed to `blk._try_vias`
    (a private method); `blk.track(corner='arc')` has one radius for all corners - `smooth()` fillets each corner
    with its own radius.
11. **Not verified**: the F connector underside recess for the RF_ANT track (rf.md 8, UNVERIFIED, inherited);
    the land model of the match is the RF author's 2-D estimate (+-25 %); the router's 0.30 mm +5V_RF /
    +5V5_F tracks carry 120 mA (computed adequate, not measured); the full board with the other blocks has not
    been built (they do not exist yet).
