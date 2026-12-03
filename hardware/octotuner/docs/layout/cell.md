# Layout: tuner cell (block `cell`)

Zone (ARCHITECTURE 7.1 / 7.2): one 40 x 33 mm cell, laid out once for cell 1 in the cell-local frame
(x 0..40, y 0..33 down, y = 0 the USB edge, y = 33 the spine edge) and replicated by the toolkit to
the eight positions (top row as drawn; bottom row rotated 180 degrees, ruling S9, at the positions of
ruling B4: T5 at x 160-200 ... T8 at x 40-80). Rulings applied: S9, T9, L2, L3, L6, L7, M2, B1, B4 and
B8 (section 2) and, in phase 3d, V3, V7, V9, V10, V13 and V15 (section 10, which supersedes the older
sections where they differ).

| file | what |
|---|---|
| `design/pcb/blocks/cell.py` | the block: NAME / REGION / PORTS, placement call, silk reference positions, EP vias, T9 ring, keep-outs, crystal guard and RF fence, router call |
| `design/pcb/blocks/cell_geo.py` | placement table (anchors: RTL2832U centre (19.20, 9.00), R860 centre (16.75, 23.00), RF line x = 20.00), RF input chain, USB pair (hand-drawn since this round) |
| `design/pcb/blocks/cell_route.py` | every other hand-drawn net: `draw_rtl_top` (RTL2832U pins 42..48, new), R860 and RTL2832U escapes, crystal / clock, tracking filter, IF pair, 1.2 V switcher, LDO, supply trunks, L4 hops |
| `design/pcb/standalone/cell/replicate.py`, `pair_layout.py`, `eight_layout.py` | replication proof: cells 1 + 5 and all eight cells at their real board positions with the floorplan planes; prints every port against `floorplan.cell_port` and a tally |
| `design/pcb/standalone/cell/cell_check.py` | measurement script (new): crystal guard count, nearest via of another net / of GND beside every RF75 / USB90 track, crystal-to-pin gaps, switcher distances, critical-net lengths, per cell instance |
| `design/pcb/standalone/cell/cell_check3d.py` | phase-3d measurement script (read-only): V9 body rings, V13 pin-to-capacitor distances and GND vias, V15 EP vias, V7 ring vias and silk over the ring, V10 test pad, V3 webs, per cell instance |
| `design/pcb/standalone/cell/` | generated boards, logs (`cell_build.log`, `pair/pair_build.log`, `eight/eight_build.log`, `eight/eight_check.txt`), DRC / stats reports, `render/` images (not for commit, ruling L7) |

Reproduce (from `design/pcb`; times measured in this round):

```
python3 -m octopcb.build standalone cell                                       # 47 s (layout 32 s, router 31 s)
python3 -m octopcb.build --board standalone/cell/pair/pair.kicad_pcb --layout standalone/cell/pair_layout.py layout fill drc stats render     # about 1.5 min
python3 -m octopcb.build --board standalone/cell/eight/eight.kicad_pcb --layout standalone/cell/eight_layout.py layout fill drc stats render   # about 4.5 min
python3 standalone/cell/cell_check.py standalone/cell/cell.kicad_pcb standalone/cell/eight/eight.kicad_pcb
python3 standalone/cell/cell_check3d.py standalone/cell/cell.kicad_pcb standalone/cell/pair/pair.kicad_pcb standalone/cell/eight/eight.kicad_pcb
```

Phase-3d times: single cell 35 s, pair 67 s, eight cells 4 min 41 s.

Nothing was committed; the schematic, the netlist, the toolkit core (`octopcb/`) and
`kicad/octotuner.kicad_pcb` were not touched. Only my own files changed (table above, plus this report).

## 1. Result (last runs, all three boards built from the same block source)

| check | single cell | pair (cells 1 + 5) | eight cells |
|---|---|---|---|
| DRC errors | **0** | **0** | **0** |
| unconnected items | **0** | 1 (VMID, on the allow list) | 1 (VMID, on the allow list) |
| schematic parity differences | **0** | **0** | **0** |
| warnings | 9: 4 `silk_overlap` (0402 row, 2.3), 4 `track_dangling` (open port ends), 1 `silk_over_copper` (U1102 library pin-1 polygon) | 18 (8 / 8 / 2, same causes) | 72 (32 / 32 / 8, same causes) |
| region check / net check | PASS / PASS | PASS / PASS | PASS / PASS |
| `stats` PROBLEMS | **none** | **none** | **none** |
| build verdict | `BUILD OK` | `BUILD OK` | `BUILD OK` |
| ports vs `floorplan.cell_port` | 4 / 4 OK | 8 OK, 0 MISMATCH | **32 OK, 0 MISMATCH** (table in 4) |
| router | 50 nets routed, 1 "partial" (see below), 253.522 mm, 68 vias, 27 s | identical in both instances | identical in all eight (253.522 mm, 68 vias, 25-30 s each) |

(Phase-3d runs. Before phase 3d the same table read 0 / 1 unconnected (the parked TP1101) and 4 V3
PROBLEMS in the single cell, see 10.)

Single-cell `stats`: 87 footprints, 498 track segments, 178 vias (152 x 0.45 / 0.20, 26 x 0.60 / 0.30);
RF75 4.298 mm and USB90 11.554 mm, all on F.Cu, widths 0.14 / 0.28 and the 0.20 neck only, no via on any
controlled net; Power necks on 28 pads, longest 2.85 mm (U1102.44, limit 3.0); no net-tied copper;
two waived pin escapes (2.4); V3 webs: 0 below 0.10 mm, smallest 0.105 mm. L3 under the cell: one VMID
piece of 1298.76 mm2 (cell 1320 mm2 minus via anti-pads; no L3 track).

The router's one "partial" (`+3V3_RTL_T1: U1102.26: escape stub blocked`) is cosmetic: pin 26 is joined
to pin 25 by a hand-drawn neck at the outer land ends (`cell_route.py`), and DRC reports 0 unconnected.

## 2. What changed in this round

### 2.1 Ruling B1: U1102 pin 42 (+1V2_USB) connected, C1140 at the pin

Geometry at the RTL2832U top edge (cell-local mm; lands end at y 5.65; pins at 0.40 mm pitch:
48 at x 17.00 ... 42 at 19.40, 41 / 40 = USB N / P at 19.80 / 20.20; ESCAPE_U1102 = courtyard + 1.0 mm,
top edge at y 4.405):

- **USB pair** (`cell_geo.draw_usb`, now hand-drawn): the lines leave pads 41 / 40 as the spec 05 2.3
  neck-down, **0.20 mm wide with a 0.15 mm gap** (centres x 19.825 / 20.175, inside the 0.20 mm lands),
  stay necked up to y 4.05, jog 0.065 mm at 45 degrees to the 0.28 / 0.20 mm pair at x 19.76 / 20.24 and
  run straight to the port. Neck length 1.69 mm beyond the land end (spec allows 2 mm); both lines
  5.777 mm, skew 0.000, no via. (Before: `blk.diffpair`'s 0.20 mm neck at the land centres, i.e. a
  0.20 / 0.20 neck, which spec 05 2.3 lists as "do not use", 0.45 mm long.)
- **Pin 42**: one 0.20 mm track straight up from the pad centre at x 19.40 to y 4.65, ending inside the
  bottom-right corner of **C1140 pad 1**, 0.225 mm from the USB_N neck. All of it lies inside
  ESCAPE_U1102, so only the class clearance applies; `stats` counts it: **U1102 / +1V2_USB_T1 1.400 mm,
  min gap 0.225 mm (limit 1.5 mm): pass**. It starts at the pad centre on purpose: otherwise the router
  adds its own escape stub on the pin and the waived length doubles (measured 1.90 mm, a PROBLEM).
- **C1140** (100 nF) moved from (11.70, 2.95) to **(19.15, 4.00)**, vertical, pad 1 down, its pad 1
  reaching into the escape zone: track pin 42 -> C1140 = 1.40 mm (land end to pad edge 0.89 mm). It is
  fed through a +1V2_USB via left of pad 1 at (18.55, 4.05) (0.30 mm stub); L4 to C1139 / FB1106 (router).
  Its GND pad goes through a GND via at (18.85, 2.55) into C1128's GND pad and the ring.
- **Pins 43, 44, 46, 47** fan up-left on parallel 45 degree lines (x - y = 13.70, 13.13, 12.55, 11.90,
  >= 0.40 mm centre to centre, 0.20 mm gaps) into a new row of 0402s at y 2.30 and **0.95 mm pitch**
  (courtyards 0.92 mm): C1128 (pin 43) 18.00, C1135 (44) 17.05, C1141 (46 VCMI) 16.10, C1136 (47) 15.15,
  C1127 (+3V3_ADC 1 uF) 14.20. The row's GND pads sit on a 0.5 mm GND bus that overlaps the inner edge
  of the T9 ring. **Pin 48** (R12K) leaves the land end to the left at y 5.70 and climbs 45 degrees into
  R1117, now vertical at (14.75, 4.70). (Phase 3d: C1136 left the row for pin 47 and R1117 moved to
  (14.05, 4.85); the feed vias moved to y 3.45. See 10.)
- Every boxed-in supply capacitor is fed through a via on its own pin route, the rail continuing on L4
  to its bead / bulk capacitor (router): +3V3_ADC at (17.95, 3.40) on pin 43's route, +1V2_ADC at
  (17.05, 3.40) on pin 44's and (15.30, 3.40) on pin 47's. So each 100 nF sits between its pin and the
  via that brings the supply.
- Pin-to-capacitor track lengths, pad centre to pad centre (old layout in brackets): pin 42 1.40 (open),
  43 3.70 (2.62), 44 3.91 (2.89), 46 3.97, 47 4.20, 48 -> R1117 2.80. The fan is about 1 mm longer than
  before: one more slot had to fit between the pair and the left end of the row. The Power necks stay
  within ruling L2: U1102.44 2.90 mm, .43 1.99, .47 0.58, .42 0.92 (limit 3.0 mm per pin).

### 2.2 Ruling B8: crystal guard

Seven GND vias placed by hand relative to the crystal pads (`cell.py` `guards()`), every one within
1.3 mm of the crystal body outline (the 3.2 x 2.5 mm F.Fab rectangle):

| where | vias (cell-local) | distance to the outline |
|---|---|---|
| below the pad row, on a 0.30 mm GND track joined straight to the crystal's GND pad 2 (lid) | (17.60, 18.60), (18.35, 18.60), (19.35, 18.60) | 0.90, 0.90, 0.90 mm |
| left, between the crystal and C1114 | (15.60, 16.05) between the Y_P4 and XTAL_Y links; (15.60, 17.78), which also takes C1114's GND pad | 0.55, 0.56 mm |
| above (hand-drawn GND vias of C1125 / C1131) | (15.75, 13.95), (20.40, 15.00) | 1.22, 0.96 mm |

C1114 moved 0.20 mm left (allowed up to 1 mm by B8) to make room on the left; C1113 did not move.
`cell_check.py` on the eight-cell board: **every cell has 9 GND vias within 3 mm of the outline, 7 of
them within 1.5 mm** (the other two are router vias of C1121 / C1113 at 1.99 and 2.80 mm). Under the
crystal: no L1 copper of any net (rule area), no L4 track (rule area), solid L2 GND.

### 2.3 Rule-file change of ruling B1: other-net vias beside RF75 / USB90 tracks

Nothing fired: the baseline run of the unchanged block under the new rule file already had 0 errors, and
every run since has 0 errors. Measured with `cell_check.py` on all eight cells (identical in every cell):

| controlled net | nearest via of another net (rule outside the zones) | nearest GND via (guideline) |
|---|---|---|
| RF_Tk | 6.886 mm, +3V3_TUN (0.60) | 0.705 mm, RF fence (0.40) |
| TUN_RFIN_Tk | 2.233 mm, +3V3_TUN (0.60) | 0.713 mm, RF fence (0.40) |
| USB_Tk_N | 0.847 mm, the C1140 feed via (0.50) | 0.545 mm, C1140 GND via (0.30) |
| USB_Tk_P | 1.300 mm (0.50) | 1.025 mm (0.30) |

64 of 64 checks OK. The two `silk_overlap` warnings per pair of row neighbours are the library silk bars
of adjacent 0402s at 0.95 mm pitch (0.11 mm apart, JLC asks 0.15): moving those bars to F.Fab removes them
but turns into 6 `lib_footprint_mismatch` warnings, so the library footprints were left as they are.

### 2.4 Ruling B4: bottom-row transform

The block needed no change (`instances()` is `floorplan.cell_instances()`). `pair_layout.py` had the
old outline (x 37-83, cell 5 under cell 1); it now spans x 37-203 because cell 5 sits at x 160-200.
`replicate.py` prints each instance's origin, rotation and box and a port tally.

Waived pin escapes (`stats`, single cell; the same in every instance): U1102 / +1V2_USB 1.400 mm at
0.225 mm beside USB_Tk_N; U1101 / TUN_VCC23 0.449 mm at 0.350 mm beside TUN_RFIN (pins 23 / 24 are
neighbours). Both within 1.5 mm.

## 3. Placement rationale

All positions in `cell_geo.py` derive from the two IC anchors and the RF line x = 20.00; passives are on
the 0.05 mm grid. Body ring (spec 05 4.6), measured by `cell_check3d.py` on the F.Fab outlines: the two
QFNs keep >= 1.0 mm to every other part body (U1101: L1103 1.000 mm; U1102: R1118 1.025 mm). The earlier
version of this report claimed this for "the ICs"; it was not true for the LDO U1104 (WSON-6), whose
neighbours C1146 / C1145 / C1143 stood at 0.65 / 0.79 / 0.90 mm (review finding dfm_assembly-5). Since
phase 3d they stand at 1.050 / 1.079 / 1.050 mm (section 10, V9). Cell-local mm.

**RF input (spine edge).** RF_IN enters at (20.00, 33.0) and runs straight up x = 20.00: C1101 (31.05),
BAV99 D1101 beside the line at (22.5, 30.05) with its common pad on the RF_A node, C1102 (29.10), L1101
(27.25), then one 45 degree segment into R860 pin 24. The two internal nodes RF_A / RF_B are small net
zones (ruling B6). Two GND vias at the BAV99 GND pads (the only shunt element). RF fence: GND vias 1.0 mm
either side of the line, pitch 1.2 mm (8 + 7). L4 under the RF input: rule area without tracks.

**R860 U1101** at (16.75, 23.00), rotation 180, left of the RF line: pins 19-24 (tracking filter, RF in)
face the spine edge, pins 6-12 (I2C, crystal, clock out, IF) face the RTL2832U. Tracking-filter inductors
L1103 / L1102 directly under pins 19-22 (1.44 / 1.54 / 3.34 / 3.44 mm). VAGC / CP networks in a column on
the left; VDD_PLL / VCC caps at pins 17 / 18; DET1 / DET2 / VCC caps right of pins 2-5; C1103 under pin 23.

**Crystal Y1101** (28.8 MHz, 3225) at (17.80, 16.40), above R860 pins 8 / 9: pad-edge gap 2.77 mm to
both pins (within 3 mm); load caps C1114 / C1113 and the series 0 R R1103 / R1120 at its pads; guard as
in 2.2.

**RTL2832U U1102** at (19.20, 9.00), rotation 0, at the USB edge: pads 40 / 41 centred on x = 20.0, so the
pair goes straight to the port; top row as in 2.1. Clock from R860 CLK_OUT (pin 10) on L1 through C1116
and R1105 into XI (pin 11), on the left side away from the RF input and the IF pair. IF pair from R860
pins 12 / 13 through R1107 / R1106 up the left side as a 0.5 mm pitch pair to C1118 / C1117 at the ADC
pins 2 / 1.

**1.2 V switcher**: L1104 (3 x 3 mm) at (25.50, 14.00), bottom-right of the RTL2832U, C1129 and C1123
next to it, SW_LX 3.95 mm. L1104 is 8.07 mm from the crystal centre and 13.28 mm from R860 pin 24.

**LDO U1104** (TLV755) at (25.50, 3.60) at the USB edge right of the pair: C1146 (1 nF, EN, ruling S14)
at (23.20, 4.40) on the PWR_EN line, FB1107 at (28.2, 4.6) with two 0.60 / 0.30 VMID vias at
(29.50, 4.65) / (29.50, 5.45) into the L3 VMID plane, C1143 (26.15, 6.15) / C1142 at the input,
C1145 (28.05, 2.60) / C1144 (30.75, 2.70) at the output, test pad TP1101 (33.60, 2.70) right of C1144;
+3V3_T1 trunk at x 32.60 to FB1101 / FB1102. LED D1102 at (36.2, 3.0). EEPROM U1103 and the TCXO
options (DNP) in the free areas. (Positions as of phase 3d.)

**Silkscreen**: silk references only on ICs, crystal, BAV99, LED and the 3 x 3 mm inductor, at explicit
positions clear of pads; all 0402 / 0603 references on F.Fab; one silk label "3V3" (1.0 mm) under the
test pad TP1101.

## 4. PORTS

Published by `blocks/cell.py` (cell-local; the toolkit maps them per instance):

| port | net (cell 1) | local x, y | layer | direction | geometry |
|---|---|---|---|---|---|
| RF_IN | RF_T1 | 20.00, 33.00 | F.Cu | S (+y) | RF75 0.14 mm track ends at the cell edge; ring gap x 18.5-21.5 |
| USB_N | USB_T1_N | 19.76, 0.00 | F.Cu | N (-y) | USB90 0.28 mm, gap 0.20, centred on x 20.00 |
| USB_P | USB_T1_P | 20.24, 0.00 | F.Cu | N (-y) | as USB_N |
| PWR_EN | PWR_EN_1 | 23.00, 0.00 | F.Cu | N (-y) | 0.20 mm track; ring gap x 18.5-24.0 (shared with the pair) |
| VMID | VMID | 29.50, 4.65 | In2.Cu | plane | first of two 0.60 / 0.30 vias from FB1107's input to the L3 VMID plane (second at 29.50, 5.45) |
| GND | GND | everywhere | all | - | L2 plane, ring, stitching and EP vias |

Board positions printed by `replicate.py` on the eight-cell board (every decreed port compared with
`floorplan.cell_port(k, name)`: net, x, y, direction; **32 OK, 0 MISMATCH**):

| cell | origin, rotation | RF_IN | USB_N | USB_P | PWR_EN | VMID via |
|---|---|---|---|---|---|---|
| 1 | (40, 13), 0 | (60.00, 46.00) S | (59.76, 13.00) N | (60.24, 13.00) N | (63.00, 13.00) N | (69.50, 17.65) |
| 2 | (80, 13), 0 | (100.00, 46.00) S | (99.76, 13.00) N | (100.24, 13.00) N | (103.00, 13.00) N | (109.50, 17.65) |
| 3 | (120, 13), 0 | (140.00, 46.00) S | (139.76, 13.00) N | (140.24, 13.00) N | (143.00, 13.00) N | (149.50, 17.65) |
| 4 | (160, 13), 0 | (180.00, 46.00) S | (179.76, 13.00) N | (180.24, 13.00) N | (183.00, 13.00) N | (189.50, 17.65) |
| 5 | (200, 92), 180 | (180.00, 59.00) N | (180.24, 92.00) S | (179.76, 92.00) S | (177.00, 92.00) S | (170.50, 87.35) |
| 6 | (160, 92), 180 | (140.00, 59.00) N | (140.24, 92.00) S | (139.76, 92.00) S | (137.00, 92.00) S | (130.50, 87.35) |
| 7 | (120, 92), 180 | (100.00, 59.00) N | (100.24, 92.00) S | (99.76, 92.00) S | (97.00, 92.00) S | (90.50, 87.35) |
| 8 | (80, 92), 180 | (60.00, 59.00) N | (60.24, 92.00) S | (59.76, 92.00) S | (57.00, 92.00) S | (50.50, 87.35) |

These equal README 4.2 and the rf block's branch ends (180, 59) ... (60, 59) for RF_T5..RF_T8.

## 5. Critical nets (cell 1; `cell_check.py`, identical in all eight cells)

Lengths are the summed track length of the net. Controlled nets per ruling M2.

| net | layer | width (mm) | length (mm) | vias | note |
|---|---|---|---|---|---|
| RF_T1 | F.Cu | 0.14 | 1.470 | 0 | port to C1101 |
| RF_A_T1 / RF_B_T1 | F.Cu | node zones 0.50 wide | 0.98 / 0.52 mm2 | 0 (+2 GND at BAV99) | ruling B6 |
| TUN_RFIN_T1 | F.Cu | 0.14 | 2.828 | 0 | L1101 to R860 pin 24, one 45 degree segment |
| USB_T1_N / USB_T1_P | F.Cu | 0.28; 0.20 neck (gap 0.15) | 5.777 / 5.777 | 0 | skew 0.000; neck 1.69 mm beyond the land |
| XTAL_Y_T1 / XTAL_O_T1 | F.Cu | 0.20 | 2.140 / 1.327 | 0 | pin 9 - R1103 - crystal pad 1 (+0.20 for C1114's move) |
| XTAL_I_T1 / XTAL_YI_T1 | F.Cu | 0.20 | 6.459 / 1.920 | 0 | pin 8 - R1120 - crystal pad 3 |
| TUN_CLK_T1 / RTL_XI_T1 | F.Cu | 0.20 | 6.219 / 5.710 | 0 | R860 CLK_OUT - C1116 - R1105 - RTL XI |
| IF_N_T1 / IF_P_T1 | F.Cu | 0.20 | 2.285 / 1.926 | 0 | R860 pins 12 / 13 to R1107 / R1106 |
| IFN_F_T1 / IFP_F_T1 | F.Cu | 0.20 | 16.265 / 18.615 | 0 | 0.5 mm pitch pair, 2.35 mm unmatched (accepted, B8) |
| SW_LX_T1 | F.Cu | 0.20 neck, 0.40 | 3.954 | 0 | pin 24 to L1104 |
| +1V2_USB_T1 | F.Cu + B.Cu | 0.20 (pin 42), 0.30 | 15.382 | 4 | pin 42 -> C1140 1.40 mm on L1; feed via, L4 to C1139 / FB1106 (router) |
| PWR_EN_1 | F.Cu | 0.20 | 6.04 | 0 | port to C1146 / U1104 EN |

Slow nets on L4 (L4 is GND pour plus slow signals and short links, 7.1): AGC_OD, T_SCL, T_SDA, EE_SDA,
EE_SCL, LED_K, ENSWREG, Y_P4 (DNP option); 16 nets change layer, all Default or Power.

## 6. Left for the integrator

1. VMID: the L3 VMID plane under the cells (floorplan planes) must reach the two power vias of each
   cell (table in 4) and the top / bottom plane pieces must be joined (the only allowed unconnected item
   in the pair / eight builds).
2. USB pairs and PWR_EN: the usb block routes from strip A / B to the ports; the cell tracks end exactly
   on the cell edge (the `track_dangling` warnings).
3. RF_IN: the rf block's branches end at the RF_IN ports; the cell's RF_Tk starts there (1.47 mm to C1k01).
4. The cell ring stops 0.5 mm inside the cell edge on all four sides (accepted, B8); neighbouring rings
   are 1.0 mm apart and the integrator decides whether the strip / spine pours fill that band.
5. Phase 3d, V15: pulling the integration copper (VMID ties, PWR_EN) back around U1k04 in cells 2, 3, 5
   and 6 (FIXLIST 5). The cell's own part is done (10, V15); its PWR_EN and VMID ports did not move.
6. Phase 3d, V10: the ruling on GND within 10 mm of the cell test pads (10, "Not closed").

## 7. Deviations from ARCHITECTURE sections 7 and 11, with reasons

- **USB neck 1.69 mm** at 0.20 / 0.15 mm (spec 05 2.3 neck geometry, <= 2 mm allowed): needed so that the
  pin-42 escape and C1140 keep 0.20 mm (Power clearance) from USB_N; the jog to 0.28 mm must lie >= 0.50 mm
  from the pin-42 track, because that part of the line does not touch ESCAPE_U1102 and is checked in full.
- **Fan routes 3.7-4.2 mm** pin to capacitor (pins 43-47), about 1 mm longer than before, and the boxed-in
  capacitors C1128 / C1135 / C1136 / C1140 take their supply through a via on L4: the price of the extra
  slot for C1140. Each 100 nF still sits between its pin and the via that feeds it.
- **4 `silk_overlap` warnings per cell** (library silk bars of the 0402 row at 0.95 mm pitch, 0.11 mm
  apart, and of R1121 / R1122 and R1115 / R1116), see 2.3. Phase 3d removed two of the six (C1136 left the
  row).
- **Phase 3d, V13 not met at U1102 pins 43 / 44 and U1101 pin 11** (2.70 / 2.10 / 3.30 mm against
  1.5 mm): see 10.
- Accepted earlier and unchanged (B8): ring band 0.5-1.5 mm inside the cell edge; switcher FB sensed at
  C1131 (pin 20's capacitor); IF pair 2.35 mm length difference; short L4 supply hops on power vias.

## 8. Toolkit behaviour met (worked around in my files, toolkit not edited)

- The router adds an escape stub to every fine-pitch pad of a net it routes unless a track already
  passes through the pad **centre** (`router._has_copper`). A hand escape that starts at the land end
  therefore got a second, overlapping stub, and `stats` counted both (1.90 mm waived). Hand escapes now
  start at the pad centre.
- The B1 waiver needs the RF75 / USB90 track to touch an escape zone; a piece of the pair that lies
  outside the zone (here the jog and the 0.28 mm line) is checked in full against a track that lies
  inside the zone. Handled by geometry (neck end at y 4.05).
- `blk.diffpair` cannot keep the neck longer than its 45 degree jog or use the 0.15 mm neck gap; the
  cell's pair is drawn with `blk.track`.

## 9. What a reviewer should look at

- `render/cell_zoom_rtltop_*.png`: pin 42 / C1140 beside the pair, the 0.95 mm row, the feed vias.
- `render/cell_zoom_xtal_*.png`: the guard. **T_SDA (router) passes 0.15 mm from crystal pad 3** on its
  way between the crystal and C1131 / R1120, as in the first round; the bus is idle while streaming (it
  is used when tuning). Moving it means freeing a lane on L4 above the crystal keep-out (EE_SCL / T_SCL
  use it); not done.
- Neck length at U1102.44 is 2.85 mm (limit 3.0).
- Phase 3d: `render/cell_zoom_p3d_{rtltop,ldo,r860}_{top,routes}.png` (C1136 at pin 47 and its GND via,
  the ring via at x 15.0; the LDO with the moved capacitors, the two new EP GND vias and TP1101 with its
  label; C1105 at R860 pin 2 and its GND via).
- `pair/render/pair_top.png`, `eight/render/eight_top.png`: the rotated bottom row with upright text.
- Renders of the single cell: `render/cell_{top,routes,L1_F.Cu,L2_In1.Cu,L3_In2.Cu,L4_B.Cu}.png` and the
  zooms `cell_zoom_{rtltop,xtal,ldo,rfin}_*.png`. I looked at the RTL top, crystal, L3 and routes images
  and at cell 5's RF end in the pair; L2 is unbroken, L3 is one VMID piece with via anti-pads only.

## 10. Phase 3d fixes

All numbers are from the phase-3d runs of the three builds (`cell_check3d.py`, `stats`, DRC). They are the
same in all eight cells of the eight-cell build. Positions are cell-local; cell 1 board = local + (40, 13).

| ruling / finding | what changed | measured result (before -> after) |
|---|---|---|
| V3 (FIXLIST 1.1) | The pin 43 / 44 feed vias moved from y 3.40 to y 3.45. The pin 47 feed via moved to (15.15, 3.25) on the new pin-47 route. The Y_P4 via sits 0.70 mm above R1104 pad 2 (was 0.65). | Webs: C1128.1 0.090 -> 0.140 mm. C1135.1 0.090 -> 0.140. C1136.1 0.090 -> (gone; the via is 0.458 from C1127.1). R1104.2 0.080 -> 0.130. `stats` V3: 4 below -> **0 below**; smallest web in the cell 0.105 mm (a router GND via at the DNP EEPROM). |
| V7 (rf_si-5) | C1136 left the 0402 row (V13), so the ring places its via at (15.0, 1.25), board (55.0, 14.25). Silk: none of C1k27 / C1k35 / C1k36 / C1k41 has a silk reference; they are on F.Fab at local y 1.66-2.94, below the ring band (y 0.5-1.5). The one fab text that did reach the band (the test pad library's `${REFERENCE}`) is removed. | Ring vias at x 7.5 / 10.0 / 12.5 / **15.0** / 17.5; largest gap left of the port gap 5.00 -> **2.50 mm**. `vias_skipped` 1 -> **0**. F.SilkS texts over the ring band: 0. |
| V9 (dfm_assembly-5) | C1146 moved (23.60, 4.95) -> (23.20, 4.40); PWR_EN now runs from the port down into C1146 pad 1, then at 45 degrees into EN. C1145 moved (27.75, 2.60) -> (28.05, 2.60). C1143 moved (26.15, 6.00) -> (26.15, 6.15). To make room: pin 34's +1V2 lane is 0.05 mm lower (y 7.30), 0.24 mm from C1143's GND pad, and C1144 moved 30.50 -> 30.75 (courtyard). The section 3 claim is corrected. | U1104 body to body: C1146 0.650 -> **1.050 mm**, C1145 0.791 -> **1.079**, C1143 0.900 -> **1.050**. |
| V10 | TP1101 placed at (33.60, 2.70), board (73.60, 15.70). A 0.30 mm track runs down from it and at 45 degrees into the +3V3_T1 trunk corner (32.60, 3.90). Silk label "3V3" (1.0 mm) under the pad. D1102 / R1119 moved 0.70 mm right (x 36.20). | Pad edge to C1144's pads **0.902 mm**. Pad edge to the nearest bodies: D1102 1.311, C1144 1.352 (>= 0.8). DRC unconnected +3V3_Tk: 1 per cell -> **0**. |
| V13 (power_thermal-1) | See the table below. Every capacitor that moved has its own GND via joined by its own track. | 3 of 6 pins closed (pins 2, 47, and 34 as the optional one). |
| V15 (power_thermal-5) | Two GND vias at (24.15, 3.60) and (26.80, 3.60), left and right of the exposed pad between the pin rows. Each is joined to the pad by a 0.30 mm L1 GND track. | 2 EP vias in the pad + **2 GND vias** at 0.325 / 0.275 mm from the pad edge, joined on L1. |

V13, pad edge to pad edge (`cell_check3d.py`; target <= 1.5 mm, each with its own GND via):

| pin | capacitor, change | before | after | GND via of the capacitor's GND pad |
|---|---|---|---|---|
| U1101.2 +3V3_TUN | C1105 to (20.40, 24.25), vertical. Pad 1 sits on the pin-2 line, which runs on through it to the C1107 feed at x 21.40 (was 21.20). C1109 is 0.15 mm higher for its courtyard. | 2.465 | **0.965** | (20.40, 25.45) right under pad 2, own 0.30 track, 0.44 mm |
| U1102.47 +1V2_ADC | C1136 out of the row to (15.80, 4.70), horizontal. Pad 1 sits on pin 47's 45 degree line, which runs on through it to the feed via. R1117 moved to (14.05, 4.85). | 2.593 (C1135) | **1.057** | (15.02, 3.98), own 0.30 track, 0.43 mm; R1117's GND pad joins it |
| U1102.34 +1V2 (optional) | C1133 moved 0.80 mm towards the pin, to (24.20, 6.55). | 2.173 | **1.387** | router via 0.39 mm, own track |
| U1102.43 +3V3_ADC | not moved | 2.698 | 2.698 | (unchanged) |
| U1102.44 +1V2_ADC | not moved | 2.894 (C1135) | 2.894 (C1135); nearest same-net capacitor now C1136 at 2.097 | (unchanged) |
| U1101.11 +3V3_TUN | not moved | 3.299 | 3.299 | (unchanged) |

Builds after the changes:

| board | DRC | unconnected | parity | region / net | stats | ports |
|---|---|---|---|---|---|---|
| single | 0 errors, 9 warnings (was 11) | 0 (was 1) | 0 | PASS / PASS | PROBLEMS none (was 4 x V3) | 4 / 4 |
| pair | 0 errors, 18 warnings | 1 (VMID, allowed) | 0 | PASS / PASS | none | 8 OK |
| eight | 0 errors, 72 warnings | 1 (VMID, allowed) | 0 | PASS / PASS | none | **32 OK, 0 MISMATCH** |

No PORT moved.

**Not closed:**

- **V13, U1102 pins 43 / 44 (2.70 / 2.89 mm).** The two pins sit between two things:
  - on one side, pin 42's C1140 and its +1V2_USB feed via at (18.55, 4.05), both put at the pin by ruling B1;
  - on the other side, pin 45 (GND) and the pin 46 / 47 fan lines.

  Within 1.5 mm of the two lands, the fan lines run 0.40 mm apart (x - y = 13.70 / 13.13 / 12.55). An
  0402 pad on one of those lines needs about 1.0 mm between its neighbour lines (pad 0.62 mm + 2 x 0.20
  mm Power clearance), and the spec 05 4.6 body ring keeps any body at y <= 5.0. The only free pocket
  holds C1140's feed via. A capacitor squeezed in there would sit at about 1.3 mm, but it would have no
  route to its rail (a dead end).

  Closing this needs a ruling: (a) re-arrange B1 (a different feed for C1140); (b) 0201 parts for
  C1128 / C1135, which is a BOM change; or (c) a waiver at the measured 2.70 / 2.89 mm.
- **V13, U1101 pin 11 (3.30 mm).** On the R860 top side, pins 12 / 11 / 10 (IF_N, VCC, TUN_CLK) fan out
  on 45 degree lines 0.46 mm apart. R1107 (IF_N), R1103 (pin 9's 0 R), C1116 and the B8 crystal guard
  box them in. Without re-routing TUN_CLK and moving R1103, no 0402 spot within 1.5 mm exists. The best
  spot I found without that work is about 2.4 mm; that is an estimate from the geometry and was not built.
  Moving the clock / crystal parts that ruling B8 fixed needs a ruling.
- **V10 ruling question (GND within 10 mm of a test point, 04_power 8.10).** The cell has no GND test pad.
  The nearest exposed GND is the T9 ring's mask-opened strip (y 0.55-0.95), 1.25 mm from the TP1k01 pad
  edge. GND vias around the pad are tented.

  Nearest GND test pad or GND mounting hole, centre to centre. TP1k01 positions are from the eight build;
  the GND parts are read from the current integrated board:

  | cell | distance | nearest GND |
  |---|---|---|
  | 1 | 47.7 mm | H405 |
  | 2 | 12.9 mm | H405 |
  | 3 | 35.4 mm | H405 |
  | 4 | 10.35 mm | TP423, about 7.9 mm pad edge to pad edge |
  | 5 | 25.5 mm | TP424 |
  | 6 | 12.9 mm | H406 |
  | 7 | 35.4 mm | H406 |
  | 8 | 11.2 mm | TP421 |

  Moving TP1k01 next to C1k44 put cell 4 at 10.35 mm centre to centre. Either the rule is waived for the
  cell pads (probe ground on the ring strip), or each cell gets a GND pad, which is a schematic change
  (S27 freeze).

**Toolkit / KiCad behaviour met:** KiCad 9 does not keep a hidden flag set through the Python API on a
footprint's user text (`${REFERENCE}`): it reads back visible after save and reload. `cell.py` removes
that text from TP1k01 instead. The toolkit core was not edited.
