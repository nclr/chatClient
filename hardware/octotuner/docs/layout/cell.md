# Layout: tuner cell (block `cell`)

Zone (ARCHITECTURE 7.1 / 7.2): one 40 x 33 mm cell, laid out once for cell 1 in the cell-local frame
(x 0..40, y 0..33 down, y = 0 the USB edge, y = 33 the spine edge) and replicated by the toolkit to
the eight positions (top row as drawn, bottom row rotated 180 degrees, ruling S9). Rulings applied:
S9, T9, L2, L3, L6, L7, M2.

| file | what |
|---|---|
| `design/pcb/blocks/cell.py` | the block: NAME / REGION / PORTS, placement call, silk reference positions, EP vias, T9 ring, keep-outs, guard and fence vias, router call |
| `design/pcb/blocks/cell_geo.py` | placement table (two anchors: RTL2832U centre (19.20, 9.00), R860 centre (16.75, 23.00), RF line x = 20.00), RF input chain, USB pair |
| `design/pcb/blocks/cell_route.py` | every other hand-drawn net: R860 and RTL2832U escapes, crystal / clock, tracking filter, IF pair, 1.2 V switcher, LDO, supply trunks, the L4 hops |
| `design/pcb/standalone/cell/replicate.py`, `pair_layout.py`, `eight_layout.py` | replication proof: cells 1 + 5, and all eight cells, at their real board positions with the floorplan planes |
| `design/pcb/standalone/cell/` | generated boards, DRC / stats reports, `render/` images (not for commit, ruling L7) |

Reproduce (from `design/pcb`):

```
python3 -m octopcb.build standalone cell                                       # about 65 s (router 30 s)
python3 -m octopcb.build --board standalone/cell/pair/pair.kicad_pcb --layout standalone/cell/pair_layout.py layout fill drc stats render
python3 -m octopcb.build --board standalone/cell/eight/eight.kicad_pcb --layout standalone/cell/eight_layout.py layout fill drc stats   # about 5 min
```

Nothing was committed; the schematic, the netlist, the toolkit core and `kicad/octotuner.kicad_pcb` were
not touched.

## 1. Result

| check | result (last run, all three boards built from the same block source) |
|---|---|
| DRC single cell | **0 errors**, 5 warnings (4 `track_dangling`: the open port ends RF_T1, USB_T1_N/P, PWR_EN_1; 1 `silk_over_copper`: the U1102 library pin-1 silk polygon at local (15.59, 6.80)), **1 unconnected item: +1V2_USB_T1, U1102 pin 42 (see 6.1)**, 0 parity differences |
| DRC pair (cells 1 + 5) | 0 errors, 10 warnings (8 `track_dangling` port ends, 2 `silk_over_copper` U1102 / U1502), unconnected: +1V2_USB_T1, +1V2_USB_T5 (pin 42) and VMID (top / bottom plane pieces, allowed), 0 parity |
| DRC eight cells | 0 errors, 40 warnings (32 `track_dangling` port ends, 8 `silk_over_copper` U1x02 pin-1 polygon), unconnected: 8 x +1V2_USB_Tk (pin 42) and VMID (allowed), 0 parity |
| build verdict | the build prints `RESULT: FAIL` / `BUILD FAILED` on all three only because of the +1V2_USB pin-42 item (not on the allow list on purpose) |
| region check / net check | PASS / PASS on all three boards |
| ports | all 32 decreed ports of the eight instances land exactly on `floorplan.cell_port` (net, x, y, direction): 32 x OK, 0 MISMATCH (table in 3) |
| `stats` (single cell) | PROBLEMS none; 86 footprints, 501 track segments, 172 vias (144 x 0.45 / 0.20, 28 x 0.60 / 0.30); RF75 4.298 mm and USB90 12.133 mm, all on F.Cu, widths 0.14 / 0.28 + 0.20 neck only, no via on any controlled net; Power necks: 29 pads, longest 2.6 mm (C1136.1, limit 3.0); net-tied copper none; 1 waived pin-escape pair (6.4) |
| router | 51 nets offered, 48 complete; 253.766 mm, 73 vias, about 30 s; identical result in every instance of the pair and eight builds; the 3 "partial" are +1V2_USB_T1 (pin 42, open), +3V3_RTL_T1 (pin 26 stub, joined by hand to pin 25: connected) and GND (Y1101.2, joined by the L1 pour: connected) |
| L1 GND pour to controlled copper (measured on the fill) | RF_T1, TUN_RFIN_T1, USB_T1_N/P tracks 0.400 mm; RF_A / RF_B node copper 0.401 mm |
| T9 ring | 6 segments, 2 gaps exactly as decreed, 51 stitching vias (pitch 2.5 mm, 0 skipped), 0.4 mm mask opening on the outer half (L6) |

## 2. Placement rationale

All positions in `cell_geo.py` derive from the two IC anchors and the RF line x = 20.00; passives are on the
0.05 mm grid, with 1.0 mm between QFN bodies and the nearest part body (spec 05 4.6). Positions below are
cell-local mm.

**RF input (spine edge).** RF_IN enters at (20.00, 33.0) and runs straight up x = 20.00: C1101 (31.05),
BAV99 D1101 beside the line at (22.5, 30.05) with its common pad bridged to the RF_A node, C1102 (29.10),
L1101 (27.25), then one 45 degree segment into R860 pin 24. Two GND vias sit at the BAV99 GND pads (pads 1 / 2,
the shunt element). RF fence: GND vias 1.0 mm either side of the line, pitch 1.2 mm (8 + 7 placed).
L4 under the RF input is a rule area without tracks or vias (GND pour only).

**R860 U1101** at (16.75, 23.00), rotation 180, left of the RF line: pins 19-24 (tracking filter, RF in)
face the spine edge, pins 6-12 (I2C, crystal, clock out, IF) face the RTL2832U. The tracking-filter
inductors L1103 / L1102 sit directly under pins 19-22 (TF1N 1.44, TF2N 1.54, TF1P 3.34, TF2P 3.44 mm).
The VAGC / CP networks (C1119, R1110, R1109 at pin 14; C1111, R1102, C1112 at pin 15) are a column on the
left at x 6.85-10.55; the IF_P series resistor R1106 (pin 13) and the VDD_PLL / supply caps C1108 / C1104
(pins 17 / 18) at x 12.6; DET1 / DET2 / VCC caps C1109 / C1110 / C1105 right of pins 2-5; C1103 under pin 23.

**Crystal Y1101** (28.8 MHz, 3225) at (17.80, 16.40), above R860 pins 8 / 9: pad-edge gap from pins 8 / 9 to
crystal pad 1 is 2.77 mm (within 3 mm), XTAL_O 1.33 mm, XTAL_I 6.46 mm (pin 8 has to go round pin 9's
series resistor). Load caps C1114 / C1113 and series parts R1103 / R1120 sit at the pads. Nothing runs under
the crystal body on L1 (rule area) and no track or via of any net runs under the crystal and its two links on
L4 (rule area, GND pour kept). Guard: 4 GND vias within 3 mm of the crystal centre, L2 solid GND under it;
the guard fence placed only 2 of 19 candidates (6.5).

**RTL2832U U1102** at (19.20, 9.00), rotation 0, USB edge: USB pads 40 / 41 on x = 20.0, so the pair goes
straight to the USB port with no via. Pins 43-48 (+3V3_ADC, +1V2_ADC, VCMI, +1V2_ADC, R12K) get
one part each in a row at y 2.95, fanned out with nested 45 degree tracks; the 28.8 MHz clock from R860 CLK_OUT (pin 10) runs on L1 through
C1116 and R1105 into RTL XI (pin 11): TUN_CLK 6.22 mm + RTL_XI 5.71 mm, on the left side, away from the
RF input and the IF pair. The IF pair leaves R860 pins 12 / 13 (IF_N / IF_P) through the 220 R series resistors R1107 / R1106, runs
up the left side as a 0.5 mm pitch pair (IFN_F / IFP_F) to the coupling caps C1118 / C1117 and R1108 (DNP)
at the RTL ADC pins 2 / 1, on the side away from the switcher.

**1.2 V switcher** (RTL internal buck): L1104 (3 x 3 mm) at local (25.50, 14.00) bottom-right of the
RTL2832U, C1129 output and C1123 input caps next to it, SW_LX 3.95 mm (pin 24 to L1104). L1104 is 8.07 mm
from the crystal centre and 13.3 mm from R860 pin 24. FB (pin 23) is sensed at C1131 on pin 20's cap.

**LDO U1104** (TLV755) at (25.50, 3.60) at the USB edge right of the pair, EN cap C1146 (1 nF) beside PWR_EN
at (23.6, 4.95), FB1107 (FB7) at (28.2, 4.6) with the two VMID power vias at (29.50, 4.65) / (29.50, 5.45)
from its input to the L3 VMID plane; EP on the masked-street via pattern (`ep_vias`). The +3V3_T1 output
feeds a 0.5 mm trunk at x 32.60 down to FB1101 (tuner rail) and FB1102 (RTL rail).

**LED D1102** on GPIO4 at (35.5, 3.0), USB edge, silk reference beside it. **EEPROM U1103** (SOIC-8) and the
TCXO / clock options (R1104, C1115, R1108, C1122: DNP) sit in the right / left free areas away from the
RF and crystal.

**Silkscreen**: silk references on ICs, crystal, BAV99, LED, the 3 x 3 mm inductor (U1101-U1104, Y1101,
D1101, D1102, L1104) at explicit positions clear of pads; all 0402 / 0603 references on the fab layer.

## 3. PORTS

Published by `blocks/cell.py` (cell-local; the toolkit maps them per instance):

| port | net (cell 1) | local x, y | layer | direction | geometry |
|---|---|---|---|---|---|
| RF_IN | RF_T1 | 20.00, 33.00 | F.Cu | S (+y) | RF75 0.14 mm track, ends at the cell edge; ring gap x 18.5-21.5 |
| USB_N | USB_T1_N | 19.76, 0.00 | F.Cu | N (-y) | USB90 0.28 mm, gap 0.20, centred on x 20.00 |
| USB_P | USB_T1_P | 20.24, 0.00 | F.Cu | N (-y) | as USB_N |
| PWR_EN | PWR_EN_1 | 23.00, 0.00 | F.Cu | N (-y) | 0.20 mm track; ring gap x 18.5-24.0 (shared with the pair) |
| VMID | VMID | 29.50, 4.65 | In2.Cu | plane | first of two 0.60 / 0.30 vias from FB1107 input to the L3 VMID plane (second at 29.50, 5.45) |
| GND | GND | everywhere | all | - | L2 plane, ring, stitching and EP vias |

Board positions measured on the eight-cell board (all `OK` against `floorplan.cell_port`):

| cell | RF_IN | USB_N | USB_P | PWR_EN | VMID via |
|---|---|---|---|---|---|
| 1 | (60.00, 46.00) S | (59.76, 13.00) N | (60.24, 13.00) N | (63.00, 13.00) N | (69.50, 17.65) |
| 2 | (100.00, 46.00) S | (99.76, 13.00) N | (100.24, 13.00) N | (103.00, 13.00) N | (109.50, 17.65) |
| 3 | (140.00, 46.00) S | (139.76, 13.00) N | (140.24, 13.00) N | (143.00, 13.00) N | (149.50, 17.65) |
| 4 | (180.00, 46.00) S | (179.76, 13.00) N | (180.24, 13.00) N | (183.00, 13.00) N | (189.50, 17.65) |
| 5 | (60.00, 59.00) N | (60.24, 92.00) S | (59.76, 92.00) S | (57.00, 92.00) S | (50.50, 87.35) |
| 6 | (100.00, 59.00) N | (100.24, 92.00) S | (99.76, 92.00) S | (97.00, 92.00) S | (90.50, 87.35) |
| 7 | (140.00, 59.00) N | (140.24, 92.00) S | (139.76, 92.00) S | (137.00, 92.00) S | (130.50, 87.35) |
| 8 | (180.00, 59.00) N | (180.24, 92.00) S | (179.76, 92.00) S | (177.00, 92.00) S | (170.50, 87.35) |

## 4. Critical nets (cell 1, measured on the board)

Lengths are total copper of the net (pad centre to pad centre). Width: L1 controlled nets per M2.

| net | layer | width (mm) | length (mm) | vias | note |
|---|---|---|---|---|---|
| RF_T1 | F.Cu | 0.14 | 1.470 | 0 | port to C1101 |
| RF_A_T1 / RF_B_T1 | F.Cu | zone, 0.50 wide | 0.98 / 0.52 mm2 | 0 + 2 GND at BAV99 | C1101-BAV99-C1102 and C1102-L1101 nodes (6.3) |
| TUN_RFIN_T1 | F.Cu | 0.14 | 2.828 | 0 | L1101 to R860 pin 24, one 45 degree segment |
| USB_T1_N / USB_T1_P | F.Cu | 0.28, 0.20 neck | 6.067 / 6.067 | 0 | skew 0.000, neck 0.867 mm each |
| XTAL_O_T1 / XTAL_Y_T1 | F.Cu | 0.20 | 1.328 / 1.940 | 0 | pin 9 - R1103 - crystal pad 1 |
| XTAL_I_T1 / XTAL_YI_T1 | F.Cu | 0.20 | 6.459 / 1.920 | 0 | pin 8 - R1120 - crystal pad 3 |
| TUN_CLK_T1 / RTL_XI_T1 | F.Cu | 0.20 | 6.219 / 5.710 | 0 | R860 CLK_OUT - C1116 - R1105 - RTL XI |
| IF_N_T1 / IF_P_T1 | F.Cu | 0.20 | 2.285 / 1.926 | 0 | R860 pins 12 / 13 to R1107 / R1106 |
| IFN_F_T1 / IFP_F_T1 | F.Cu | 0.20 | 16.265 / 18.615 | 0 | pair at 0.5 mm pitch to the ADC filter, 2.35 mm unmatched |
| TF1N / TF2N / TF1P / TF2P | F.Cu | 0.20 | 1.438 / 1.541 / 3.337 / 3.441 | 0 | tracking filter |
| SW_LX_T1 | F.Cu | 0.20 neck, 0.40 | 3.954 | 0 | pin 24 to L1104 |
| +1V2_T1 | F.Cu + B.Cu | 0.20-0.60 | 63.888 | 8 | L1104 / C1129 output to pins 12, 20, 28, 34 and the beads |
| +3V3_T1 | F.Cu + B.Cu | 0.30-0.50 | 53.036 | 2 | LDO out, trunk 25.07 mm |
| +3V3_TUN_T1 | F.Cu + B.Cu | 0.20-0.40 | 80.563 | 4 | includes an 8.19 mm L4 link |
| VMID (cell side) / VMID_C_T1 | F.Cu | 0.50 / 0.40-0.50 | 1.665 / 4.171 | 2 power vias | FB1107 to the plane / LDO input |
| PWR_EN_1 | F.Cu | 0.20 | 6.132 | 0 | port to C1146 / U1104 EN |
| +1V2_USB_T1 | F.Cu + B.Cu | 0.30 | 4.137 | 2 | FB1106 - C1139 - C1140 only; **pin 42 open** |

Slow nets that use L4 (L4 is GND pour plus slow signals and short links, 7.1): AGC_OD (20.3 mm, 2 vias),
T_SCL (18.1, 2), T_SDA (11.9, 2), EE_SDA (31.0, 2), EE_SCL (28.6, 6), LED_K (18.1, 4), ENSWREG (11.8, 2),
Y_P4 (8.1, 2, DNP option). L4 copper: Default 76.1 mm, Power 68.9 mm; 16 nets change layer.

## 5. Left for the integrator

1. **+1V2_USB_Tk at U1x02 pin 42 needs a ruling first** (6.1); after it, the block change is mine to make.
2. VMID: the L3 VMID plane under the cells (planes of the floorplan) must reach the two power vias at local
   (29.50, 4.65) / (29.50, 5.45) of each cell and the top / bottom plane pieces must be joined (the
   only allowed unconnected item in the pair / eight builds).
3. USB pairs and PWR_EN: the usb block routes from strip A / B to the ports; the cell tracks end exactly on the
   cell edge (the `track_dangling` warnings).
4. RF_IN: the rf block's branches end at (20.00, 33.0) local; the cell's RF_T1 starts there (1.47 mm to C1101).
5. The cell ring stops 0.5 mm inside the cell edge on all four sides; neighbouring cells' rings are therefore
   1.0 mm apart; the integrator decides whether the USB strip / spine pours fill that band (they are GND).

## 6. Deviations from ARCHITECTURE 7 and things a reviewer should look at

### 6.1 U1102 pin 42 (+1V2_USB) is not connected (deviation, needs a ruling)

Pin 42 sits 0.40 mm from USB pin 41 (USB_N) and 0.40 mm from pin 43 (+3V3_ADC). The RTL2832U courtyard
(the ESCAPE_U1102 waiver area of L3) ends 0.295 mm beyond the pad ends, so any +1V2_USB **track** has to
leave the courtyard within 0.3 mm of pin 41, and outside the courtyard the rule "USB90 to other nets" asks
0.50 mm. A via (not covered by that rule) does not fit either: between the USB_N neck (needs >= 0.15 mm),
pad / track of pin 43 (Power, >= 0.20 mm) and pad 44 there is no position for a 0.45 mm via that pin 42 can
reach with a track entirely inside the courtyard. A +1V2_USB zone is held 0.40 mm off the USB track by the
pour rule. I tried these geometries by calculation and the router reported the pin "boxed in";
FB1106 / C1139 / C1140 are routed together and C1140 is the closest free slot (x 11.70 in the cap row).
Options for the judge: (a) waive "USB90 to other nets" for the +1V2_USB_Tk track within about 1.5 mm of
pin 42 (L3 wording already waives "tracks and pads" at pin escapes), then pin 42 runs straight up beside a
longer 0.20 mm USB neck to a via at about (19.20, 4.70) and on L4 to C1140; pins 43 / 44 move one slot left
into the free slot of GND pin 45 (not tried, needs the ruling first); (b) enlarge the ESCAPE area of the
RTL2832U by about 1 mm on the USB side. Either way C1140 (100 nF) should then move next to pin 42.

### 6.2 Other deviations / choices

- **Ring inset**: T9 / L6 fix the band (1.0 mm, vias inner half, 0.4 mm mask outer half) but not its
  position; I put it 0.5-1.5 mm inside the cell edge so the port tracks pass the gaps inside the cell and
  the ring stays inside the region. Gaps exactly as decreed (x 18.5-24.0 at the USB edge, 18.5-21.5 at the
  spine edge).
- **FB sense point**: the switcher FB (pin 23) is sensed at C1131 (pin 20's cap), not at C1129 (output
  cap): the output cap side has no free route to pin 23 on L1.
- **IF pair** not length matched (IFP 2.35 mm longer); at the IF (a few MHz) this is irrelevant; it is
  symmetric and tight as a 0.5 mm pitch pair but not coupled to a rule.
- **Analog caps of R860 pins 13-18 and RTL pins 43-48** are 1-3 mm from the pins because of the 1.0 mm
  QFN body gap rule (fan-out tracks are 0.20 mm necks, all within the 3 mm L2 limit).
- **Supply on L4**: the task asked "+3V3 / 1.2 V on L1 or short L4 links"; +3V3_TUN uses an 8.2 mm L4 link and
  +1V2 / +3V3_RTL / +3V3_ADC / +1V2_ADC have router L4 hops (8 / 9 / 2 / 3 vias). C1123 (switcher
  input) is fed through an L4 hop. All are on the 0.6 / 0.3 power via.

### 6.3 Toolkit / rule limitations met (worked around in my files, not in the toolkit)

- "RF75 to RF75" (1.5 mm, track to track) fires between the short nodes of a series RF chain of 0402 parts
  (RF_A / RF_B are different RF75 nets 1 mm apart). The two nodes are drawn as small net zones
  (priority 20, solid, 0.50 mm wide along x = 20, clearance 0.40) instead of tracks; the 0.14 mm RF75 width
  is kept on the two real lines RF_T1 and TUN_RFIN.
- The router places vias and tracks inside B.Cu rule areas (the crystal and RF input keep-outs) unless the
  keep-out forbids vias; both L4 keep-outs are therefore `vias=False`; T_SCL and EE_SDA under the crystal
  region are hand-routed around it. Keep-outs with the default `copper=True` blank the GND pour too; mine are
  `copper=False` so L4 GND stays solid under the crystal and the RF input (checked in `render/cell_L4_B.Cu.png`).
- The USB90 waiver of L3 covers only tracks entirely inside the courtyard; for 0.4 mm QFN pitch that leaves
  0.3 mm, which is the cause of 6.1.

### 6.4 Measured items for review

- Waived pin-escape pair (ESCAPE_U1101): TUN_RFIN_T1 to TUN_VCC23_T1 0.349 mm inside the R860 courtyard
  (rule "RF75 to other nets" 0.6 mm): pin 23 and pin 24 are adjacent pins.
- `silk_over_copper` warning: library silk polygon (pin-1 marker) of the RTL2832U footprint at local
  (15.59, 6.80); not a block item. The fab clips silk at openings.

### 6.5 Crystal guard

The decree asks for a guard of ground vias around the crystal. The fence (pads + 0.75 mm, pitch 1.0) placed
only 2 of 19 candidates because the load caps, series resistors, R860 clock fan and clock route occupy the
ring; with the stitching nearby there are 4 GND vias within 3 mm of the crystal centre, solid L2 GND under it
and L4 GND (no tracks) under it. A reviewer may want more vias at the cost of moving C1114 / C1113.

### 6.6 What I looked at

Renders in `standalone/cell/render/`: L1-L4, top, routes and three zooms (R860 / crystal, RTL fan-out,
switcher / LDO); `pair/render/pair_top.png` (cell 5 rotated, references upright). L4 GND pour is continuous
under the crystal and the RF input; L2 is unbroken; the ring and its two gaps are where decreed.
