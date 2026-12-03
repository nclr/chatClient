# USB leaves block layout (strip A x 40-200 / y 0-13, notch x 200-204 / y 0-11, corridor x 200-204 / y 44-105, strip B x 40-200 / y 92-105)

Status: **done, both leaves** (U302 / leaf A built and cleaned first, then U303 / leaf B). **Phase 3d:
V1-V4 closed; V8 (T7/T8 near the hub), V13 (pin 5) and V17 partly open** (see "Phase 3d fixes"). The standalone
board passes DRC with 0 errors, 0 unconnected items and 0 parity differences. The region check passes and
the stats target reports PROBLEMS: none.

Sources (all in `design/pcb/blocks/`, all mine):
- `usb_leaves.py`: the block. It holds the C-shaped REGION, PORTS and parts, and calls both leaves. It also
  supports the debug switch `USB_LEAVES_ONLY=A|B`.
- `usb_leaves_a.py`: leaf A in the board frame.
- `usb_leaves_b.py`: leaf B. A rotated sub-block (origin (278.5, 105), rotation 180) re-uses leaf A's
  functions, and the leaf-B-specific parts are drawn in the board frame.
- `usb_leaves_geo.py`: pair geometry.

`blocks/usb_geo.py` is imported read-only. Nothing under `octopcb/` was changed. The schematic and the
netlist were not touched.

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build standalone usb_leaves --details 80        # build, fill, DRC, stats, images (~10 s)
python3 -m octopcb.build --board standalone/usb_leaves/usb_leaves.kicad_pcb render --zoom 126,0,162,13   # leaf A hub
python3 -m octopcb.build --board standalone/usb_leaves/usb_leaves.kicad_pcb render --zoom 120,92,160,105  # leaf B hub
USB_LEAVES_ONLY=A python3 -m octopcb.build standalone usb_leaves  # one leaf only (debug; never the deliverable)
```

## Phase 3d fixes (FIXLIST_phase3d sections 3.1-3.5)

These numbers come from the final run of `standalone usb_leaves` after these fixes. Sections 1-8 below are
still the Phase 3c report. Where a number there differs from this section, this section is current.

**Result.**
- DRC: **0 errors, 47 warnings, 0 unconnected items, 0 parity differences**. The warnings are:
  - 28 `track_dangling`, all at port ends.
  - 18 `silk_overlap`. These are part outlines of neighbouring 0402s, 0.06-0.13 mm apart, which V11
    accepts.
  - 1 `via_dangling`: PWR_EN_6's via on its own port, as before.
- Region check PASS, net check PASS, stats PROBLEMS none.
- `USB_LEAVES_ONLY=A` gives 0 errors and 23 warnings. `USB_LEAVES_ONLY=B` gives 0 errors and 24 warnings.
- PORTS are unchanged.

| Id | What changed | Measured (Phase 3c, then now) |
|---|---|---|
| V1 (dfm_assembly-1/-2) | Leaf A: nothing sits north of U302 any more; its courtyard starts at y 3.36. C334 and C335 moved into the pocket inside the HUBA turn. The north pins now escape through via rows at y 2.85 / 3.25 into L4 trunks, which run to a strap row at y 4.5 east of the column block (R344 ... R339, R384 / C384). Leaf B is the mirror image, with its own strap row at y 100.5. C350 moved to y 95.55, and R381 / R385 moved 0.1 mm. | 24 parts closer than 3.0 mm (closest R356, 0.625 mm), **now 0**. The closest part is R397, at **3.335 mm** (courtyard to y 105). |
| V2 (rf_si-1) | The HUBA lane moved to y 1.72 and the HUBB lane to y 103.28. The L1 GND strip between each lane and the board edge is stitched to L2 at a pitch of 3.0 mm or less: A has 25 vias at y 0.73 (x 133.9-200.9), B has 20 vias at y 104.27 (x 146.8-199.0). | HUBA was 0.22 mm, with 140.2 mm of track under 1.0 mm; now **1.039 mm**. HUBB was 0.21 mm, with 105.5 mm under 1.0 mm; now **1.040 mm**. T1-T8 are 9.16-9.20 mm from the plane edge. |
| V3 | Vias moved off the lands: the C335 / C355 rail via, the north via rows, and C350's via, now at (130.35, 96.6). | 14 vias were below 0.10 mm (worst -0.21 mm). **Now 0 of 175** are below, and the smallest web is **0.105 mm**. |
| V4 (rf_si-2) | The twists moved onto the edge lanes. HUBA is at (137.0, 1.97), travelling W. HUBB is at (149.9, 103.03); it was at (150.75, 103.75). Each twist has GND vias placed next to its own vias (`twist_returns`). LEAFB_EN left the twist: it now runs on L4 along y 101.05, outside the ring. | GND via distance per twist via: A **0.757-0.840 mm**, B **0.75-0.864 mm**. Before, there was none within 0.6-1.0 mm (the nearest was 1.39-1.95 mm). GND vias on each L3 island: A was 3, **now 5**; B was 2, **now 6**. L4 ring: A **228/228, one piece**; B was 0/238, **now 228/228, one piece**. B3: 2 vias per line, L4 3.016 / 0.600 mm. The farthest twist via from the hub pin is A 5.48 / 4.40 mm and B 8.94 / 8.23 mm (the limit is 10 mm). |
| V8 (rf_si-6) | T1 / T2 now run on lanes y 10.86 / 12.56, and T7 / T8 on y 92.80 / 94.47. | T1/T2: the edge gap was 0.600 mm over 18.95 mm of lane; it is now **0.94 mm** on the lane, and at least 0.900 mm everywhere outside ESCAPE_U302. T7/T8: was 0.600 mm over 18.71 mm; now **0.91 mm** west of x 136.1. It is still **0.60 mm over 1.7 mm** (x 136.1-137.8), where T7 jogs 0.31 mm south to pass PWR_EN_6's port via (137, 92.0) at 0.505 mm and T8 bends into its pins (**partial**). Other neighbours: T2/T3 0.74, T3/T4 0.95, T5/T6 1.11, T6/T7 0.74 mm, at the borders of the escape zones. |
| V13 (power_thermal-1) | Pin 36: C336 / C356 is at the pin. Pin 29: C335 / C355 moved into the pocket. Pin 5 is not changed, see the note below. | Pad edge to pad edge. Pin 36 to C336 / C356: 0.76 mm, **now 0.74**. Pin 29 to C335 / C355: 0.90 mm, **now 0.49**. Pin 5: nearest capacitor C336 at 3.81 mm, and C331 / C351 at 3.87 / 6.87 mm (**not closed**, unchanged). PLLFILT C338: 2.89, now 2.76. RBIAS R331: 1.80, now 1.71. CRFILT C337: 3.79, unchanged (optional). **Regression: pin 23 to C334 / C354 went from 0.79 to 3.56 mm.** V1 forces this: the north lands span y 3.65-4.55 and the courtyard starts at 3.36, so no capacitor fits north of the hub inside the 3.0 mm band. C334 now feeds pin 23 through the pin-23 via and the L3 rail island. |
| V17 (power_thermal-7) | The LEAFB_EN L4 run in the corridor moved from x 203.0 to **x 202.6**. The L1 hop now leaves the root port (203.45, 44.0) on a 45-degree step to x 203.12, and its via moved from (203.45, 46.2) to **(203.12, 46.2)**. | To VIN_FUSED: 1.2 mm, **now 1.6 mm**. To VIN_RP: was 0.625 mm (via) and 0.75 mm (L1); now **0.955 mm** (via) and **1.08 mm** (L1). The port point itself is 1.40 mm away. **Partial**; see the note below. |
| (other) | PWR_EN_6 / 7: the router now reaches the start vias on L4, so those vias were L4 stubs. `drop_stub_vias()` removes them after routing. | `via_dangling`: 3, **now 1** (as in Phase 3c). PWR_EN_6 has 2 vias (it had 4). |

**Why V13 at pin 5 is not closed.**
- Pin 5 is boxed in between the port 2 escape (pins 3/4) and the port 3 escape (pins 6/7). Both are 0.20 mm
  necks inside ESCAPE_U302.
- A capacitor at the pin would need about 2.7 mm of rail copper within 0.5 mm of those pairs.
- B1 allows 1.5 mm per IC and net, and the rail already uses 1.309 mm of it.

**Why V17 is not closed.**
- The hop via must stay 0.5 mm from HUBB_P (x 202.24, USB90 rule). That needs a via centre at x 203.105 or
  more.
- 1.5 mm from the VIN_RP pour edge (x 204.3) needs x 202.575 or less.
- The via cannot go north of y 45.9, because of the integrator's VMID_A tie on L4 (y 41.9-45.5).
- HUBB stays on x 202, 1.5 mm from the L3 split at x 200.
- Fix for the power owner or the integrator: pull the VIN_RP F.Cu pour back to **x >= 204.85 for
  y <= 48.5** (0.55 mm). After that, every piece of LEAFB_EN is 1.5 mm or more away: via 1.505 mm, L1 hop
  1.51 mm, port 1.84 mm.

**Lengths now.** Leaf pin to port, identical on P and N, skew 0.000 everywhere.

| Pair | Length (mm) | Leaf pin to RTL pin (+ cell 5.777) | Phase 3c |
|---|---|---|---|
| T1 | 81.290 | 87.07 | 87.81 |
| T2 | 42.497 | 48.27 | 49.05 |
| T3 | 3.427 | 9.20 | 9.55 |
| T4 | 41.486 | 47.26 | 47.61 |
| T5 | 41.486 | 47.26 | 47.61 |
| T6 | 3.427 | 9.20 | 9.55 |
| T7 | 41.042 | 46.82 | 47.35 |
| T8 | 80.267 | 86.04 | 86.32 |
| HUBA (leaf part) | 87.181 | root 18.902 + leaf = **106.08**, hub to hub | 107.30 |
| HUBB (leaf part) | 124.323 | root 23.396 + leaf = **147.72**, hub to hub | 148.49 |

All T pairs are 100 mm or less (the longest is T1 at 87.07 mm).

**Other changed numbers.**
- B1 waived copper: +3V3_HUBx is 1.309 mm (was 1.460), with a smallest gap of 0.217 mm. X1_OUT / X2_OUT is
  1.381 mm, unchanged.
- The longest Power neck-down is 0.78 mm, at C356.1.
- Slow lines, L1 / L4 / vias:

  | Net | L1 (mm) | L4 (mm) | Vias |
  |---|---|---|---|
  | LEAFA_EN | 2.84 | 75.82 | 2 |
  | LEAFB_EN | 13.96 | 109.25 | 5 |
  | PWR_EN_1 | 8.96 | 92.66 | 2 |
  | PWR_EN_2 | 2.02 | 58.90 | 2 |
  | PWR_EN_3 | 12.54 | 17.95 | 2 |
  | PWR_EN_4 | 26.48 (L1 only) | - | 0 |
  | PWR_EN_5 | 2.40 | 55.06 | 3 |
  | PWR_EN_6 | 1.86 | 20.77 | 2 |
  | PWR_EN_7 | 13.34 | 34.62 | 2 |
  | PWR_EN_8 | 5.54 | 61.40 | 2 |

- The L3 zones (In2.Cu, priority 12) for the integrator changed:
  - Rail island +3V3_HUB1: (135.4, 1.0)-(158.0, 10.75), 8 corners.
  - Rail island +3V3_HUB2: (124.2, 94.25)-(143.1, 104.0), 8 corners.
  - GND under twist HUBA: (133.24, 0.1)-(137.3, 3.46).
  - GND under twist HUBB: (146.14, 101.54)-(150.2, 104.9).

  LEAFA_3V3 (151.55, 8.15) and LEAFB_3V3 (126.95, 96.85) did not move. layout.py `island_gaps` cuts the
  board's L3 plane around these zones.
- Renders I looked at: both hubs, the leaf-B west block, and the top of the corridor (x 198-206,
  y 40-50).

## 1. Result of the last run (Phase 3c; see Phase 3d fixes above)

| Check | Result |
|---|---|
| kicad-cli DRC, project rules | **0 errors, 45 warnings, 0 unconnected, 0 parity differences**. 199 "missing footprint" entries are ignored because those parts belong to other blocks. |
| warnings | 29 `track_dangling` + 1 `via_dangling`. **All 30 sit at port ends**: 16 pair lines, 8 PWR_EN, HUBA P/N, HUBB P/N, LEAFA_EN, LEAFB_EN. The via is PWR_EN_6's, which sits on its own port. |
| warnings (silk) | 15 `silk_overlap`. All are library silk lines of neighbouring 0402s, 0.09-0.14 mm apart against the 0.15 mm limit. No silk text overlaps. No `silk_over_copper`. |
| region check / net check | PASS / PASS. 78 of 78 footprints placed, none off the 0.05 mm grid. |
| stats | PROBLEMS: none. No net-tied lines. Both B3 twists are whitelisted and pass. |
| B1 waived pin escapes | U302 / +3V3_HUB1 **1.460 mm** (smallest gap 0.227 mm); U302 / X1_OUT 1.381 mm (gap 0.270 mm). U303 is the same: 1.460 / 1.381 mm. All are under the 1.5 mm limit. |
| Power neck-downs | Longest is 1.52 mm, at R364.1 (limit 3.0 mm). |
| Router | Leaf A: 7 nets, 9 vias. Leaf B: 6 nets, 10 vias. Each reports "+3V3_HUB.5 partial: boxed in". That pin is hand-connected (via at the pin to L4 and to the L3 rail island), so DRC finds 0 unconnected. |

Leaf A was proved clean on its own first, and only then was leaf B finished. The final state was checked
again in three ways:
- `USB_LEAVES_ONLY=A`: 0 errors, 0 unconnected, PROBLEMS none.
- `USB_LEAVES_ONLY=B`: 0 errors, 0 unconnected, PROBLEMS none.
- Two consecutive full builds give a byte-identical board (md5 8fb0bcb6...).

## 2. Placement

### Leaf A (strip A, board frame)

- **U302 at (139.25, 6.5), rotation 90.**
  - The downstream edge (pins 1-9) faces the cells (south), with port 1 at its west end.
  - Port 3 (pins 6/7) is directly above the T3 port, so T3 drops straight down (3.8 mm).
  - T1 and T2 run west on two lanes (y 11.2 / 12.56, then 10.0 / 11.36 west of the crystal group, i.e.
    5.1 mm from the hole centre). T4 runs east on one lane (y 11.3).
  - The hub is east of the hole (120, 4.5). The closest part to the hole is Y302, at 7.6 mm from its
    centre.
- **HUBA.**
  - It leaves the root port (201.76 / 202.24, 11.0), goes north through the notch, and runs west along the
    board edge (lane y 0.9). Its tracks stay 0.52 mm from the edge.
  - It turns south into an S leg at x 132.5 and enters pins 31/30 heading east.
  - The **B3 twist sits at the top of the S leg**, travelling south. There are straight 0.1 mm pieces
    before and after it so that the offset lines of both lines meet the twist ends.
  - Two GND vias and an L3 GND island lie under the L4 pieces.
- **West of the hub, below the HUBA entry.**
  - XO and XI run straight west to Y302 at (129.7, 7.0).
  - The PLLFILT / RBIAS / VDDA33(36) row (C338, R331, C336) sits at y 9.55.
  - Its GND bus has vias at both ends.
- **Pocket inside the HUBA turn.**
  - C335 at pin 29.
  - Pin 28's SUSP_IND via.
  - C321 bridged to pins 26/27.
  - The LEAFA_EN via at (136.35, 3.05).
- **North band** (one row at y 2.2, between the hub and the HUBA lane):
  - C321, C334 (pin 23, 0.75 mm neck), R394 (pin 20), R384 and C384 (PWR_EN_4 network).
  - Pins 25/24/22/21/19 drop through a via row onto an **L4 trunk bundle** that ends at the strap row R339
    R338 R336 R345 R344 (x 154.6-159.4, y 3.5).
  - The pull-ups are tied on L1 and the pull-downs have their own GND vias.
- **East columns.**
  - Column x 144 (R393 / R383, C333, R391, C332, C331) and column x 147 (R343, R392, C337, R342), with
    the PWR_EN 100 k / stagger pairs at x 150.2 / 152.6.
  - The bead FB331 and the bulk C330 sit at y 7.6.
  - The LED group R337, R341, D331 sits at y 9.4.
  - TP381 (PWR_EN_1) is at (158, 9.5) and TP384 (PWR_EN_4) at (183, 10). Both have silk labels "EN1" and
    "EN4".
- **L3.**
  - An island of the hub rail (+3V3_HUB1) covers the whole group: rect (134.3, 1.0)-(150.8, 10.3).
  - The bead's +3V3 pad drops to the board's L3 +3V3 plane at (151.55, 8.15). That point is the published
    port LEAFA_3V3.
- **LEAFA_EN** runs on L4 along the board edge (y 1.1), down at x 198.9, to the root's port (200.0, 12.0).
- **PWR_EN lines.**
  - PWR_EN_1, _2 and _3 run on L4 under the lanes and come up through a via just north of their ports.
  - PWR_EN_4 runs on L4 under the HUBA lane to x 183, comes up, and goes over TP384 into its port.

### Leaf B (strip B and the corridor)

- **U303 at (139.25, 98.5), rotation 270.**
  - This is U302 rotated 180 degrees about (139.25, 52.5).
  - Everything that hangs on pins the same way is drawn by leaf A's code through the rotated sub-block,
    so both leaves are the same construction. That covers the crystal row, the pocket, the north band
    (here the south band, at y 102.8), the east columns (here west), and the L3 rail island
    (127.7, 94.7)-(144.2, 104.0).
- **Ports.** Leaf B's ports 1-4 go to T5..T8 (ruling B4):
  - T6 drops straight down.
  - T7 and T8 run west on lanes y 93.11 / 94.47 and pass the hole (120, 100.5) on L1.
  - T5 runs east on y 93.7.
- **HUBB** comes down the corridor (centre x 202), runs west along the board edge (lane y 104), and enters
  the east-facing pins 31/30 after one turn north (leg x 146). **The B3 twist sits on the edge lane** at
  x 147.05-150.75, with its own L3 GND island and one extra GND via.
- **Strap row and C350.**
  - Leaf B's strap row (R364 R365 R356 pull-ups, R358 R359 pull-downs) sits at y 103.4, x 125.1-129.9.
    It is west of the band and outside the hole keep-out (closest part is 4.97 mm from the hole centre).
  - C350 (10 uF bulk) is at (128.85, 95.95) because leaf A's spot falls inside the hole keep-out.
- **LEAFB_EN** runs on L4 from C322's via along the board edge (0.5 mm from it) and over the HUBB twist
  (0.15 mm piece between C360's GND via and the twist, 0.605 mm from the twist's L4). It then goes up the
  corridor at x 203 to the root's port (202.3, 44.0).
- **PWR_EN lines.**
  - PWR_EN_5, _6 and _7 start at the series resistors, run on L4 under the lanes, and come up beside their
    ports.
  - PWR_EN_8 runs on L4 under the strap row and the T8 lane, and passes the hole on L4.
  - TP385 is at (175.5, 96.6) and TP388 at (57, 95.6). Both have silk labels "EN5" and "EN8".

Common to both leaves:
- **Parts.** All parts are on top, and every 0402 is on the 0.05 mm grid. Every 0402 body is at least
  1.00 mm from the QFN body; the closest are C335 / C336 / C355 / C356 at exactly 1.00 mm, and the rest
  are 1.05 mm or more.
- **EP and GND.** The EP has 3 x 3 thermal vias to L2. GND pads go to L2 by the shortest via.
- **Silk and fab.** Passive references are on F.Fab. U3xx, Y3xx and D3xx references are on silk, moved
  clear of other silk. Test pads have functional silk labels, 1.0 mm high.

## 3. PORTS

| Port | Net | x, y | Layer | Dir | Meets |
|---|---|---|---|---|---|
| HUBA_P / HUBA_N | /USB/HUBA_P, _N | 201.76 / 202.24, 11.00 | F.Cu | S | root port (usb.py), same point |
| LEAFA_EN | /USB/LEAFA_EN | 200.00, 12.00 | B.Cu | E | root port LEAFA_EN (dir W) |
| LEAFA_3V3 | +3V3 | 151.55, 8.15 | In2.Cu | - | board L3 +3V3 plane (power via 0.60 / 0.30 from the FB331 +3V3 pad) |
| HUBB_P / HUBB_N | /USB/HUBB_P, _N | 200.69 / 200.21, 44.00 | F.Cu | N | root port, same point |
| LEAFB_EN | /USB/LEAFB_EN | 202.30, 44.00 | B.Cu | N | root port LEAFB_EN (dir S) |
| LEAFB_3V3 | +3V3 | 126.95, 96.85 | In2.Cu | - | board L3 +3V3 plane (power via from the FB351 +3V3 pad) |
| Tk_USB_N / Tk_USB_P, Tk_PWR_EN (k = 1..4) | USB_Tk_N / _P, PWR_EN_k | `floorplan.cell_port(k, ...)`: x 40k+19.76 / +20.24 / +23.0, y 13.0 | F.Cu | S | cell k |
| Tk_USB_N / Tk_USB_P, Tk_PWR_EN (k = 5..8) | same | `floorplan.cell_port(k, ...)`: (180.24 / 179.76 / 177), (140.24 / 139.76 / 137), (100.24 / 99.76 / 97), (60.24 / 59.76 / 57), y 92.0 | F.Cu | N | cell k (B4 transform) |

The copper ends exactly on each port point. Each `track_dangling` / `via_dangling` warning in section 1
lies on one of these points.

## 4. Critical nets

### USB pairs

Every pair is 0.28 / 0.20 on L1 over the L2 GND plane. The only vias are the B3 twists. Lengths are from
the leaf pin to the port, and are identical on P and N.

| Pair | Length (mm) | + cell 5.777 = leaf pin to RTL pin | Skew | Neck 0.20 / 0.15 (escape zone) | Closest other signal outside the escape zone | Pour |
|---|---|---|---|---|---|---|
| T1 | 82.033 | **87.81** | 0.000 | - | 0.600 (T2) | 0.400 |
| T2 | 43.271 | **49.05** | 0.000 | 1.14 mm | 0.600 (T1) | 0.400 |
| T3 | 3.777 | **9.55** | 0.000 | 1.14 mm | 0.688 (T4) | 0.400 |
| T4 | 41.836 | **47.61** | 0.000 | - | 0.620 (PWR_EN_1 track) | 0.400 |
| T5 | 41.836 | **47.61** | 0.000 | - | 0.645 (PWR_EN_5 via) | 0.400 |
| T6 | 3.777 | **9.55** | 0.000 | 1.14 mm | 0.688 (T5) | 0.400 |
| T7 | 41.574 | **47.35** | 0.000 | 1.14 mm | **0.505** (PWR_EN_6 via on its port, see deviations) | 0.400 |
| T8 | 80.547 | **86.32** | 0.000 | - | 0.600 (T7) | 0.400 |
| HUBA (leaf part) | 88.395 | root 18.902 + 88.395 = 107.30 hub to hub | 0.000 | - | 0.600 (R394.1 PRTPWR4 pad) | 0.400 |
| HUBB (leaf part) | 125.096 | root 23.396 + 125.096 = 148.49 hub to hub | 0.000 | - | 0.605 (+3V3_HUB2 via) | 0.400 |

- All eight leaf-to-RTL lengths meet the B5 target of 100 mm or less; the longest is T1 at 87.8 mm.
- HUBA and HUBB are hub-to-hub links, so the B5 length rule does not apply to them. Their full lengths
  are stated in the table.
- The P-N gap is 0.20 mm, or 0.15 mm in the 1.14 mm necks inside the escape zones.
- Inside the escape zones the B1 waiver applies. The smallest gap there is 0.227 mm, between
  +3V3_HUB.pin 5 copper and HUBx_N / T2 / T3 / T6 / T7. That copper totals 1.46 mm, against the 1.5 mm
  limit.
- The "closest other signal" column measures edge to edge, to non-GND copper (tracks, vias and pads) on
  the same layer, outside ESCAPE_U302 and ESCAPE_U303. The script is in the session scratchpad and is
  reproduced in section 8.

### Hub-to-hub twists (B3)

| Link | Twist at | Vias per line | L4 per line | L3 GND island | Farthest via from the hub pin |
|---|---|---|---|---|---|
| HUBA | (132.5, 1.25), travelling S | 2 / 2 | P 3.186, N 0.600 mm | yes, (130.45, 1.0)-(134.1, 5.05) | 5.51 mm (U302.31), 5.92 mm (U302.30) |
| HUBB | (150.75, 103.75), travelling W | 2 / 2 | P 3.186, N 0.600 mm | yes, (146.75, 101.7)-(151.35, 105.0) | 9.84 mm (U303.31), 9.08 mm (U303.30) |

### Support parts at the hub (pad of the part to the pin centre, same in both leaves except pin 5)

| Part (A / B) | Pin | Distance | Note |
|---|---|---|---|
| C331 / C351 | 5 (VDD33) | **4.28 / 7.30 mm** | Pin 5 sits between two pairs. It is reached by a via at the pin (on the L3 rail island) and an L4 trace to the capacitor. See deviations. |
| C332 / C352 | 10 | 1.52 | |
| C333 / C353 | 15 | 1.52 | |
| C334 / C354 | 23 | 1.55 | 0.75 mm neck. |
| C335 / C355 | 29 | 1.76 | |
| C336 / C356 | 36 | 1.60 | |
| C321 / C322 | 26 / 27 | 1.88 / 1.65 | Pins bridged inside the lands. |
| R331 / R351 | 35 (RBIAS) | 2.66 | Net copper 3.31 mm. |
| C338 / C358 | 34 (PLLFILT) | 3.74 | Net copper 4.79 mm. |
| R391 / R395 | 12 (PRTPWR1) | 1.49 | |
| R392 / R396 | 16 (PRTPWR2) | **4.49** | Column 2; a DC strap (10 k to GND, BC_EN = 0). |
| R393 / R397 | 18 (PRTPWR3) | 1.79 | |
| R394 / R398 | 20 (PRTPWR4) | 1.61 | |
| Y302 / Y303 | 32 (XO) / 33 (XI) | **5.71 / 7.95** | Crystal body 4.95 mm from the QFN body; XO copper 6.92 mm including the C340 branch. See deviations. |
| C340 / C360, C339 / C359 | 32 / 33 | 5.97 / 8.22 | Load capacitors at the crystal pads. |
| R381-R384 / R385-R388, C382-C384 / C386-C388 | PWR_EN network | 5.2-13.5 mm from the hub centre | R384 / C384 (R388 / C388) in the band at the hub; R383 (R387) in column 1. |

### Slow lines

All slow lines are 0.20 mm wide (LEAFB_EN has one 0.15 mm piece of 5 mm).

| Net | L1 (mm) | L4 (mm) | Vias |
|---|---|---|---|
| LEAFA_EN | 3.34 | 75.47 | 1 |
| LEAFB_EN | 3.34 | 126.77 | 1 |
| PWR_EN_1 | 9.31 | 92.66 | 2 |
| PWR_EN_2 | 2.12 | 58.67 | 2 |
| PWR_EN_3 | 12.89 | 17.95 | 2 |
| PWR_EN_4 | 5.81 | 45.95 | 2 |
| PWR_EN_5 | 2.14 | 55.69 | 3 |
| PWR_EN_6 | 6.17 | 15.18 | 4 |
| PWR_EN_7 | 16.01 | 31.42 | 2 |
| PWR_EN_8 | 5.21 | 87.70 | 2 |

(From the final board.) PWR_EN_6 has four vias. The router's link from R386 / C386 to the start via
(126.2, 95.7) hops once on L4 (1.0 mm, west of C386, across another router-drawn L1 link). Then come the start
via, the L4 lane at y 92.45, and the via on its port (137, 92).

## 5. Left for the integrator

1. **Join the PORTS of section 3.**
   - HUBA, HUBB, LEAFA_EN and LEAFB_EN meet the root block's ports point for point.
   - The 16 pair ends and 8 PWR_EN ends meet the cell ports through `floorplan.cell_port`.
2. **L3.** This block publishes four In2.Cu zones at priority 12:
   - Rail island +3V3_HUB1, (135.4, 1.0)-(158.0, 10.75) (Phase 3d; 8 corners).
   - Rail island +3V3_HUB2, (124.2, 94.25)-(143.1, 104.0) (Phase 3d; 8 corners).
   - GND under twist HUBA, (133.24, 0.1)-(137.3, 3.46) (Phase 3d).
   - GND under twist HUBB, (146.14, 101.54)-(150.2, 104.9) (Phase 3d).

   The board's L3 +3V3 plane must stay below them in priority, keep its clearance to them, and reach
   **LEAFA_3V3 (151.55, 8.15)** and **LEAFB_3V3 (126.95, 96.85)**. Those two power vias are the only feed
   of the leaf hubs' bead inputs.
3. **The holes.** The mounting holes (120, 4.5) and (120, 100.5) are not part of this block. No part lies
   within 4.97 mm of their centres. The only copper within 4.5 mm is PWR_EN_8 (L4, 4.1 mm) and the
   router-drawn PWR_EN_7 F.Cu link at x 124 (3.95 mm from the centre, 0.95 mm outside the 6.0 mm pad).
4. **GND pours on L1 / L4 and the L2 plane** come from the planes block. In the standalone they keep
   0.40 mm from every pair.
5. **Full hub-link lengths** (root part + leaf part) are HUBA 106.08 mm and HUBB 147.72 mm (Phase 3d).
   Please check them again after integration.
6. **V17 (Phase 3d).** Pull the VIN_RP F.Cu pour back to x >= 204.85 for y <= 48.5. Then LEAFB_EN's L1 hop
   and its via at (203.12, 46.2) keep 1.5 mm from VIN_RP. Today they keep 0.955 mm (the via) and 1.08 mm
   (L1). The L4 run (x 202.6) is already 1.6 mm from VIN_FUSED.

## 6. Deviations (with the reason)

1. **T7 to PWR_EN_6's via: 0.505 mm**, below the 0.6 mm target; the DRC rule of 0.5 mm passes.
   - The PWR_EN_6 port (137, 92) lies on the strip edge, north of T7's lane.
   - PWR_EN_6 has to cross T7 and T8, so it arrives on L4 and needs a via between the lane and the edge.
     There are only 0.73 mm between T7's copper and the edge.
   - Moving T7 south would put T8 against the PWR_EN start vias.
2. **Pin 5 decoupling** (C331 4.3 mm, C351 7.3 mm, both through a via and L4).
   - Pin 5 is boxed in between port pairs 2 and 3 (D+/D- on both sides, with 0.6 mm spacing to keep).
   - Its via lands on the L3 rail island, which the other five 100 nF capacitors also feed.
   - In leaf B the T8 lane runs where leaf A has C331, so C351 sits west of column 1.
3. **Crystal at 5.7 mm (XO) / 7.95 mm (XI pad, diagonal) from pins 32 / 33**, not within 5 mm.
   - At rotation 90 the HUBA S leg must pass between the hub and the crystal.
   - The crystal body is 4.95 mm from the QFN body, and XO is 0.62 mm below the HUBA entry.
   - B9 accepts up to 6.5 mm with a GND guard for the root crystal. Here the guard is the L1 GND pour
     around the crystal, both GND pads via'd, and L2 GND below.
4. **R392 / R396 (PRTPWR2 strap) at 4.49 mm** from pin 16, and the straps R336-R339 / R342-R345 (and
   their leaf B equivalents) are far from their pins.
   - These are DC straps with no Place field. They sit at the end of an L4 trunk bundle (north pins) or in
     column 2.
5. **LEAFA_EN / LEAFB_EN run all the way to the root's ports**, on L4 along the board edge. They do not end
   at the RESET_N side. They are 0.20 mm wide, 0.5 mm from the edge, and LEAFB_EN has a 0.15 mm piece over
   the HUBB twist.
6. **PWR_EN lines mostly on L4.**
   - Each line must cross the lanes of the other pairs between the series resistor near the hub and its
     port, which lies 3 mm beside its own pair. L2 GND lies between them and the pairs.
   - The L1 portions are the ends at the resistors and the test pads.
7. **The two twists are not in the same place.** Leaf A's is on the S leg (west of the hub); leaf B's is
   on the edge lane (east). Both satisfy B3.
8. **Hub-rail L3 islands** were added under each hub. They are not in the brief, and the integrator's
   plane must respect them (section 5).
9. **Silk.** There are 15 library silk-line overlaps between neighbouring 0402s, 0.09-0.14 mm against
   0.15 mm (warnings; JLC clips or merges them). Fab references overlap in the strap rows (fab layer only).

## 7. Toolkit limitations worked around (core untouched)

- **Router termination.** The router reports "+3V3_HUB.5 partial: boxed in" because pin 5 has no free side
  for it. Pin 5 is connected by hand (via to L4 and the L3 island), and DRC shows 0 unconnected.
- **Router joins in the middle of a track.**
  - When a start via was left in the middle of an L4 track, the router joined on L4 and left the via with
    nothing on L1 (via_dangling) or left a 0.05-0.2 mm stub.
  - Fix: PWR_EN_2 has no start via (the router joins the L4 end), PWR_EN_3 starts at the router's via spot
    beside C383, and PWR_EN_5 starts at a hand via beside R385.
- **Router via near a pair.** The router placed a power via 0.55 mm from T8 for C350. C350's plane via is
  now drawn by hand, at 0.60 mm or more.
- **Silk references.** These are moved after placement with `pcbnew` field calls in `usb_leaves_a.ref_at()`.
  The toolkit's `place()` only keeps or hides them.
- **Twist offsets.** `twist()` offsets a pair polyline per line. A 45-degree chamfer that touches the twist
  end gives mismatched offsets and a 0.13 mm gap, so 0.1 mm straight pieces are kept before and after
  every twist.
- **L3 slivers.** Adjacent islands created a slim L3 GND sliver between the GND island and the rail
  island. The islands now share their top edge and leave a 0.2 mm gap.

## 8. For the reviewer

- **Images reviewed** (in `standalone/usb_leaves/render/`):
  - Full-board top, routes, L1-L4.
  - Zooms with clearly visible 0402 lands:
    - Leaf A hub, 126-162 x 0-13: top, L1, L3, L4.
    - Leaf A east, 156-204 x 0-13.
    - Leaf A west at the hole, 100-135 x 0-13: top, L4.
    - Leaf B hub, 120-160 x 92-105: top, L1, L3, L4.
    - Leaf B west at the hole, 114-134 x 92-105.
    - TP385 and TP388 areas.
    - Corridor south end, 186-206 x 88-105.
    - Notch, 192-206 x 0-16.

  The zoom images are overwritten by each render (`usb_leaves_zoom1_*`); re-run the render commands at the
  top to regenerate them.
- **Pair spacing measurement** (not in the toolkit). It uses shapely over the saved board. For each pair it
  takes the F.Cu / B.Cu track polygons, finds the nearest non-GND copper of another net on the same layer
  (tracks, vias, pads), and subtracts the ESCAPE_U302 / ESCAPE_U303 zone polygons from both sides. It also
  reports the distance to the GND fill, the P-N gap, and the length per line. The numbers in section 4 come
  from it.
- **Points to check by eye.**
  - The B1 waiver of +3V3_HUB1/2 is at 1.46 of 1.5 mm. Any further copper at pin 5 or pin 29 needs a
    re-check.
  - HUBB's twist vias are 9.84 mm from U303.31, against the 10 mm limit.
  - The leaf B strap row is 4.97 mm from the hole centre.
  - The HUBA lane is 0.52 mm from the board edge, and LEAFB_EN is 0.5 mm from it.
- **Unverified.**
  - Real 90-ohm impedance of the 0.20 / 0.15 neck (1.14 mm per line in four pairs) is taken from the stats
    allowance, not computed here.
  - The JLC DFM run on the integrated board is pending.
