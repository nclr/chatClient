# USB root block layout (zone "USB root" x 200-240 / y 0-34, corridor stub x 200-204 / y 34-44)

Status: **done for the root** (second round, rulings B1, B2, B9; Phase 3d: V13 pin 36, U306 text, see
"Phase 3d fixes"). The leaf hubs, strips A / B and the
corridor below y = 44 are a separate block (`blocks/usb_leaves.py`, its own report); they continue from the
PORTS of section 4.

Sources: `design/pcb/blocks/usb.py` (placement, hand-drawn nets, router call, PORTS),
`design/pcb/blocks/usb_geo.py` (pair geometry, chirality, bumps; the twist helpers stay for other users),
`design/pcb/blocks/usb_check.py` (the measurements DRC does not make; quoted below).

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build standalone usb                 # build, fill, DRC, stats, images (about 15 s)
python3 blocks/usb_check.py                             # pair lengths, crystal, LED lines, vias at the pairs, L3, ports
python3 -m octopcb.build --board standalone/usb/usb.kicad_pcb render --zoom 199,10,241,35
```

## Phase 3d fixes (FIXLIST_phase3d section 3.6)

These numbers come from the final run of `standalone usb` and `usb_check.py`. Sections 1-9 below are still
the earlier report. Where a number there differs from this section, this section is current.

**Result.**
- DRC: **0 errors, 12 warnings, 0 unconnected items, 0 parity differences**. The warnings are:
  - 7 `track_dangling` at the port ends, as before.
  - 5 `silk_overlap`, all part outlines that V11 accepts: R320 / D310 / D311 0.135 mm, and R312-R315
    0.14 mm.
  - The U306 text overlap is gone.
- Region check PASS, net check PASS, stats PROBLEMS none.
- Router: 22 nets, 0 incomplete, 162.2 mm, 52 vias.
- The PORTS did not move. `usb_check.py` shows the copper ending on every port point.

| Id | What changed | Measured (before, then now) |
|---|---|---|
| V13 (power_thermal-1), pin 36 | C316 left the NW column (y 23.35). It now sits at **(205.70, 22.45), rot 180**, with pad 1 directly above U301 pin 36. Pin 36 runs straight up into it. The rail enters the pin from the west at y 23.5, through a 0.20 mm neck and then 0.30 mm, from a 0.60 / 0.30 via at (204.0, 23.5); that via is 0.7 mm from HUBA_N and adds no B1 copper. C316's GND pad has its own via at (204.55, 22.9). | Pin 36 to C316, pad edge to pad edge: was 2.62 mm, **now 0.54 mm**. Neck at U301.36: was 2.02 mm, **now 0.80 mm**. Neck at C316.1: 0.55 mm. |
| (room for C316) | Y301, C320 and C319 moved **0.40 mm north**: Y301 is at (205.9, 19.4), the NW column is C319 19.2 / C318 21.25 / R311 22.3. Pins 33-35 now run straight up east of C316 and turn west under the crystal. X_IN takes a 0.12 mm jog to x 207.68 to keep clear of X_OUT at x 208.05. RBIAS (0.15 mm) drops to R311 at x 204.5. | X_OUT, land end to pad: 3.80 mm, **now 4.19 mm** straight (spec rule 10 asks 5 mm or less; B9 allows 6.5 mm). Its copper went from 4.66 to 5.06 mm. X_IN: 3.08, now 3.36 mm straight (copper 3.61, now 4.79). Copper per net: X0_IN 5.61, now 6.79; X0_OUT 6.04, now 6.44; PLLFILT 4.96, now 5.84; RBIAS 3.99, now 5.08 mm. The pad distances did not change: C318 4.01 mm, R311 3.17 mm. Y301 to USB_UP_P: 0.97, now 1.03 mm. |
| Router side effect | The +3V3_HUB0 rail now takes a different path. There is a new via at (205.55, 23.5) and an L4 run to (210.25, 21.8). | The via at (210.25, 21.8) is 0.520 mm from USB_UP_N, which passes the 0.5 mm rule. The B1 waived copper did not change: +3V3_HUB0 1.076 mm (gap 0.211 mm), X0_OUT 0.484 mm. |
| New V11 text overlap (U306) | The U306 reference moved to (220.7, 27.8), above the part and 0.25 mm from U305's outline. | It was 0.145 mm over the U305 outline; **no overlap now**. |
| V9 (dfm_assembly-5) | No change. The FIXLIST makes this optional. Moving C315 out to 1.0 mm would lengthen pin 29's decoupling path. | U301 to C315: 0.80 mm, which the FIXLIST accepts (>= 0.65). Pin 29 to C315: 0.75 mm. |
| V1-V4 | No failure, before or now. | The closest part to the long edges is C320, at 15.695 mm. Distance to the plane edge: HUBA 3.219, HUBB 2.560, USB_CONN 1.501, USB_UP 11.360 mm. Smallest via web: 0.105 mm. |
| V17 (with the leaves) | LEAFB_EN is unchanged on this side. The root's L1 stub to the port (203.45, 41.3-44.0) is 1.40 mm from VIN_RP at the port point. | It closes once the VIN_RP pour is pulled back to x >= 204.85 for y <= 48.5 (usb_leaves.md, Phase 3d). |

**Not in this round.** I did not work these FIXLIST 3.6 decoupling items; my brief named only C316. The
values below are pad edge to pad edge, from my measurement now:
- U301 pins 10 and 15: 2.17 and 2.00 mm.
- Pin 5: 1.69 mm.
- U306 pin 3: 1.94 mm (FIXLIST value).
- PLLFILT C318: 4.01 mm (optional).

**Pair lengths.** These are unchanged, with skew 0.000 and no vias:
- USB_CONN: 16.232 mm.
- USB_UP: 11.488 mm.
- HUBA root part: 18.902 mm. With the leaf part (87.181 mm) the whole hub link is **106.08 mm**.
- HUBB root part: 23.396 mm. With the leaf part (124.323 mm) the whole hub link is **147.72 mm**.

**Render I looked at.** The NW corner, x 199-212 / y 14-26, top and routes:
- C316 sits between the U301 and Y301 courtyards.
- The fan runs 33 / 34 / 35 from east to west and nothing crosses.

## 1. Result of the last run (before Phase 3d; see Phase 3d fixes above)

| Check | Result |
|---|---|
| kicad-cli DRC, project rules | **0 errors, 7 warnings, 0 unconnected, 0 parity differences** (199 "missing footprint" entries ignored: parts of other blocks) |
| warnings | 7 x `track_dangling`, all at port ends: +3V3 (204, 40), HUBA_P, HUBA_N, HUBB_P, HUBB_N, LEAFA_EN, LEAFB_EN |
| silkscreen | no silk_overlap, no silk_over_copper |
| region check / net check | PASS / PASS |
| stats PROBLEMS | **none** |
| B1 waived copper (stats, limit 1.5 mm per IC and net) | U301 / +3V3_HUB0 **1.076 mm** (pins 5 and 29 together, beside HUBB_P and USB_UP_N, smallest gap 0.211 mm); U301 / X0_OUT **0.484 mm** (gap 0.267 mm beside USB_UP_P); nothing else |
| Power neck-downs (L2, limit 3.0 mm per pad) | 11 pads, longest 2.54 mm (C312.1) |
| router | 22 nets routed, 0 incomplete, 160.3 mm, 52 vias, 7 s; 9 nets excluded because they are drawn completely by hand |
| board | 57 footprints, 423 track segments, 79 vias (61 x 0.45/0.20, 18 x 0.60/0.30) |
| track length | Default 329.5 mm (L1 154.8, L4 174.7), Power 67.7 mm, USB90 140.0 mm (**L1 only**) |
| build | `BUILD OK` |

Nets that end at a port or a plane (everything else is complete inside the block): HUBA_P/N, HUBB_P/N,
LEAFA_EN, LEAFB_EN (ports); +3V3 (port + L3 plane); GND (L2 plane).

I looked at the renders in `standalone/usb/render/` (composite, L1 to L4, routes) and at zooms of 12 to 28 mm
width (NW corner, west side, south row, east half, corridor stub), where 0402 pads are clearly visible, and at
a silkscreen + mask render of the whole zone. Fixed after looking: the toolkit's diff-pair compensation bumps
had landed beside the strap pads (HUBB) and the NW part column (HUBA): both pairs are now drawn by
`_pair()` with their one bump in free space; the "HOST" and "HS" labels ran together ("HSHOST"): now 0.8 mm
apart.

## 2. What changed in this round

| Ruling | Done |
|---|---|
| B2 | USB_CONN and USB_UP are plain L1 USB90 pairs, **0 vias, skew 0.000 mm** (16.232 / 16.232 and 11.488 / 11.488 mm); D+ stays on the right of travel from J301 to U301. Both twists, their L4 pieces, their 8 vias, 4 GND vias and both L3 GND islands are gone. Construction as `design/standalone/usb/tools/b2_proof.py`, with one compensation bump row per pair |
| B1 | U301 pins 5, 29 and 32 escape as ordinary tracks inside ESCAPE_U301; each starts just inside its land's outer end and turns away from the pair at once (pin 5 south-west, pin 29 north-east, pin 32 one 45 degree step west). DRC 0 errors, waived length per net within 1.5 mm (section 1) |
| B9 crystal | Y301 moved west of the X_OUT escape: **X_OUT 3.80 mm** from the end of U301 pin 32's land to the Y301 pad (straight), 4.66 mm of copper; X_IN 3.08 mm (3.61 mm copper). Was 6.4 mm |
| B9 LED lines | R320 / R321 moved to the LEDs: **LED_HS_A 1.30 mm, LED_HOST_A 1.45 mm** (were 20.7 / 26.8 mm of router diagonals). The strap side (HS_IND, SUSP_IND) runs as two hand-drawn parallel L4 lines |
| Ports | LEAFA_EN and LEAFB_EN published on L4 at the zone border; HUBA, HUBB and +3V3 ports unchanged to the micrometre (`usb_check.py`: copper ends on each point) |
| Region | Root zone + corridor stub only (the leaf parts are no longer this module's), minus a notch x 200-204 / y 0-11 north of the HUBA port (room for the leaf-A continuation), plus the J301 tab x 240-241 / y 15.5-26.5 |

## 3. Placement (root zone)

Signal flow right to left along y = 20.5: **J301 -> U304 -> L301 -> U301**, unchanged from round 1 (accepted,
B9). Parts moved in this round, each for one of the fixes:

- **NW corner (B9)**. Y301 (24 MHz, 3225) at (205.9, 19.8), rot 0: X_IN bottom-left, X_OUT top-right. Pin 32
  (X_OUT) runs straight up at x 208.05 (0.52 mm from USB_UP_P) beside the crystal and enters X_OUT from the
  east; C320 (X_OUT load) sits right above the X_OUT pad. Pins 33-36 leave in a parallel 45 degree fan under
  the crystal: X_IN turns up into its pad, C319 (X_IN load) hangs west of it; PLLFILT, RBIAS (0.15 mm) and
  VDDA33 continue west to a column at x 202.8: C319 19.6, C318 (PLLFILT) 21.25, R311 (RBIAS) 22.3,
  C316 (VDDA33 pin 36) 23.35, all rot 180 (pad 1 east, GND west). Copper from the pin to the part (outside the
  lands): C316 3.17 mm, R311 3.67 mm, C318 4.62 mm (round 1: about 4.3, 4.1 and 3.9 mm: the crystal took the
  space directly north of pins 32/33). The crystal's two GND pads and every GND pad of the column have
  their own via to L2; the L1 GND pour surrounds the crystal.
- **HUBA trunk** moved to the zone's west edge (centre x 200.9) to make room for that column; one 45 degree jog
  onto x 202.0 at y 13 brings it to the unchanged port.
- **West (B1)**. C311 (pin 5) moved to (202.65, 26.75) so that its GND pad gets a via 0.42 mm from HUBB_P;
  the port-disable straps R312-R315 to x 202.15, rows 27.8 / 28.85 / 29.9 / 30.95 (1.05 mm, the 0402 courtyard
  is 1.03 mm high). Pins 6-9 fan out in parallel (0.354 mm pitch, 0.154 mm gap) so that pin 5 can turn
  south-west right at its land end.
- **LEDs (B9)**. Series resistors at the LEDs: R321 (237.0, 27.05) between J301 and D311, R320 (237.0, 30.0)
  between D311 and D310, each with its pad 2 straight above the anode. D311 (HOST) is now the upper LED and
  D310 (HS) the lower one, so that the two strap lines (SUSP_IND leaves the hub north of HS_IND) do not
  cross. Silk labels "HOST" / "HS" east of the LEDs.
- **J301 neighbours** R301, R302, D301, D302 snapped onto the 0.05 mm grid (moved by 0.02 mm). Only J301
  itself stays off the grid (edge line on x = 240, accepted B9).
- Unchanged: J301, U304, C306, L301, U301 and its EP vias, the sense / reset chain (C301, R307, R303, R304,
  C302, U305, C303, U306, C304, R305, C305), the test pads TP301-TP305, the south row (C312, R322, R326, C317,
  C313, R323, R327, R324, R325), the east straps (C314, R316, R318, R319), C315, R317, FB301, C310. The
  S11 / S12 / S13 / S17 parts are where round 1 put them.

## 4. PORTS

| Name | Net | Board x, y | Layer | Dir | Meaning |
|---|---|---|---|---|---|
| HUBA_P / HUBA_N | /USB/HUBA_P, _N | 201.76 / 202.24, 11.00 | F.Cu | N | root port 1 -> leaf A; **usb_leaves continues** (B3 twist near U302) |
| HUBB_P / HUBB_N | /USB/HUBB_P, _N | 200.69 / 200.21, 44.00 | F.Cu | S | root port 2 -> leaf B down the corridor; **usb_leaves continues** |
| +3V3 | +3V3 | 204.00, 40.00 | F.Cu | E | **integrator**: +3V3 from the hub LDO (power block); 0.50 mm L1 stub and two 0.60/0.30 vias into the L3 +3V3 plane |
| LEAFA_EN | /USB/LEAFA_EN | 200.00, 12.00 | B.Cu | W | **integrator**: join on L4 to the leaf engineer's LEAFA_EN port (U302 RESET_N / VBUS_DET, C321, strip A) |
| LEAFB_EN | /USB/LEAFB_EN | 203.45, 44.00 (integrator change, BOARD.md) | F.Cu | S | **integrator**: join on L4 down the corridor to the leaf engineer's LEAFB_EN port (U303, C322, strip B) |
| +3V3_PLANE | +3V3 | 202.00, 36.00 | In2.Cu | C | the L3 +3V3 region of the usb zones (moved from (202, 60) into this block's region) |
| GND | GND | 210.00, 10.00 | In1.Cu | C | L2 ground |

Port tracks: USB pairs 0.28 mm, LEAF*_EN 0.20 mm, +3V3 0.50 mm. `ALLOW_UNCONNECTED = []`: none needed, the
far ends are not on this board.

## 5. Critical nets (`usb_check.py` and stats)

| Net | From -> to | Layer | Width | Length P / N (mm) | Skew | Vias |
|---|---|---|---|---|---|---|
| USB_CONN_P / _N | J301 (B6+A6 / A7+B7) -> U304 (pass-through) -> L301 pads 2 / 1 | L1 | 0.28 (0.20 receptacle links, 3.36 mm) | 16.232 / 16.232 | 0.000 | 0 |
| USB_UP_P / _N | L301 pads 3 / 4 -> one left turn -> U301 pins 31 / 30 | L1 | 0.28 | 11.488 / 11.488 | 0.000 | 0 |
| HUBA_P / _N | U301 pins 2 / 1 -> west edge -> port (y 11) | L1 | 0.28 | 18.902 / 18.902 | 0.000 | 0 |
| HUBB_P / _N | U301 pins 4 / 3 -> corridor stub -> port (y 44) | L1 | 0.28 | 23.396 / 23.396 | 0.000 | 0 |
| X0_OUT | U301.32 -> Y301.3 (+ C320) | L1 | 0.20 | 4.66 mm to the pad edge (3.80 straight) | - | 0 |
| X0_IN | U301.33 -> Y301.1 (+ C319) | L1 | 0.20 | 3.61 mm (3.08 straight) | - | 0 |
| RBIAS | U301.35 -> R311 | L1 | 0.15 | 3.67 | - | 0 |
| PLLFILT | U301.34 -> C318 | L1 | 0.20 | 4.62 | - | 0 |

- Connector to U301: 27.7 mm of pair (spec 03 6.2 rule 3: <= 50 mm). Compensation: one row of 45 degree
  bumps per pair (USB_CONN on N between U304 and L301, USB_UP on N on the run west of L301, HUBA on N at
  y 14-17, HUBB on P at y 36.5-39.5 in the stub; height 0.48 mm, spec 03 rule 5 allows 3 w = 0.84 mm).
- Every USB90 track has only +3V3 copper on L3 beneath it (no split under a pair inside this block; stats
  and `usb_check.py`). L2 is solid GND.
- Vias beside the pairs (edge to edge, `usb_check.py`): nearest GND via 0.345 mm (C319's, beside HUBA_N;
  the 0.30 mm guideline is met everywhere); nearest other-net via +3V3_HUB0 0.520 mm, CC2 0.611 mm, VBUS_UP
  0.684 mm (DRC rule 0.50 mm outside the escape zones).
- HUBA_P to HUBB_N where the two pairs leave U301 together: 0.24 mm, everywhere (round 1 had 0.16 mm,
  accepted under B9; the jogs that caused it are gone).
- USB_UP corner: pin 29's escape (+3V3_HUB0, to C315) and pin 32's (X_OUT) lie closer than 0.5 mm to the pair
  only inside ESCAPE_U301 (waived lengths in section 1).

Other hand-drawn nets (L4 unless stated): LEAFA_EN 50.8 mm (+2.1 mm L1), LEAFB_EN 44.2 mm (+1.5 mm L1),
SUSP_IND 24.4 mm, HS_IND 23.1 mm (plus their short L1 pieces), LED_HS_A 1.30 mm and LED_HOST_A 1.45 mm on
L1. LEAFA_EN / LEAFB_EN are 2.2 ms enables behind 22 k; the topology (R324 west of R325 but LEAFA_EN going
north-west and LEAFB_EN south-west, the south row's GND vias occupying the strip along the zone edge)
forces the long way: LEAFB_EN runs along the south edge only east of the south row, then between U301's
south pins and the row; LEAFA_EN hops over it on L1 at R324.

The router (r8) did the rest: GND (25 vias), +3V3_HUB0 rail, +3V3 to L3, the straps, CC1/CC2 TVS, the
sense / reset chain (HUB_RST_N 19.9 mm, VBUS_OK 19.7 mm, VBUS_UP 14.3 mm, VBUS_SENSE 8.4 mm).

## 6. Left for the integrator

- +3V3 from the hub LDO (power block) to the port (204, 40) on L1.
- LEAFA_EN: L4 from (200, 12) to the leaf A port; LEAFB_EN: L4 from (202.3, 44) down the corridor to the leaf
  B port (ports of `blocks/usb_leaves.py`).
- HUBA / HUBB are continued by the leaves engineer from the ports, not by the integrator.

## 7. Deviations from ARCHITECTURE sections 7 and 11

| # | Deviation | Reason |
|---|---|---|
| D1 | J301 centre at y = 21, not "about y = 14" | accepted B9 (hole (236, 4) and fiducial (232, 12) keep-outs) |
| D2 | J301 courtyard 0.78 mm beyond x = 240 (region tab) | accepted B9 (mid-mount mouth) |
| D3 | HUBB runs at x 200.45 (the published port), so its N line's edge is 0.07 mm from the L3 split line x = 200 (cell VMID / usb +3V3) for 18 mm (y 26.4-44). Not under the split, L2 solid GND between | port fixed by the brief; moving it east would need the leaves engineer to move too. HUBA now keeps 0.52 mm from the same line |
| D4 | C318 (PLLFILT) 4.01 mm from its pin, pad edge to pad edge (Phase 3d: C316 is now at pin 36, 0.54 mm) | the crystal (B9) takes the space directly north of pins 32/33; the fan of pins 33-35 runs under it |
| D5 | LEAFA_EN / LEAFB_EN 50.8 / 44.2 mm on L4 | slow enables; the routing topology of section 5 |
| D6 | D310 / D311 swapped (HOST upper, HS lower); R320 / R321 moved from the hub to the LEDs | B9 (short LED lines) without crossing L4 trunks |
| D7 | Region excludes the notch x 200-204 / y 0-11 | the HUBA port must lie on the border; the leaf-A continuation of HUBA turns there |

No twist, no via and no layer change on any USB90 net of this block (7.1 and B2 met).

## 8. Toolkit limitations worked around (toolkit core untouched)

1. **Router escape stubs.** The router gives an escape stub to every fine-pitch pad of a net it routes whose
   centre no track covers (`router._has_copper`), even when a hand-drawn track already connects the pad
   from inside the land. On pins 5, 29 and 32 that put 0.75 mm of extra copper beside the pairs (waived length
   2.5 mm, over the limit). Workarounds in `usb.py`: nets drawn completely by hand are excluded from the
   router (`HAND_NETS`), and pins 5 / 29 (rail, still routed) and J301.A5 (CC1) carry a 0.04 mm "anchor"
   track on the pad centre, inside the land. Suggestion for the toolkit: treat a pad as connected when a
   track end lies inside it.
2. **KiCad diff-pair coupling test.** Since B1 the ESCAPE_U304 zone cuts U304's two pass-through rows (1.9 mm
   apart) at x = 226.41; KiCad then took the two cut pieces as a coupled pair ("diff_pair_gap 1.62 mm"). It
   does not when a track lies across the line between the cut ends: the VCLAMP track now runs on to the
   west end of C306 pad 1 (0.33 mm more copper over that pad). A GND via between the rows at the other end
   did not have the same effect (observed, not explained: KiCad's obstruction test apparently ignores vias).
3. **Diff-pair bump placement.** `blk.diffpair` puts compensation bumps at fixed distances from the start of
   the longest straight; for HUBA / HUBB that was beside parts. `_pair()` in `usb.py` draws the pair and puts
   the bumps where told (`usb_geo.bumped`, added; no existing function renamed or removed).

## 9. For the reviewer

- NW corner zoom (x 199-212, y 14-26): X_OUT beside the crystal's GND pad 2 (0.25 mm), the router's GND via
  under the crystal body between its pads, the 0.15 mm RBIAS track 0.2 mm from VDDA33.
- Pins 5 / 29 / 32 escapes start 0.06-0.08 mm inside their lands' outer ends; the 0.04 mm anchors (section 8).
- LEAFA_EN / LEAFB_EN on L4 under HUBA / HUBB and under U301's south pins (L2 between); the L4 GND pour loses
  one small island inside their loop (x 200.7-203.2, y 30-33).
- HUB_RST_N, VBUS_OK and VBUS_UP are router diagonals of 14-20 mm across the middle of the zone (slow nets);
  they could be hand-drawn next if wanted.
- The pour keeps 0.40 mm from every USB90 track (rule file, DRC clean after fill).
