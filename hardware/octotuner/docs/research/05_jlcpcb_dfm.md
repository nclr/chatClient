# 05 - JLCPCB manufacturability, design rules, sourcing, mechanics, test

Scope: everything that decides whether the OctoTuner board can be ordered from JLCPCB as a finished
assembly: fabrication limits, stack-up and trace geometry, KiCad 9 rule set, PCBA constraints and file
formats, the sourcing route for the two core ICs that JLCPCB does not stock, board outline, test
provisions.

How to read this file

* Every JLCPCB limit quoted here was read from a jlcpcb.com page fetched on 2026-12-01 with `curl`;
  the URL is given as a key (section 0.2). Where a page did not state something, the item is marked
  **UNVERIFIED**; the complete list is in section 9.
* Every C-number, stock figure and price comes from `tools/jlc.py` (or the same catalogue endpoint
  with more fields printed) run on 2026-12-01.
* Numbers are computed by the three scripts in appendices A, C and D; their output is reproduced
  verbatim in appendix B and after each script.
* The KiCad rule file in section 3.3 was loaded and exercised with `kicad-cli pcb drc` (KiCad 9.0.9)
  on a throw-away test board that contains deliberate violations; section 3.4 says which rules were
  seen firing and which were only parsed.

## 0. Result in one page

### 0.1 Decisions

| Topic | Decision | Section |
|---|---|---|
| Fabrication | 4 layers, 1.6 mm, FR-4 TG155, 1 oz outer / 0.5 oz inner, **stack-up JLC04161H-7628** (the JLCPCB default 4-layer build), impedance control ordered (+-10 %), green mask, **ENIG** | 1, 2 |
| Layers | L1 parts + RF + USB pairs; L2 unbroken ground; L3 power pours + ground fill; L4 ground + slow signals, no parts | 2.1 |
| 75 ohm line (RF_ANT, RF_T1..8) | L1 over L2, **w = 0.14 mm**, ground pour on L1 held back **>= 0.40 mm** and stitched: 74.4 ohm as plain microstrip, 72.8 ohm with the pour at 0.40 mm | 2.3 |
| 90 ohm USB pair | L1 over L2, **w = 0.28 mm, gap = 0.20 mm**: 90.9 ohm differential, 32.6 ohm common mode. Neck-down at IC pins 0.20 / 0.15 mm (96.6 ohm), 2 mm at most | 2.3 |
| 50 ohm (reference only) | L1 over L2, w = 0.35 mm: 50.1 ohm | 2.3 |
| Why not a thinner prepreg | On JLC04161H-3313 / -2116 / -1080 a 75 ohm line would be 0.054 / 0.065 / 0.037 mm wide, below JLCPCB's 0.09 mm minimum. 7628 is the only single-ply build on which 75 ohm can be made | 2.2 |
| Vias | signal 0.30 / 0.60 mm; dense, QFN escape, exposed-pad and fence vias 0.20 / 0.45 mm (the smallest size without surcharge); power 0.40 / 0.80 mm | 3.5 |
| QFN exposed pads | vias only in solder-mask-covered streets between the paste windows, tented on both sides; no open via under paste. Upgrade path: JLCPCB "epoxy filled and capped" vias | 3.6 |
| PCBA type | **Standard PCBA**, top side only. Economic is not excluded by any published limit except possibly the stack-up clause, but gives no SPI, a fixed 255 C reflow and sits exactly at its 0.4 mm pin-pitch limit with the RTL2832U | 4.1 |
| Through-hole parts | F connector and DC jack are catalogue parts with assembly type "Wave Soldering"; let JLCPCB fit them | 4.4 |
| Core ICs | Neither RTL2832U (C5151452) nor R860 (C52043392) can be bought from stock. R860: try JLCPCB pre-order (catalogue flags it orderable). RTL2832U: catalogue flags it "no longer manufactured", so Global Sourcing if a distributor offer exists, otherwise consignment. Nothing else may be ordered until both are booked into "My Parts Lib" | 5 |
| Outline | **100 x 160 mm** (Eurocard) target, all three connectors on one 100 mm edge; length is the reserve (100 x 180 keeps the same width). Go / no-go: a finished tuner cell including its fence must fit 25 x 35 mm | 6 |
| Shielding | No complete can is stocked. Fit SMD shield clips (C238199, 1 028 311 in stock) on a stitched ground ring so that folded cans can be pushed on later; do not put a can in the BOM | 6.4 |
| Test | Bare 1.0 mm test pads on every rail and control net, four ground loops, one unpopulated impedance coupon (75 ohm line and 90 ohm pair) | 7 |

### 0.2 Source keys

| Key | Page (all fetched 2026-12-01) |
|---|---|
| CAP | https://jlcpcb.com/capabilities/pcb-capabilities |
| ASM | https://jlcpcb.com/capabilities/pcb-assembly-capabilities |
| IMP | https://jlcpcb.com/impedance (stack-up tables; the static page shows the 1.6 mm, 1 oz outer, 0.5 oz inner selection) |
| CALC | https://jlcpcb.com/pcb-impedance-calculator and https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator ("last updated Nov 10, 2026") |
| VIA | https://jlcpcb.com/help/article/pcb-via-covering |
| SPACE | https://jlcpcb.com/help/article/minimum-spacing-for-smd-components |
| PRICE | https://jlcpcb.com/help/article/pcb-assembly-price ("last updated Oct 22, 2026") |
| FAQ1 / FAQ2 | https://jlcpcb.com/help/article/PCB-assembly-faqs , https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2 |
| TERMS | https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service |
| RAILS | https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order |
| EDGE | https://jlcpcb.com/help/article/specifications-for-adding-process-edges-and-positioning-holes |
| TOOL | https://jlcpcb.com/help/article/47-How-to-add-tooling-holes-for-PCB-assembly-order |
| BOM | https://jlcpcb.com/help/article/bill-of-materials-for-pcb-assembly ; sample files https://static.jlcpcb.com//video/Sample-BOM_JLCSMT.xlsx and https://static.jlcpcb.com//video/JLCSMT_Sample_CPL1.xlsx (both downloaded and read) |
| KBOM | https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad ("last updated Nov 10, 2026") |
| KGBR | https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9 ("last updated Nov 10, 2026") |
| SRC | https://jlcpcb.com/help/article/pcba-parts-sourcing-instruction |
| PRE | https://jlcpcb.com/help/article/what-is-jlcpcb-parts-pre-order-service , https://jlcpcb.com/help/article/pre-ordering-parts-terms-conditions , https://jlcpcb.com/help/article/how-to-build-your-own-parts-library-in-jlcpcb |
| GS | https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service , https://jlcpcb.com/help/article/global-sourcing-parts-order-terms-conditions |
| CON | https://jlcpcb.com/help/article/how-to-consign-parts-to-jlcpcb (outside mainland China), https://jlcpcb.com/help/article/how-to-consign-parts-to-jlcpcb-from-mainland-china , https://jlcpcb.com/help/article/consignment-part-terms-conditions ("last updated Nov 30, 2026") |
| MYP | https://jlcpcb.com/help/article/how-to-use-my-own-parts-for-pcb-assembly-order |
| SHORT | https://jlcpcb.com/help/article/shortage-preference-guide |
| PD | https://jlcpcb.com/partdetail/C5151452 , https://jlcpcb.com/partdetail/C52043392 (and the same page for other C-numbers) |
| BLOG | https://jlcpcb.com/blog/usb3-differential-signaling-design-guide (worked 90 ohm example) |
| NEWS | https://circuitdigest.com/news/the-30-sdr-is-disappearing-as-the-tv-tuner-chips-inside-rtl-sdr-dongles-go-end-of-life (14 Nov 2026) |
| TC / RF / USB / PWR | `01_tuner_core.md`, `02_rf_frontend.md`, `03_usb_hub.md`, `04_power.md` in this directory |

---

## 1. JLCPCB fabrication capability (4-layer rigid FR-4)

All rows are from CAP unless another key is given. "Project" is the value this design uses.

### 1.1 Material, stack-up, copper

| Item | JLCPCB | Project |
|---|---|---|
| Layer count | 1-32 | 4 |
| Finished thickness | 0.4 / 0.6 / 0.8 / 1.0 / 1.2 / 1.6 / 2.0 mm; tolerance +-10 % for >= 1.0 mm (1.6 mm: 1.44-1.76 mm) | 1.6 mm |
| Laminate | FR-4, "grade A laminates from Nan Ya, KB, Shengyi"; the impedance calculator assumes Nan Ya NP-155F for 4- to 8-layer boards and says "the correct material should be selected when ordering" (CALC) | FR-4 TG155 |
| Outer copper (multilayer) | 1 oz or 2 oz | 1 oz |
| Inner copper | 0.5 oz (default), 1 oz, 2 oz; 0.5 oz inner foil is 0.0152 mm thick (IMP, CALC) | 0.5 oz |
| Dielectric constants | prepreg 7628: 4.4; 3313: 4.1; 2116: 4.16; 1080: 3.91 (IMP); core 4.6 (IMP); 2-layer board 4.5 | 7628: 4.4 |
| Solder mask | LPI; Dk 3.8; thickness >= 10 um; calculator values 1.2 mil on laminate, 0.6 mil on copper, 1.2 mil between traces (IMP, CALC) | green |
| Controlled impedance | 4 layers and up; tolerance **+-10 %**; "+-5 % is available upon special request" (CAP FAQ) | ordered, +-10 % |
| Maximum size, 4-layer | 663 x 593 mm | 100 x 160 mm |
| Outline tolerance | +-0.2 mm routed (regular), +-0.1 mm (precision, needs >= 50 x 50 mm and three 1.5 mm tooling holes); V-cut +-0.4 mm | +-0.2 mm |

Controlled-impedance 4-layer stack-ups published on IMP for 1.6 mm, 1 oz outer, 0.5 oz inner. Outer
copper 0.035 mm, inner copper 0.0152 mm in every build. The first row is what JLCPCB builds when no
stack-up is requested; JLC04161H-7628 is the same build under a name.

| Stack-up | L1-L2 prepreg (as pressed) | Core incl. copper | L1-L2 dielectric |
|---|---|---|---|
| "No requirement" | 7628 x1, 0.2104 mm | 1.065 mm (1.1 mm H/H oz with copper) | 0.2104 mm |
| **JLC04161H-7628** | 7628 x1, 0.2104 mm | 1.065 mm | **0.2104 mm, Dk 4.4** |
| JLC04161H-3313 | 3313 x1, 0.0994 mm | 1.265 mm | 0.0994 mm, Dk 4.1 |
| JLC04161H-1080 | 1080 x1, 0.0764 mm | 1.265 mm | 0.0764 mm, Dk 3.91 |
| JLC04161H-2116 | 2116 x1, 0.1164 mm | 1.265 mm | 0.1164 mm, Dk 4.16 |
| JLC04161H-7628A | 7628 0.218 + 1080 0.0764 mm | 0.865 mm | 0.2944 mm |
| JLC04161H-3313A | 3313 0.107 + 3313 0.0994 mm | 1.065 mm | 0.2064 mm |
| JLC04161H-1080A | 1080 0.084 + 1080 0.0764 mm | 1.065 mm | 0.1604 mm |
| JLC04161H-2116B | 2116 0.124 + 7628 0.2104 mm | 0.865 mm | 0.3344 mm |
| JLC04161H-2116C | 2116 0.124 + 1080 0.0764 mm | 1.065 mm | 0.2004 mm |
| JLC04161H-2116E | 2116 0.124 + 2116 0.1164 mm | 0.865 mm | 0.2404 mm |
| JLC04161H-7628E | 7628 0.218 + 7628 0.2104 mm | 0.6 mm | 0.4284 mm |
| JLC04161H-2116D | 2116 0.124 + 7628 0.2104 mm | 0.7 mm | 0.3344 mm |
| JLC04161H-2116A, -7628B, -7628G, -1080B, -7628F, -7628C | three plies, 0.2364 to 0.6464 mm | 0.15 to 1.065 mm | not used here |

Sum of the chosen build: 0.035 + 0.2104 + 1.065 + 0.2104 + 0.035 = 1.556 mm before solder mask.

### 1.2 Tracks, spacing, copper features

| Item | JLCPCB limit | Project rule |
|---|---|---|
| Track width / spacing, 1 oz, multilayer | 0.09 / 0.09 mm (3.5 mil); "3 mil is acceptable in BGA fan-outs" | 0.10 / 0.10 mm minimum; 0.15 mm default clearance |
| Track width tolerance | **+-20 %** ("a 0.1 mm track ... between 0.08 and 0.12 mm") | see 2.4 |
| Pad to track | 0.10 mm | 0.10 mm |
| SMD pad to pad, different nets | 0.15 mm; minimum SMD pad 0.25 x 0.25 mm | 0.15 mm. Note: the 0.4 mm pitch QFN-48 land is 0.20 mm wide (TC), narrower than the 0.25 mm figure; see 9, item 6 |
| Same-net track spacing | 0.25 mm | acute pockets avoided |
| Hatched pour | 0.25 mm width and spacing | solid pours only |
| Copper to routed edge | >= 0.2 mm (V-cut: 0.4 mm) | 0.30 mm copper, 0.50 mm tracks |
| BGA | not applicable | - |

### 1.3 Holes and vias

| Item | JLCPCB limit | Project rule |
|---|---|---|
| Drill diameter, multilayer | 0.15-6.3 mm (0.1 mm only for boards <= 1 mm with ENIG/OSP); larger holes are routed | 0.20 mm smallest |
| Minimum via | 0.15 mm hole / 0.25 mm pad; "preferred min. via hole size 0.2 mm"; pad >= hole + 0.1 mm (0.15 mm preferred) | 0.20 / 0.45 mm |
| Via surcharge | "0.1 mm or 0.15 mm hole size with any size via diameter, and 0.2 mm or 0.25 mm hole size with via diameter less than 0.45 mm, will cost more" | never below 0.20 / 0.45 mm |
| PTH annular ring, multilayer 1 oz | 0.20 mm recommended, 0.15 mm absolute minimum | 0.20 mm (connector pads >= 0.30 mm) |
| Hole tolerance | PTH +0.13 / -0.08 mm; "recommended PTH size >= 0.5 mm" for soldered leads | connector holes sized lead + 0.2 mm |
| Plating | 18 um average in the hole | used in 3.6 |
| Hole position | +-0.075 mm | - |
| Via hole to via hole | 0.2 mm | 0.20 mm |
| Pad hole to pad hole | 0.45 mm | 0.45 mm |
| Via hole to track | 0.2 mm | 0.20 mm |
| PTH to track | 0.28 mm minimum, 0.35 mm recommended | 0.30 mm |
| NPTH to track | 0.2 mm | 0.25 mm |
| Inner layer: via hole to copper | 0.2 mm | zone clearance 0.15 mm around a 0.45 mm via pad gives 0.275 mm |
| Inner layer: PTH pad hole to copper | 0.3 mm | 0.30 mm |
| NPTH | >= 0.50 mm; pad ring around an NPTH >= 0.45 mm if copper is wanted | M3 holes are plated (6.2) |
| Plated slot | >= 0.35 mm wide on multilayer (text also says 0.5 mm, "drawn with a pad"); length >= 2 x width; tolerance +0.13 / -0.08 mm | DC-jack blades: oval pads, >= 1.0 mm wide |
| Non-plated slot | >= 1.0 mm, +-0.2 mm, drawn on the outline layer | none planned |
| Castellated holes, plated edges | >= 0.5 mm holes; board >= 10 x 10 mm; edge plating needs ENIG; neither is available with Economic PCBA (ASM) | not used |
| Rectangular holes | not supported | none |

Via covering (VIA): untented, tented, plugged (mask ink), epoxy filled and capped, copper-paste filled
and capped. Tented: "via holes should ideally be 0.4 mm or less and no larger than 0.5 mm". Plugged:
cannot be used for vias in a pad, for vias with a mask opening on either side, or within 0.35 mm of a
pad opening. Filled and capped: for vias 0.15-0.55 mm, "the default for 6-layer and above", described
for other boards as "complex process, high cost"; the surcharge on a 4-layer board is not stated
(**UNVERIFIED**). HASL next to bare vias needs 0.2 mm; "to achieve clearances lower than 0.2 mm, use
ENIG".

### 1.4 Solder mask and silkscreen

| Item | JLCPCB limit | Project rule |
|---|---|---|
| Mask expansion | "1:1" since an LDI upgrade in June 2025; keep 0.09 mm between a mask opening and a neighbouring trace | 0.025 mm per side |
| Mask bridge (web), 1 oz | 0.10 mm green / red / yellow / blue / purple; 0.13 mm black / white; 2 oz: 0.20 mm | >= 0.10 mm, green only |
| Silkscreen line | >= 0.15 mm | 0.15 mm |
| Silkscreen text height | >= 1.0 mm (40 mil); width-to-height 1:6 preferred | 1.0 mm |
| Pad to silkscreen | 0.15 mm | 0.15 mm, silk clipped by mask on export |

Mask web between QFN lands (appendix D output): 0.4 mm pitch, 0.20 mm lands: 0.200 / 0.150 / 0.100 mm
at 0 / 0.025 / 0.05 mm expansion. KiCad's footprints default to the board-level expansion, so the
board value must be 0.025 mm or less; at 0.05 mm the web is exactly at JLCPCB's limit and may be
removed without notice. 0.5 mm pitch, 0.25 mm lands: 0.200 mm web at 0.025 mm expansion.

### 1.5 Surface finish

Offered: HASL (leaded / lead-free), ENIG, OSP. HASL is not offered for 6+ layers or <= 0.4 mm boards.

**ENIG is chosen.** Reasons, all tied to parts on this board: (1) nineteen QFN packages per board (8 RTL2832U,
8 R860, 3 USB2514B) plus the leadless regulators, eight of them with 0.4 mm pitch and 0.20 mm lands; HASL leaves domed, uneven lands and JLCPCB itself
ties sub-0.2 mm exposed-copper spacing to ENIG (VIA); (2) the RTL2832U's exposed pad is its only ground
(TC), so coplanarity of that joint matters; (3) exposed shield-ring and test-pad copper stays
solderable in storage; (4) Economic PCBA, should it ever be used, lists ENIG for 1.6 mm green boards
(ASM). ENIG gold thickness options (1 u" / 2 u") are an order-form choice; 1 u" is adequate for
soldering (order-form detail, **UNVERIFIED** from memory).

### 1.6 Panel and outline rules that matter here

* Mouse-bite panels: 1.6 or 2 mm between boards; "minimum tooling edge width 3 mm. For SMT assembly at
  JLCPCB, use 5 mm tooling edges, 2 mm tooling holes, and 1 mm fiducials centered at 3.85 mm from the
  panel edges" (CAP, EDGE).
* V-cut: 0.4 mm copper clearance, +-0.4 mm, panel 70 x 70 to 475 x 475 mm, >= 2 mm (3 mm recommended)
  between cuts. Economic PCBA accepts only mouse bites (ASM, FAQ1).
* This board is delivered as a single board with JLCPCB-added rails (4.3); no customer panel.

---

## 2. Stack-up, layer assignment, trace geometry

### 2.1 Layer assignment

| Layer | KiCad | Use | Rules |
|---|---|---|---|
| L1 | F.Cu, 1 oz | all parts; RF_ANT and RF_T1..8; all USB pairs; short local power; ground pour stitched to L2 | controlled-impedance nets never leave this layer |
| L2 | In1.Cu, 0.5 oz | **ground, unbroken** | no tracks, no splits, no slots; only via antipads. The one deliberate opening is the antipad of the F-connector centre pin (2.5) |
| L3 | In2.Cu, 0.5 oz | power pours (VMID, +3V3 hub, +5V_RF feed, VIN_PROT), remaining area ground | a pour boundary may not run under an RF line or a USB pair even though L2 is in between (TC rule 8: +1V2 stays inside its cell) |
| L4 | B.Cu, 1 oz | ground pour; slow signals (PWR_EN, OC, LEDs, I2C straps); tented via bottoms of the exposed pads | no parts, no HS pairs, no RF |

L2 and L3 are 1.065 mm apart, so the L2/L3 pair is not a useful plane capacitor (appendix B has no
entry for it; with Dk 4.6 it is 8.85e-12 x 4.6 / 1.065e-3 = 3.8e-8 F/m2 = 3.8 pF per cm2). Decoupling is done at the
pins on L1 with vias into L2, as TC and PWR already require. Copper is balanced by construction: two
plane layers inside, poured ground on both outer layers (TERMS note 5 on warpage).

Why L3 is not a second ground plane with power routed as tracks: PWR needs wide VMID copper for 2.6 A
and nine regulator inputs; pours on L3 give that without consuming L1 or L4 area. Ground fill on L3
is stitched wherever a power pour ends.

### 2.2 Stack-up selection (computed, appendix B section 1)

Width of a 75 ohm and of a 50 ohm microstrip on L1 over L2, JLCPCB calculator parameters (1.6 mil
copper, trapezoid 0.7 mil, mask 1.2 / 0.6 mil with Dk 3.8):

| Stack-up | L1-L2 | 75 ohm width | 50 ohm width | Verdict |
|---|---|---|---|---|
| **JLC04161H-7628** | 0.2104 mm | **0.137 mm** | 0.351 mm | chosen: manufacturable, default build |
| JLC04161H-7628A | 0.2944 mm | 0.213 mm | 0.519 mm | alternative if 0.14 mm lines prove too lossy or too variable; not the default build |
| JLC04161H-2116B | 0.3344 mm | 0.250 mm | 0.597 mm | as above |
| JLC04161H-7628E | 0.4284 mm | 0.323 mm | 0.763 mm | too far from the plane for 0.4 mm pitch escapes and decoupling |
| JLC04161H-2116 | 0.1164 mm | 0.065 mm | 0.186 mm | **not manufacturable** for 75 ohm (limit 0.09 mm) |
| JLC04161H-3313 | 0.0994 mm | 0.054 mm | 0.159 mm | **not manufacturable** for 75 ohm |
| JLC04161H-1080 | 0.0764 mm | 0.037 mm | 0.117 mm | **not manufacturable** for 75 ohm |

Reasons for 7628 over the thicker builds: it is the build JLCPCB makes by default (lowest cost and
turn time according to CALC: "the first stack-up ... has lowest cost and quickest turn-around"; and
ASM restricts Economic PCBA to "standard stack-up only"), it keeps the reference plane 0.21 mm under
every decoupling capacitor and QFN escape, and it gives a 90 ohm pair of practical size (0.28 / 0.20
mm). The price is a narrow 75 ohm line; section 2.4 shows the tolerance and loss that follow from it,
and both are acceptable for source-terminated lines after the LNA (RF section 5.4).

### 2.3 Final geometries (JLC04161H-7628, L1 referenced to L2)

All from appendix B sections 2 to 4.

| Net class | Structure | Width | Gap | Computed | Use |
|---|---|---|---|---|---|
| RF75 | microstrip, ground pour >= 0.60 mm away or absent | 0.14 mm | - | 74.4 ohm (0.60 mm pour: 73.9 ohm), eeff 3.27 | RF_ANT, RF_T1..8 |
| RF75 | same line, coplanar ground at the DRC minimum | 0.14 mm | 0.40 mm to pour | 72.8 ohm, eeff 3.18 | wherever the L1 pour runs alongside |
| RF75, true GCPW (not used) | coplanar with lower ground | 0.12 mm | 0.30 mm | 75.0 ohm | listed for completeness; narrower and no better |
| USB90 | edge-coupled microstrip | 0.28 mm | 0.20 mm | Zdiff 90.9 ohm, Zodd 45.5, Zeven 65.2, **Zcommon 32.6 ohm** (USB 2.0: 90 ohm +-15 %, 30 ohm +-30 %) | all nine HS pairs |
| USB90 neck-down | edge-coupled microstrip | 0.20 mm | 0.15 mm | Zdiff 96.6 ohm | <= 2 mm at 0.4 / 0.5 mm pitch pins (USB rule 8). 0.20 / 0.20 mm would be 103.9 ohm: do not use |
| 50 ohm reference | microstrip | 0.35 mm | - | 50.1 ohm (with pour at 0.40 mm: 49.1 ohm) | only if a 50 ohm test port is added (7.2) |

One width serves both RF cases: 0.14 mm stays within 3 % of 75 ohm whether the pour is absent or at
0.40 mm. The DRC rule therefore fixes the width at 0.14 mm and the pour clearance at >= 0.40 mm.

Agreement with the other subsystem files: USB (appendix B there, a different solver, rectangular trace,
20 um mask) found 90.6 ohm for 0.28 / 0.20 mm; this file finds 90.9 ohm. TC and RF used the
zero-thickness Hammerstad formula without mask and quoted 0.15 mm (TC) and "0.20 mm = 73 ohm" (RF);
with copper thickness, etch-back and solder mask included the answer is 0.14 mm, and 0.20 mm would be
65 ohm. **The cell and front-end layouts must use 0.14 mm.**

### 2.4 Tolerance and loss (appendix B sections 5 and 6)

| Geometry | Nominal | Width +-0.02 mm | Prepreg +-10 % | Dk +-0.2 | RSS | Sum |
|---|---|---|---|---|---|---|
| 75 ohm, 0.14 mm microstrip | 74.4 ohm | -+3.7 | +-3.1 | -+1.3 | +-5.0 ohm (6.7 %) | +-8.1 ohm (10.9 %) |
| 75 ohm, 0.14 mm, pour at 0.40 mm | 72.8 ohm | -+3.8 | +-2.7 | -+1.3 | +-4.9 ohm (6.7 %) | +-7.8 ohm (10.7 %) |
| 50 ohm, 0.35 mm | 50.1 ohm | -+1.5 | +-2.8 | -+1.0 | +-3.3 ohm (6.6 %) | +-5.2 ohm (10.4 %) |
| 90 ohm pair, 0.28 / 0.20 mm | 90.9 ohm | -+4.7 | +-2.8 | -+1.5 | +-5.7 ohm (6.2 %) | +-9.0 ohm (9.9 %) |

The +-0.02 mm width, +-10 % prepreg and +-0.2 Dk spreads are assumptions chosen to bracket a normal
FR-4 process; JLCPCB publishes only the board-thickness tolerance (+-10 %), a track-width tolerance
of +-20 % and the +-10 % impedance promise. Applying the published +-20 % literally to the 0.14 mm
line (0.11 to 0.17 mm) gives 80.6 to 69.4 ohm, i.e. +8 % / -7 % from width alone. Conclusions:

* With impedance control ordered, the stated +-10 % (67.5 to 82.5 ohm) is believable and is what the
  RF design must tolerate. A 10 % error on a source-terminated branch gives a reflection coefficient
  of 0.05; RF section 5.5 already carries larger component tolerances.
* USB: 90.9 +-9 ohm worst case stays inside 76.5 to 103.5 ohm.
* What "impedance control" physically includes at JLCPCB (width compensation, test coupon, TDR
  report) is not described on the pages read: **UNVERIFIED**. The order must name the stack-up and
  list the controlled structures (section 4.9).

Loss, dB per 100 mm, smooth copper, tan delta 0.020 assumed for the laminate (**assumption**;
not published on the pages read):

| Line | 200 MHz | 500 MHz | 862 MHz |
|---|---|---|---|
| 7628, 75 ohm, 0.14 mm | 0.18 | 0.33 | 0.50 (conductor 0.24 + dielectric 0.25) |
| 7628, 75 ohm, 0.14 mm with pour at 0.40 mm | 0.18 | 0.33 | 0.50 |
| 7628A, 75 ohm, 0.21 mm | 0.14 | 0.28 | 0.42 |
| 7628 with L2 removed under the line (reference L3, 1.02 mm wide) | 0.08 | 0.18 | 0.30 |
| 7628, 50 ohm, 0.35 mm | 0.15 | 0.30 | 0.46 |

Copper roughness is not modelled; expect the conductor part to be 20 to 50 % higher in practice
(general experience, not computed). For the floorplan of section 6 the longest branch is 114 to
122 mm: 0.6 dB at 862 MHz, and the spread between the shortest and longest branch is 0.45 to 0.5 dB
(appendix D output). RF's link budget has +3.8 dB of gain to the tuner port at 862 MHz before
this loss; RF must subtract up to 0.6 dB (0.9 dB with a roughness allowance) from the far cells.

### 2.5 The wide-line alternative, and why it is rejected

RF rule 1 asks whether the branch lines could be referenced to L3 through an L2 cut-out to get a
wider trace. Computed: 1.02 mm wide, 75.4 ohm, 0.30 dB per 100 mm at 862 MHz instead of 0.50 dB.
The saving on the longest branch is 0.25 dB. The cost (appendix B section 7):

| Two parallel 75 ohm lines, 100 mm, no guard | edge-to-edge | near-end coupling | far-end coupling at 862 MHz |
|---|---|---|---|
| 0.14 mm lines over L2 | 0.60 mm | -26.1 dB | -22.4 dB |
| | 1.00 mm | -33.6 dB | -27.6 dB |
| | 1.50 mm | -39.7 dB | -33.0 dB |
| 1.02 mm lines over L3 | 1.50 mm | -17.6 dB | -17.8 dB |
| | 3.00 mm | -25.4 dB | -21.2 dB |
| | 5.00 mm | -32.3 dB | -26.0 dB |
| | 8.00 mm | -39.0 dB | -31.9 dB |

For the same isolation the wide lines need five times the spacing (8 lines at 8 mm: 8 x 1.02 + 7 x 8 =
64 mm of board width instead of 15 mm), they open L2 along the whole spine, and their reference is L3,
the layer that carries the switching-regulator pours. The star already limits
tuner-to-tuner isolation to about 22 dB (RF section 0); the branch routing must not be the weaker
link, so the target is <= -30 dB: **0.14 mm lines, >= 1.5 mm edge to edge, a grounded guard strip with
vias in each gap.** The wide-line option is rejected.

### 2.6 Discontinuities (appendix B section 8)

* 0402 land (0.6 x 0.5 mm) on a 75 ohm line: about 48 fF excess, -j3.8 kohm at 862 MHz, return loss
  about 40 dB. SOT-363 land: 23 fF. 0603 land: 149 fF, 30 dB. No L2 cut-outs under 0402 or SOT lands;
  RF's allowance of 0.3 pF per node (RF rule 2) is not reached. Avoid 0603 and larger parts in series
  in the 75 ohm path except where RF asks for them (R1 is 1206 but shunt at the connector, where RF
  already books 0.8 pF).
* F-connector centre pin (hole 1.19 mm, RF 2.1; pad 1.8 mm): coaxial estimate through 1.6 mm of FR-4
  with plane antipads of 3.0 / 4.0 / 5.0 mm: 0.78 / 0.50 / 0.39 pF. **Antipad 5.0 mm diameter on L2,
  L3 and L4, no L1 pour inside it.** RF's model has 0.8 pF at this node, so 0.4 pF is inside its
  budget. The estimate ignores the pin's inductance (which partly compensates the capacitance)
  and the four ground legs: their centres are 5.39 mm from the pin, so with 3.4 mm leg pads the
  antipad could be at most about 7 mm; 5.0 mm leaves a ring of ground copper between it and the legs.
* lambda/20 on these lines (eeff 3.27): 41.5 mm at 200 MHz, 16.6 mm at 500 MHz, 9.6 mm at 862 MHz.
  Fence-via pitch 5 mm (RF rule 7, TC rule 12, USB rule 9) is confirmed.

### 2.7 Comparison with JLCPCB's own calculator

The calculator is an interactive page whose results come from a server-side solver; it could not be
driven from this machine, so **no JLCPCB calculator output was obtained for JLC04161H-7628
(UNVERIFIED)**. What was done instead:

1. The solver in appendix A uses the parameter set JLCPCB publishes for the calculator (copper 1.6 mil,
   top width = base - 0.7 mil, mask 1.2 / 0.6 / 1.2 mil with Dk 3.8, prepreg Dk 4.4, 0.2104 mm).
2. It reproduces the Hammerstad-Jensen closed form for bare rectangular lines within 0.2 to 0.7 %
   (appendix B section 0).
3. It reproduces the one worked example JLCPCB publishes (BLOG: h = 0.20 mm, w = 0.33 mm, s = 0.31 mm,
   "90 ohm" differential, "50.47 ohm" single-ended): 89.4 ohm and 50.2 ohm, with Dk 4.4 assumed
   because the blog does not state it.

Before the order: enter the three structures of section 2.3 in the calculator (4 layers, 1.6 mm,
inner 0.5 oz, outer 1 oz; stack-up JLC04161H-7628; "Coplanar Single Ended" 75 ohm on L1 with
reference L2 and a 0.40 mm copper gap; "Differential Pair (Non coplanar)" 90 ohm with 0.20 mm
spacing). If JLCPCB's width differs from 0.14 or 0.28 mm by more than 0.02 mm, use JLCPCB's number
and change the two rules in section 3.3. The calculator accepts 20 to 90 ohm single-ended and 50 to
150 ohm differential (CALC), so both targets are inside its range.

---

## 3. KiCad 9 design-rule set

### 3.1 Board setup (File > Board Setup), values for the `.kicad_pro`

Physical stack-up (Board Setup > Physical Stackup), for documentation and length calculations:

| Item | Thickness | Material |
|---|---|---|
| F.Mask | 0.015 mm | green LPI, Dk 3.8 |
| F.Cu | 0.035 mm | |
| dielectric 1 | 0.2104 mm | prepreg 7628, Dk 4.4, loss tangent 0.02 (assumed) |
| In1.Cu | 0.0152 mm | |
| dielectric 2 | 1.065 mm less two foils = 1.0346 mm | core FR-4, Dk 4.6 |
| In2.Cu | 0.0152 mm | |
| dielectric 3 | 0.2104 mm | prepreg 7628, Dk 4.4 |
| B.Cu | 0.035 mm | |
| B.Mask | 0.015 mm | |

"Impedance controlled" ticked; finish "ENIG".

Constraints (`board.design_settings.rules` in the project file; key names are the ones KiCad 9.0.9
wrote for a new board on this machine):

```json
"rules": {
  "max_error": 0.005,
  "min_clearance": 0.1,
  "min_connection": 0.1,
  "min_copper_edge_clearance": 0.3,
  "min_groove_width": 1.0,
  "min_hole_clearance": 0.2,
  "min_hole_to_hole": 0.2,
  "min_microvia_diameter": 0.2,
  "min_microvia_drill": 0.1,
  "min_resolved_spokes": 2,
  "min_silk_clearance": 0.15,
  "min_text_height": 1.0,
  "min_text_thickness": 0.15,
  "min_through_hole_diameter": 0.2,
  "min_track_width": 0.1,
  "min_via_annular_width": 0.125,
  "min_via_diameter": 0.45,
  "solder_mask_to_copper_clearance": 0.09,
  "use_height_for_length_calcs": true
}
```

Solder mask / paste (Board Setup > Solder Mask/Paste): mask expansion 0.025 mm, minimum web 0.10 mm,
"tent vias" on both sides (KiCad 9: per-via front/back tenting, default from board setup), paste
clearance 0, paste ratio 0. Exposed-pad paste is defined in the footprints (3.6), not by a global
ratio. Microvias and blind/buried vias: not allowed.

Zones: clearance 0.15 mm (0.40 mm to RF75 tracks by rule), minimum width 0.15 mm, thermal reliefs for
through-hole pads only (gap 0.25 mm, spoke 0.40 mm); SMD ground pads of ICs and all exposed pads are
connected solid (TC rule 1: "no thermal-relief spokes"). Island removal: always.

### 3.2 Net classes

`net_settings.classes` (field names as written by KiCad 9.0.9; colour and bus fields omitted):

| Class | Clearance | Track | Via pad / drill | Diff pair width / gap | Assigned by pattern |
|---|---|---|---|---|---|
| Default | 0.15 mm | 0.20 mm | 0.60 / 0.30 mm | 0.20 / 0.20 mm | everything else |
| RF75 | 0.15 mm | **0.14 mm** | 0.60 / 0.30 mm (no vias intended) | - | `RF_ANT`, `RF_T*`, and the segments RF names between J1 and the star that are to be 75 ohm |
| USB90 | 0.15 mm | 0.28 mm | 0.60 / 0.30 mm | **0.28 / 0.20 mm**, via gap 0.25 mm | every `*_P` / `*_N` (or `*_DP` / `*_DM`) net of the nine HS links |
| Power | 0.20 mm | 0.50 mm | 0.80 / 0.40 mm | - | `VIN*`, `VMID`, `+6V2_PRE`, `+5V*`, `+3V3*`, `+1V2*`, `B1_SW`, `B2_SW`, `SW_LX*` |

The class clearance of RF75 and USB90 is deliberately the ordinary 0.15 mm: a class clearance also
applies between the pads of a net and its neighbours, and at a QFN the next pin is 0.20 to 0.25 mm
away. The wide spacings are imposed on tracks only, by the custom rules below. (Found while testing:
with a 0.40 mm class clearance every tuner RF pin would be a DRC error.)

```json
"net_settings": {
  "classes": [
    {"name": "Default", "priority": 2147483647, "clearance": 0.15, "track_width": 0.2,
     "via_diameter": 0.6, "via_drill": 0.3, "microvia_diameter": 0.3, "microvia_drill": 0.1,
     "diff_pair_width": 0.2, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25,
     "bus_width": 12, "wire_width": 6, "line_style": 0,
     "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
    {"name": "RF75", "priority": 0, "clearance": 0.15, "track_width": 0.14,
     "via_diameter": 0.6, "via_drill": 0.3, "microvia_diameter": 0.3, "microvia_drill": 0.1,
     "diff_pair_width": 0.2, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25,
     "bus_width": 12, "wire_width": 6, "line_style": 0,
     "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
    {"name": "USB90", "priority": 1, "clearance": 0.15, "track_width": 0.28,
     "via_diameter": 0.6, "via_drill": 0.3, "microvia_diameter": 0.3, "microvia_drill": 0.1,
     "diff_pair_width": 0.28, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25,
     "bus_width": 12, "wire_width": 6, "line_style": 0,
     "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
    {"name": "Power", "priority": 2, "clearance": 0.2, "track_width": 0.5,
     "via_diameter": 0.8, "via_drill": 0.4, "microvia_diameter": 0.3, "microvia_drill": 0.1,
     "diff_pair_width": 0.2, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25,
     "bus_width": 12, "wire_width": 6, "line_style": 0,
     "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
  ],
  "meta": {"version": 4},
  "netclass_patterns": [
    {"netclass": "RF75", "pattern": "RF_ANT"},
    {"netclass": "RF75", "pattern": "RF_T*"},
    {"netclass": "USB90", "pattern": "USB_*"},
    {"netclass": "Power", "pattern": "+*"},
    {"netclass": "Power", "pattern": "VIN*"},
    {"netclass": "Power", "pattern": "VMID"}
  ]
}
```

The patterns are placeholders that must be aligned with the final net names of the schematic
(USB names its pairs per hub port; PWR's rail names are listed above). A test with this exact
structure (four classes, wildcard patterns) was loaded by `kicad-cli pcb drc` without complaint and
the classes resolved (the rules below fired on `RF_T1`, `RF_T2`, `USB_T1_P/N`, `+5V`).

### 3.3 Custom rules: `octotuner.kicad_dru`

Save next to the board file under the board's base name. Two syntax facts established by testing
with KiCad 9.0.9 and worth knowing before editing: (1) a `#` comment must be on its own line; a
comment placed after a clause on the same line made KiCad drop the whole file silently, and `kicad-cli`
printed no error; (2) the net-name property is `NetName` (`B.Net == 'GND'` is accepted but never true).

```
(version 1)
# OctoTuner - KiCad 9 custom design rules for JLCPCB 4-layer, 1.6 mm, 1 oz outer / 0.5 oz inner,
# stack-up JLC04161H-7628, ENIG, impedance control.
# Source of every limit: https://jlcpcb.com/capabilities/pcb-capabilities (read 2026-12-01).
# "JLC min" = published capability. Where a rule is tighter than JLC min it is a project choice
# (margin, or avoidance of a surcharge) and is marked "project".
# Syntax notes (KiCad 9.0.9): comments must be on their own line; later rules override earlier ones.

# ---------------------------------------------------------------- copper: width and spacing
(rule "JLC track width, outer layers"
	(layer outer)
	(condition "A.Type == 'track'")
	# JLC min multilayer 0.09 mm; project 0.10 mm
	(constraint track_width (min 0.10mm)))

(rule "JLC track width, inner layers"
	(layer inner)
	(condition "A.Type == 'track'")
	# JLC min 0.09 mm; project 0.10 mm
	(constraint track_width (min 0.10mm)))

# The general copper clearance is NOT set here: a custom clearance rule would override (and here
# lower) the net-class clearance. The floor of 0.10 mm is "minimum clearance" in Board Setup and the
# working value of 0.15 mm is the Default net class.

(rule "JLC SMD pad to pad, different nets"
	(condition "A.Type == 'pad' && B.Type == 'pad' && A.Pad_Type == 'SMD' && B.Pad_Type == 'SMD'")
	# JLC min 0.15 mm
	(constraint clearance (min 0.15mm)))

(rule "JLC via to track, different nets"
	(condition "A.Type == 'via' && B.Type == 'track'")
	# JLC "via hole to track" 0.20 mm
	(constraint hole_clearance (min 0.20mm)))

(rule "JLC plated hole to track"
	(condition "A.Pad_Type == 'Through-hole' && B.Type == 'track'")
	# JLC min 0.28 mm, 0.35 mm recommended; inner layer PTH 0.30 mm
	(constraint hole_clearance (min 0.30mm)))

(rule "JLC non-plated hole to copper"
	(condition "A.Pad_Type == 'NPTH, mechanical'")
	# JLC min 0.20 mm; project 0.25 mm
	(constraint hole_clearance (min 0.25mm)))

# ---------------------------------------------------------------- board edge
(rule "JLC copper to routed edge"
	# JLC min 0.20 mm; 0.30 mm for depanelling tolerance (JLC PCBA FAQ part 2, item 14)
	(constraint edge_clearance (min 0.30mm)))

(rule "Tracks to board edge"
	(condition "A.Type == 'track'")
	# project
	(constraint edge_clearance (min 0.50mm)))

# ---------------------------------------------------------------- holes and vias
(rule "JLC via drill and diameter"
	(condition "A.Type == 'via'")
	# JLC min 0.15 mm; 0.20 mm is the "preferred minimum"
	(constraint hole_size (min 0.20mm) (max 6.30mm))
	# 0.20/0.25 mm holes with pads < 0.45 mm carry a surcharge
	(constraint via_diameter (min 0.45mm))
	# JLC: diameter >= hole + 0.10 mm (0.15 mm preferred)
	(constraint annular_width (min 0.125mm)))

(rule "JLC plated pad hole"
	(condition "A.Pad_Type == 'Through-hole'")
	# JLC recommends PTH >= 0.5 mm for soldered leads
	(constraint hole_size (min 0.30mm) (max 6.30mm))
	# JLC multilayer 1 oz: 0.20 mm recommended, 0.15 mm absolute
	(constraint annular_width (min 0.20mm)))

(rule "JLC non-plated hole size"
	(condition "A.Pad_Type == 'NPTH, mechanical'")
	# JLC min NPTH 0.50 mm
	(constraint hole_size (min 0.50mm)))

(rule "JLC hole to hole, vias"
	(condition "A.Type == 'via' && B.Type == 'via'")
	# JLC via hole-to-hole 0.20 mm
	(constraint hole_to_hole (min 0.20mm)))

(rule "JLC hole to hole, pads"
	(condition "A.Type == 'pad' || B.Type == 'pad'")
	# JLC pad hole-to-hole 0.45 mm
	(constraint hole_to_hole (min 0.45mm)))

# ---------------------------------------------------------------- silkscreen
(rule "JLC silkscreen text"
	(layer "?.Silkscreen")
	(condition "A.Type == 'Text' || A.Type == 'Text Box'")
	# JLC min 1.0 mm (40 mil)
	(constraint text_height (min 1.00mm))
	# JLC min line width 0.15 mm
	(constraint text_thickness (min 0.15mm)))

(rule "JLC silkscreen to pad"
	(layer "?.Silkscreen")
	(condition "B.Type == 'pad'")
	# JLC min 0.15 mm
	(constraint silk_clearance (min 0.15mm)))

# ---------------------------------------------------------------- controlled-impedance classes
# widths from docs/research/05_jlcpcb_dfm.md section 2 (JLC04161H-7628, L1 over L2)
(rule "RF75 width on L1"
	(layer "F.Cu")
	(condition "A.NetClass == 'RF75' && A.Type == 'track'")
	(constraint track_width (min 0.14mm) (opt 0.14mm) (max 0.14mm)))

(rule "RF75 only on L1"
	(condition "A.NetClass == 'RF75' && A.Type == 'track' && A.Layer != 'F.Cu'")
	# any RF75 track off L1 is an error
	(constraint disallow track))

(rule "RF75 to other nets"
	(condition "A.NetClass == 'RF75' && A.Type == 'track' && B.Type == 'track' && B.NetClass != 'RF75' && B.NetName != 'GND'")
	# >= 4 w to foreign signals
	(constraint clearance (min 0.60mm)))

(rule "RF75 to coplanar ground"
	(condition "A.NetClass == 'RF75' && A.Type == 'track' && B.NetName == 'GND' && (B.Type == 'zone' || B.Type == 'track')")
	# GCPW gap of the 75 ohm geometry
	(constraint clearance (min 0.40mm)))

(rule "RF75 to RF75"
	(condition "A.NetClass == 'RF75' && B.NetClass == 'RF75' && A.Type == 'track' && B.Type == 'track' && A.NetName != B.NetName")
	# room for a stitched ground guard between branches
	(constraint clearance (min 1.50mm)))

(rule "USB90 pair geometry on L1"
	(layer "F.Cu")
	(condition "A.NetClass == 'USB90' && A.isCoupledDiffPair()")
	(constraint track_width (min 0.20mm) (opt 0.28mm) (max 0.28mm))
	(constraint diff_pair_gap (min 0.15mm) (opt 0.20mm) (max 0.20mm))
	(constraint diff_pair_uncoupled (max 3mm)))

(rule "USB90 intra-pair skew"
	(condition "A.NetClass == 'USB90'")
	(constraint skew (max 0.25mm)))

(rule "USB90 to other nets"
	(condition "A.NetClass == 'USB90' && A.Type == 'track' && B.Type == 'track' && B.NetClass != 'USB90' && B.NetName != 'GND'")
	(constraint clearance (min 0.50mm)))

(rule "USB90 via count"
	(condition "A.NetClass == 'USB90'")
	(constraint via_count (max 2)))

(rule "Power track width"
	(condition "A.NetClass == 'Power' && A.Type == 'track'")
	(constraint track_width (min 0.30mm)))

# ---------------------------------------------------------------- assembly (JLCPCB PCBA)
(rule "Courtyard clearance"
	# courtyards may touch, not overlap
	(constraint courtyard_clearance (min 0.0mm)))
```

### 3.4 What was tested

Test board: 40 x 30 mm, 4 copper layers, built with the `pcbnew` Python module, checked with
`kicad-cli pcb drc --severity-all`. Each rule below reported exactly the planted violation:

| Rule | Planted violation |
|---|---|
| JLC track width, outer layers | 0.08 mm track |
| Tracks to board edge | track 0.1 mm from Edge.Cuts |
| JLC via drill and diameter | via 0.35 / 0.15 mm (three messages: drill, diameter, annulus) |
| JLC SMD pad to pad, different nets | two 0402 footprints 0.1 mm apart |
| JLC non-plated hole to copper | track across the keep-out of an M3 NPTH footprint |
| JLC silkscreen text | 0.6 mm text, 0.1 mm stroke |
| Courtyard clearance | the same two overlapping 0402 footprints |
| RF75 width on L1 | `RF_T2` drawn 0.20 mm wide |
| RF75 only on L1 | `RF_T2` segment on B.Cu |
| RF75 to RF75 | `RF_T1` / `RF_T2` 0.83 mm apart |
| RF75 to coplanar ground | GND track 0.30 mm from `RF_T1` |
| USB90 pair geometry on L1 | pair drawn with 0.35 mm gap |
| Power track width | `+5V` drawn 0.20 mm wide |

Parsed without error but **not exercised** by a planted violation: inner-layer track width,
via-to-track and PTH-to-track hole clearance, PTH hole/annulus, NPTH minimum size,
both hole-to-hole rules, silkscreen-to-pad, RF75 to other nets, USB90 skew, USB90 to other nets, USB90
via count. They use the same property names as the tested rules.

Not expressible as a rule and therefore on the review checklist: QFN-to-neighbour spacing of 1.0 mm
(4.6), fence-via pitch, "nothing on L2", exposed-pad via placement, parts at least 3 mm from the long
edges.

### 3.5 Via sizes

| Use | Pad / drill | Annulus | Notes |
|---|---|---|---|
| Signal, general | 0.60 / 0.30 mm | 0.15 mm | JLCPCB's preferred region; tented |
| Dense areas, QFN escape, exposed-pad streets, RF/USB ground-return vias | 0.45 / 0.20 mm | 0.125 mm | smallest via without surcharge (CAP); tented |
| Ground fence and stitching | 0.60 / 0.30 mm at <= 5 mm pitch (lambda/20 = 9.6 mm at 862 MHz); 2.5 mm pitch on the shield rings | 0.15 mm | tented except on the exposed shield ring, where they sit beside, not in, the solderable strip |
| Power (VMID, VIN) | 0.80 / 0.40 mm, several in parallel | 0.20 mm | PWR 7.3 sets counts; 0.40 mm is the largest hole JLCPCB calls ideal for tenting |
| M3 mounting | 6.0 / 3.2 mm plated | 1.4 mm | section 6.2 |

Open (non-tented) vias: none. JLCPCB order option "via covering: tented". Do not select "plugged": a
via in an exposed pad street has mask on it but is "in a pad", which VIA lists as not pluggable, and
mixed treatment invites a query that delays the order.

### 3.6 Exposed pads of the QFNs: via-in-pad policy

Problem, computed in appendix D: with a 0.10 mm stencil (assumed; JLCPCB's PCBA stencil thickness is
not published on the pages read) and 60 % paste coverage, the solder metal printed on an exposed pad is
0.55 mm3 (RTL2832U, 4.3 mm land), 0.22 mm3 (R860, 2.7 mm land), 0.41 mm3 (USB2514B, 3.7 mm land).
One open 0.20 mm via through a 1.6 mm board can take 0.034 mm3. The arrays TC and USB specify (4 x 4
and 3 x 3) could therefore take 97 %, 139 % and 74 % of the available solder if they filled. They do
not fill completely in practice, but JLCPCB disclaims the outcome twice (TERMS disclaimer 6, FAQ2
item 17: "If there are vias on the pads ... the solder flows into the vias and may cause weak
soldering ... we will continue to proceed with the order"). For a package whose exposed pad is its only
ground this is not acceptable as a default.

Policy for all exposed pads (RTL2832U, R860, USB2514B, the buck converters and LDOs with thermal pads):

1. The copper land is full size. A solder-mask cross ("streets", 0.60 mm wide) divides it into
   2 x 2 windows; one paste aperture per window (appendix D, last block):
   RTL2832U: windows 1.85 mm, paste 1.65 mm squares, 59 % coverage;
   USB2514B: windows 1.55 mm, paste 1.35 mm squares, 53 %;
   R860: windows 1.05 mm, paste 1.00 mm squares, 55 %.
   All inside TC's 50 to 65 % (TC rule 1; TC cites a reference design with four 1.35 mm sub-pads, the
   same idea).
2. Vias (0.45 / 0.20 mm) sit **only in the cross**, covered by mask on L1 (0.075 mm of mask beyond the
   via pad on each side) and tented on L4. RTL2832U and USB2514B: one at the centre and two on each
   arm = 9. R860: one at the centre and one on each arm = 5.
3. No via under a paste aperture, no via in an SMD signal pad anywhere on the board.
4. Electrical and thermal cost of fewer vias (appendix D): 2.4 mohm and 48 K/W (to L2) per via;
   5 vias: 9.7 K/W, 9 vias: 5.4 K/W, 16 vias: 3.0 K/W. With 0.59 W in the tuner (TC calc 10) the
   difference between 5 and 9 vias is 2.5 K. Additional ground vias go immediately outside the package
   corners, joined to the land by copper under the mask.
5. Upgrade if first-article X-ray shows voiding or lifted packages: order "epoxy filled and capped"
   vias (JLCPCB via-in-pad process, 0.15-0.55 mm holes, VIA), which permits vias directly under paste.
   Cost on a 4-layer board **UNVERIFIED**.

Solder-mask-defined windows inside a land are within JLCPCB's limits: street 0.60 mm (minimum web
0.10 mm), via pad 0.45 mm covered with 0.075 mm margin, hole covered with 0.20 mm margin.

---

## 4. JLCPCB PCBA

### 4.1 Economic or Standard

From ASM (table "PCB Assembly Technical Capabilities") and PRICE:

| | Economic | Standard | This board |
|---|---|---|---|
| Sides | single | single or double | top only |
| Layers / thickness | 2, 4, 6 / 0.8-1.6 mm | 1-32 / any | 4 / 1.6 mm |
| Single board size | 10 x 10 to 470 x 500 mm | 70 x 70 to 460 x 500 mm | 100 x 160 mm |
| Panel size | up to 250 x 250 mm | 70 x 70 to 250 x 250 mm | 110 x 160 mm with rails |
| Quantity | 2-50 (1.6 mm green: 2-50) | 2-80 000 | 5-30 |
| Finish / colour | restricted table; 1.6 mm green allows HASL or ENIG | any | green ENIG |
| Stack-up | "standard stack-up only, special stack-up is not supported" | all | JLC04161H-7628 = default build, but with impedance control selected |
| Edge rails, fiducials | "not necessary" | "necessary" | 4.3 |
| Smallest chip | 0402 | 01005 | 0402 |
| Minimum IC pin pitch | **0.4 mm** | 0.35 mm | **0.4 mm** (RTL2832U) |
| Reflow peak | 255 +-5 C, not adjustable | 240 +-5 C | MSL 3 parts |
| Solder paste inspection (SPI) | no | yes | wanted |
| AOI / X-ray for leadless parts | yes / yes | yes / yes | |
| Build time | 1-3 days | >= 4 days | |
| Setup / stencil | USD 8.18 / 1.53 | USD 25.56 / 8.21 (single side) | |
| Feeder fee | USD 3.07 per **extended** part type ("preferred extended" exempt, FAQ1) | USD 1.53 per part type, **basic and extended alike** | |
| Fixture | - | USD 8.21 each: 2 for 1-29 pcs, 3 for 30-99 pcs | |
| Other | combined with other customers' orders in production (TERMS 7) | handling fee if cheaper than Economic + USD 14.93; packing USD 0.50 + 0.00003 x cm2 | |

Catalogue entries of the critical parts all say "PCBA Type: Economic and Standard" (PD: C5151452,
C52043392, C16251, C3174829, C3096093, C165948, C3008207, C238199), so no part forces Standard.

**Recommendation: Standard PCBA.** Not because a published limit forbids Economic, but because:

1. The board carries 19 QFNs whose exposed pad is a functional ground; SPI before placement and the
   lower 240 C profile are the two process differences that bear on exactly that joint.
2. Economic's pin-pitch limit equals the RTL2832U's pitch; there is no margin.
3. Whether a board ordered with impedance control on a named stack-up still counts as "standard
   stack-up" for Economic is not stated (**UNVERIFIED**); Standard removes the question.
4. Cost is not a reason to prefer Economic for this BOM: Standard charges USD 1.53 for every part
   type, Economic USD 3.07 for every extended type; the two are equal when half the BOM lines are
   extended, and this BOM is mostly extended (TC, RF, USB and PWR tables). With the assumed counts of
   appendix D (100 lines, 75 extended): 10 boards cost about USD 349 Standard against 381 Economic in
   assembly fees, parts and bare boards excluded. The X-ray line in that estimate uses a literal
   reading of PRICE and is **UNVERIFIED**.

Minimum order: 2 assembled boards; bare boards are normally ordered in fives and SHORT confirms that
the PCBA quantity may be lower than the PCB quantity. First article: 5 PCBs, 2 assembled (section 5.6).

### 4.2 Parts: basic, extended, minimum quantities, attrition

* "Basic" parts are permanently on the machines; "extended" parts are loaded per order (FAQ1). Under
  Standard PCBA the distinction no longer changes the fee (PRICE), so **the number of unique part
  numbers is what costs money: USD 1.53 each.** Consolidating values (one 100 nF, one 10 nF, one
  1 uF, one bead type across all four subsystems) is worth more than hunting for basic parts.
  The four subsystem files reference 242 distinct C-numbers including rejected candidates; the
  final BOM should land near 100 lines, and every line above that costs USD 1.53 per order.
* Minimum and attrition: "for most of the SMD components, it requires a minimum quantity ... or extra
  parts to cover possible attrition ... When the quantity ... does not reach the minimum quantity,
  it will charge the fixed fee as the minimum Qty required ... unused parts will not be sent" (FAQ2
  item 4). The catalogue endpoint carries two per-part fields that appear to be these numbers,
  `leastPatchNumber` and `lossNumber`: 0603 resistor C25804: 20 / 10; shield clip C238199: 10 / 10;
  BGA2869 C515583: 2 / 0; DC jack C3096093: 2 / 0; RTL2832U, R860, USB2514B, PGA-103+: 0 / 0. The
  interpretation of the two fields is **UNVERIFIED** (no JLCPCB page defines them).
* For consigned and pre-ordered parts JLCPCB says only "each item should have an additional quantity
  of components for attrition or minimum assembly requirement" (CON 3) and publishes no number.
  Own allowance for the two QFNs: 5 % or 5 pieces, whichever is larger (appendix D): 45 for 5 boards,
  85 for 10, 252 for 30.
* Parts missed by the machine are refunded, not re-fitted, and "we will not do a power-on test"
  (TERMS 3 and 4). Boards arrive untested.
* Stock check on the day of the order for the low-stock parts the other files flag: 28.8 MHz crystal
  C3034369 (418), PGA-103+ C3008207 (467), BGA2869 (852). 8 crystals per board: 418 pieces cover 52
  boards before attrition; this is the tightest in-stock line.

### 4.3 Fiducials, tooling holes, edge rails

| Item | JLCPCB statement | This board |
|---|---|---|
| Edge rails | required for Standard; >= 5 mm; "by default, assembled PCBs will be delivered with edge rails attached", removal costs extra (RAILS) | JLCPCB adds two 5 mm rails. **Order remark: rails on the two 160 mm edges only**; the 100 mm connector edge must stay free because J1 and J401 overhang it and are fitted after reflow |
| Fiducials | required for Standard; 1 mm bare copper dot, mask opening 2 mm, three to four near the edges, >= 3.35 mm from the board edge including keep-out (RAILS); on rails 3.85 mm from the panel edge (EDGE); "we'll add fiducial marks" if absent (FAQ1 12) | three on the board itself (not only on the rails, so that they survive rail removal for any later rework): near (12, 5), (148, 5), (12, 95) mm, an L shape that is not symmetric under rotation, clear of the M3 pads; KiCad footprint `Fiducial:Fiducial_1mm_Mask2mm` (present in the stock library) |
| Local fiducials | not required | none; add a pair at each RTL2832U only if first-article placement shows skew |
| Tooling holes | "for Economic PCBA type, tooling holes are a must"; two or three, 1.152 mm NPTH, 0.148 mm mask expansion, opposite corners; "JLC will help to add the tooling holes by default" (TOOL). EDGE recommends 2 mm tooling holes on rails | on the rails, added by JLCPCB (order option "added by JLCPCB"); none in the board |
| Part to board edge | "the distance between the body of the components and the edge of the board must be equal or greater than 2.5 mm" (TERMS DFM 3) | SMT parts >= 3.0 mm from the long edges (also the card-guide margin); on the connector edge only J1, J301, J401 and the LEDs come closer |
| Depanelling tolerance | about 0.2 mm; keep copper and parts > 0.3 mm from the edge (FAQ2 14) | copper 0.30 mm, tracks 0.50 mm (rule file) |

The mouse-bite stubs of the rails land on the two long edges, the same edges that slide in the card
guides of the enclosure (6.3). Order "rails removed and edges milled" if offered, or file the stubs;
record which in the order remark. Whether JLCPCB honours a request for rail position is **UNVERIFIED**.

### 4.4 Through-hole parts

| Part | C-number | Assembly type (PD) | Joints |
|---|---|---|---|
| J1 F connector, Amphenol 531-40047-3 | C3174829 | Wave Soldering | 5 (centre + 4 legs) |
| J401 DC jack, CUI PJ-102AH | C3096093 | Wave Soldering | 3 |
| J301 USB-C, TYPE-C-31-M-12 | C165948 | SMT Assembly | reflowed; its four shell legs are through-hole and are paste-in-hole or hand-soldered at JLCPCB's choice (**UNVERIFIED**) |
| Fan header (PWR J402) | per PWR | check its PD page before release | |

"The part's assembly type marked with wave soldering in our assembly parts library will be assembled
manually. Cost: USD 3.5 hand-soldering labor fee + USD 0.0173 manual assembly fee per joint. Build
time: SMT assembly service time + 1 more day" (FAQ1 2; PRICE gives USD 3.58 per order and USD 0.0164
per joint). Eight joints per board: USD 0.13 per board plus USD 3.58 per order. There is no cost
reason to hand-fit the connectors.

Design consequences: (1) keep 3 mm free of SMT parts around through-hole pads on L1 and keep L4 free
of parts (already the rule), so that selective or hand soldering has access; (2) connector holes =
lead + 0.2 mm, annulus >= 0.30 mm; (3) the F connector's four legs go to ground with solid connection
on L2 and thermal relief only on L1 and L4, otherwise the 2.36 mm legs will not wet in hand
soldering; (4) unused plated holes are protected from solder (ASM FAQ), so the M3 holes stay clean.

### 4.5 Files JLCPCB needs, with exact column names

Verified against the two sample files JLCPCB links from FAQ1 (downloaded, first rows read):

BOM (`.csv`, `.xls` or `.xlsx`), header row exactly:

```
Comment,Designator,Footprint,JLCPCB Part #（optional）
100uF,C1,CAP-SMD_L3.5-W2.8,C16133
15K,"R5,R6",R0603,C22809
```

The fourth header in the sample is literally `JLCPCB Part #（optional）` (full-width parentheses).
KBOM states the minimum as "Comment, Designator, Footprint and the JLCPCB / LCSC Part #" and shows the
Fabrication Toolkit writing `Designator, Footprint, Quantity, Value, LCSC Part #`, which is accepted
too. Use `JLCPCB Part #` as the header; one row per part number; designators comma-separated in one
quoted cell; no lower-case designators ("we will turn all the letters into capital", BOM).

CPL (`.csv`, `.xls` or `.xlsx`), header row and value formats exactly as in the sample:

```
Designator,Mid X,Mid Y,Layer,Rotation
C1,95.0518mm,22.6822mm,Top,270
R2,109.5996mm,16.6443mm,Bottom,0
```

Units millimetres, layer `Top` / `Bottom`, rotation in degrees counter-clockwise as KiCad exports it.

Schematic fields every symbol must carry: `LCSC` (the C-number; a project convention, the header is
renamed to JLCPCB's on export), `MPN`, `Manufacturer`, and KiCad's
DNP flag for unfitted parts (reserve footprints, shield cans, impedance coupon connectors).

Commands (KiCad 9.0.9; each option was run on the test board on this machine except the schematic
export, which was run on an empty schematic to confirm that the options parse):

```sh
# Gerbers: Protel extensions and X2 are the kicad-cli defaults, which is what KGBR asks for
kicad-cli pcb export gerbers -o fab/ \
  -l "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
  --subtract-soldermask octotuner.kicad_pcb
# writes octotuner-F_Cu.gtl, -In1_Cu.g1, -In2_Cu.g2, -B_Cu.gbl, -F_Paste.gtp, -B_Paste.gbp,
#        -F_Silkscreen.gto, -B_Silkscreen.gbo, -F_Mask.gts, -B_Mask.gbs, -Edge_Cuts.gm1, -job.gbrjob

# Drill: Excellon, mm, decimal, absolute origin, alternate oval mode, PTH and NPTH in separate files
kicad-cli pcb export drill -o fab/ --format excellon --drill-origin absolute \
  --excellon-zeros-format decimal --excellon-oval-format alternate -u mm \
  --excellon-separate-th --generate-map --map-format gerberx2 octotuner.kicad_pcb
# writes octotuner-PTH.drl, octotuner-NPTH.drl and two drill maps

# Placement: top side only, DNP parts left out
kicad-cli pcb export pos -o fab/octotuner-pos.csv --format csv --units mm --side front \
  --exclude-dnp octotuner.kicad_pcb
python3 pos2cpl.py fab/octotuner-pos.csv fab/octotuner-cpl.csv rotations.csv    # appendix E

# BOM
kicad-cli sch export bom -o fab/octotuner-bom.csv \
  --fields 'Value,Reference,Footprint,LCSC,${QUANTITY}' \
  --labels 'Comment,Designator,Footprint,JLCPCB Part #,Qty' \
  --group-by 'Value,Footprint,LCSC' --ref-range-delimiter '' --exclude-dnp octotuner.kicad_sch
```

KGBR's settings for the GUI, for reference: plot format Gerber; "Use Protel filename extensions"
ticked; "Use extended X2 format" ticked; "Include netlist attributes" ticked; coordinate format 4.6
mm; drill marks none; scale 1:1; plot mode filled; "Check zone fills before plotting" ticked. Drill:
Excellon, "Use alternate drill mode for oval holes" ticked, origin absolute, millimetres, decimal
format, "PTH and NPTH in single file" not ticked. All inner layers plotted, in stack-up order ("the
inner-copper file numbering (.G1, .G2 ...) is how JLCPCB reconstructs your stackup"). Upload one
`.zip` with English file names. Do not include the `.gbrjob`, the drill maps or the position file in
the Gerber zip if JLCPCB's viewer mis-assigns them (keep them in the repository); this is a
precaution, not a documented requirement.

`kicad-cli` writes the position file with Y negated relative to the PCB editor (KiCad's page origin is
top-left, the file is Y-up); the test board's part at editor position (34, 5) came out as
`34.000000,-5.000000`. JLCPCB's importer aligns the CPL to the Gerbers by itself in the normal case;
this must be confirmed on the placement preview (4.7), not assumed.

### 4.6 Placement rules for the layout

From SPACE (recommended minimum gaps between part bodies, mm):

| | 0402 | 0603 | 0805 | 1206 | QFN | SOP/SOIC | SOT |
|---|---|---|---|---|---|---|---|
| 0402 | 0.15 | 0.18 | 0.18 | 0.25 | **1.0** | 0.4 | 0.2 |
| 0603 | | 0.18 | 0.18 | 0.25 | **1.0** | 0.4 | 0.2 |
| QFN | | | | | 1.0 | 1.0 | 1.0 |
| SOP/SOIC | | | | | | 0.5 | 0.4 |
| SOT | | | | | | | 0.4 |

The 1.0 mm ring around every QFN conflicts with nothing in TC ("each 100 nF within 1.5 mm of its pin")
but it does define the nearest possible decoupling position: capacitor body edge 1.0 mm from the
package edge. Footprints must be IPC-7351B "medium density or low density ... high density is not
supported" (TERMS DFM 1): KiCad's standard (nominal) footprints qualify; do not shrink lands or
courtyards to gain space. Every polarised or multi-pin part needs a pin-1 or
polarity mark in silkscreen that is visible with the part fitted, because JLCPCB resolves orientation
conflicts by the silkscreen: "we will make the placement according to the silkscreen layer by default"
(FAQ2 10).

### 4.7 Rotation and offset

JLCPCB's rule: "Zero orientation for PCB library should match the component orientation in the
packaging (tape/reel)" (FAQ2 3). KiCad's library follows the IPC convention (pin 1 top-left at 0
degrees), so some package families come out rotated in the JLCPCB preview. Corrections go into
`rotations.csv` (appendix E), keyed on the KiCad footprint name.

Corrections commonly needed, to be treated as a starting point only. This table is from general
experience with the KiCad-to-JLCPCB flow, **not from a JLCPCB page; every row is UNVERIFIED** until the
placement preview of the first order confirms it:

| KiCad footprint family | Add to KiCad rotation |
|---|---|
| chip R / C / L / ferrite 0402-1206, non-polar | 0 |
| SOT-23, SOT-23-5, SOT-23-6, SOT-363, SOT-89, SOT-223 | 180 |
| SOIC, SOP, TSSOP, MSOP | 270 |
| QFN, DFN, WSON, VQFN | 270 |
| polarised capacitors (electrolytic can, tantalum) | 180 |
| diodes, LEDs in chip packages | 0, check cathode side |
| 4-pad crystals 3225 | 0, check |
| connectors | individually |

Procedure that does not depend on the table: upload BOM and CPL, open the placement preview, compare
the red pin-1 dot of every IC, diode, LED, electrolytic, crystal and connector against the silkscreen
(FAQ2 1), correct `rotations.csv`, regenerate, re-upload, and only then pay; tick "Confirm Parts
Placement" (USD 0.45, PRICE) so that JLCPCB's engineers send the final placement drawing for approval
before production. The eight tuner cells are identical, so one cell checked carefully covers 85 % of
the placements.

### 4.8 Moisture and reflow

RTL2832U: "MSL 3" on its PD page; USB2514B: MSL 3; R860: no MSL on the page (TC cites the Rafael
datasheet's bake requirement). Consigned and globally sourced parts arrive in whatever packing the
seller used. JLCPCB offers baking: "USD 8 for 48 hours" per part type plus USD 0.017 per piece between
500 and 20 000 pieces (CON, GS). **Order the bake for both QFNs unless they arrive in sealed
dry-pack with a valid indicator card.** Loose (non-reel) parts cost USD 0.142 per piece plus up to
USD 0.078 per part handling (CON): for 85 + 85 pieces (a 10-board order) about USD 37. Parts in trays or cut tape are
accepted; ask the seller for tape or tray, not bags.

### 4.9 Order checklist

PCB: 4 layers; 100 x 160 mm; quantity 5; FR-4 TG155; 1.6 mm; green; silkscreen white; ENIG; outer
1 oz, inner 0.5 oz; impedance control yes, stack-up JLC04161H-7628; via covering tented; minimum via
0.20 / 0.45 mm; board outline tolerance regular; "confirm production file" yes; mark on PCB: order
number at a specified location (place a `JLCJLCJLCJLC` text on L4 silkscreen) (order-form wording
from memory, **UNVERIFIED**).

PCB remark (free text): "Impedance control: 75 ohm single-ended coplanar, L1 ref L2, width 0.14 mm,
gap to copper 0.40 mm; 90 ohm differential, L1 ref L2, width 0.28 mm, gap 0.20 mm. Stack-up
JLC04161H-7628. Do not remove solder mask between QFN pads. Exposed-pad vias are covered by solder
mask on purpose."

PCBA: Standard; top side; quantity 2 (first article) then the batch; tooling holes and edge rails
"added by JLCPCB"; remark "edge rails on the two 160 mm sides only"; confirm parts placement yes;
bake the consigned QFNs; X-ray is applied automatically to leadless parts (ASM FAQ).

Do not start this order until section 5 has reached step 5.

---

## 5. Sourcing the RTL2832U and the R860

### 5.1 Facts (catalogue and web, 2026-12-01)

| | RTL2832U | R860 | R820T2 |
|---|---|---|---|
| JLCPCB catalogue entry | **C5151452**, Realtek Semicon, QFN-48, Extended | **C52043392**, Rafael Micro, QFN24, Extended | only C9900028231 (and C9900166142 R820T, C9900238121, C9900136270), manufacturer "JLCPCB Assembly": private consigned-part placeholders of other customers |
| Stock | 0 | 0 | 0 |
| Catalogue flag `isBuyComponent` / `noBuyReason` | **"0" / "This product is no longer manufactured."** | **"1" / none** | "0" / "This product is no longer manufactured." |
| `minPurchaseNum` | 438 | 438 | - |
| Listed price | USD 0.0399 (1+), 0.0206 (100+): a placeholder, not a quotation | same placeholder | same |
| PD page | "PCBA Type: Economic and Standard", "MSL 3", "Step 1 - Pre-order the parts you need from JLCPCB" (generic text shown on both pages) | same, no MSL line | - |
| lcsc.com | https://www.lcsc.com/product-detail/C5151452.html returns "Part not found" | https://www.lcsc.com/product-detail/C52043392.html returns "Part not found" | - |
| LCSC search | the search page is rendered by script and its data endpoint refused the request ("Access Denied"); no listing could be read | same | same |
| Market status | the article NEWS does not list the RTL2832U as end-of-life | NEWS: the RTL-SDR Blog V3, "now with a Rafael R860 tuner, will remain in stable production" | NEWS: "regular production ended around 2018, with batches made only for very large orders" |

Reading of the flags: the R860 entry looks orderable through JLCPCB's own purchasing (pre-order) with
a minimum of 438 pieces, at a price that only a quotation will reveal. The RTL2832U entry is blocked
for JLCPCB purchasing. The meaning of `isBuyComponent` and `minPurchaseNum` is inferred from their
names and from how in-stock parts are flagged (USB2514B: "1", minimum 1); **UNVERIFIED** until the
order page is opened with an account. One counter-example exists: FE1.1s C9359 shows `isBuyComponent`
"0" with 21 289 in stock, so the flag is not a perfect indicator.

### 5.2 The four channels, as JLCPCB documents them

| | Pre-order (JLCPCB parts) | Global Sourcing | Consignment from mainland China | Consignment from elsewhere |
|---|---|---|---|---|
| What it is | JLCPCB buys a catalogue part that is out of stock ("non-stock extended parts ... pre-order, minimum quantity required", PRE) | JLCPCB buys from "global distributors" chosen by the customer on a list (GS) | customer's seller ships to JLCPCB's Zhuhai warehouse (CON) | customer ships to JLCPCB's Hong Kong warehouse; legally a sale to JLCPCB with resale restricted to the customer (CON) |
| Where | Parts Manager > Order Parts | Parts Manager > Order Parts > Global Sourcing Parts, search by manufacturer part number | Parts Manager > Consign Parts, search by MFR part number or C-number | same, shipping mode "Outside Mainland China" |
| Needs an existing C-number | yes | no; search is by manufacturer part number (how the part is then keyed is inferred from CON 1, which speaks of "same JLCPCB part number" across the channels) | yes; search by "MFR.Part # or JLCPCB Part # (C-code)"; if absent, "New parts request" first (PRE step 8: reviewed within 2 working hours, available next business day) | same |
| Zero-stock C-number acceptable | yes, that is the purpose | yes | yes | yes |
| Price | estimate paid first, "exact price ... confirmed within 48 hours", difference refunded or invoiced | distributor price shown; "slight difference ... compared to oversea platforms" | parts are yours; assembly fees only | parts yours; **import duty + 13 % VAT as refundable deposit**, handling 2 % of declared value (minimum USD 10), plus "70 USD / 50 items service fee + 15 USD handling fee" (CON terms 3) |
| Lead time | supplier lead time; "if the lead time is within 18 days ... we will directly continue purchasing. If it is more than 18 days, we will email" | review 1-3 business days, then "normally 9-20 business days" (GS; SRC says 9-15 days) | price review within 2 business days + domestic courier + receiving | price review 2 business days + payment + international courier + receiving and count |
| Cancel / refund | not after the quotation is finished | "cannot be canceled or returned once it's been paid" | cancel before receipt | cancel before payment only |
| Evidence required | - | - | purchase invoice, unit price, manufacturer, description, application, origin, unit weight | the same plus HS code, market-price evidence, sale agreement |
| Storage | free; "inventory loss 0.03 % of minimum package each year"; no pickup in principle | free; no pickup in principle | free; pickup USD 30 | free for 3 years, then forfeited; retrieval 30 % of value, minimum USD 30 |
| Quality responsibility | JLCPCB's supply chain ("original factory and ... certified third-party channels") | distributor; batch "within 5 years" | **none: "consigned components will not be tested"** (CON 10) | none |
| Payment window | 1 hour (PRE) or 168 hours (PRE library article); the two pages disagree | 1 hour | - | - |

Mixing rule (MYP, PRE, GS, CON, identical wording on all): for one C-number in one PCBA order,
"JLCPCB public stock and pre-order parts can be used together. Global Sourcing and Consignment
inventory can be used together. Other ways of inventory combination are not supported." Different
C-numbers in the same order may come from different channels.

BOM reference (MYP): parts from all three channels are booked into "My Parts Lib" under their
C-number. The BOM line is written exactly as for a stocked part: `RTL2832U, U2..., QFN-48, C5151452`
and `R860, U1..., QFN-24, C52043392`. At the "select parts" step "if there are enough pieces in My
Parts ... the system will use My Parts by default"; if it does not recognise the line, "manually search
and match with MFR. Part number or JLCPCB Part number". If My Parts holds fewer pieces than the order
needs, the system falls back to public stock, which is zero: the line is then simply not fitted.
"Only when the ... parts arrive in the JLCPCB warehouse, you can use them for PCB assembly orders."

### 5.3 External sources (for consignment), with their weaknesses

No distributor listing could be opened from this machine (digikey, mouser and the datasheet
aggregators are blocked; LCSC's search is closed to scripts). The following is therefore a list of
routes, not of verified offers:

| Route | Evidence | Weakness |
|---|---|---|
| JLCPCB Global Sourcing list for "RTL2832U" / "R860" | none until searched with an account | may be empty |
| Realtek / Rafael Micro franchised agents in mainland China or Taiwan, shipping to Zhuhai | NEWS implies continuing volume production of R860-based dongles, so the supply chain exists | MOQ (reel 2500 typical for QFN, **UNVERIFIED**), needs a company-to-company purchase; best authenticity |
| Chinese component traders (LCSC's domestic site, marketplace sellers) shipping to Zhuhai with an invoice | a web search returned broker listings for "RTL2832" with four-digit stock at about USD 7 per piece at 48 pieces (aggregator page, undated) | **authenticity and storage history unknown; no test at JLCPCB**; price ten times what the parts cost in a dongle |
| Independent brokers outside China shipping to Hong Kong | same aggregator listings | as above plus duty/VAT deposit, USD 85 service fee, HS code paperwork |
| Harvesting from finished dongles | - | not a production route: reflowed twice, unknown MSL exposure, hand-placed; acceptable only for the two first-article boards |

A finished RTL-SDR dongle with exactly these two chips retails for less than broker prices for the
two ICs. That is a commercial fact the judge should know before committing to chip-level sourcing in
quantities below a reel; it does not change the engineering.

### 5.4 Risks specific to this route

1. **Counterfeit or re-marked parts.** R820T-family tuners differ by silicon revision; a re-marked
   R820T (older, different IF filter calibration per TC section 3) would enumerate and "work" yet
   perform differently. JLCPCB tests nothing. Mitigation: buy a small lot first, build two boards,
   run the acceptance test of 7.3 including the driver's chip-ID message and a sensitivity
   comparison against a known dongle, and only then release the batch from the same lot.
2. **Minimum quantity of the pre-order** (438 if the field means what it seems): 438 R860 cover 54
   boards. Acceptable only if a second batch is planned; otherwise consign.
3. **Lead time stacks up**: 2-3 days review + 9-20 business days purchase or shipping + 48 h bake
   precede the PCBA order, which itself is >= 4 days plus 1 day for through-hole plus shipping.
   Plan five to six weeks from "buy" to boards on the bench.
4. **Money is committed before the board is proven**: neither channel refunds. Buy for the first
   article plus the first batch, not more.
5. **MSL**: QFNs from brokers are rarely in valid dry-pack. Bake (4.8).
6. **Single source for both chips.** If either becomes unobtainable the product stops. There is no
   pin-compatible alternative to the RTL2832U (TC).

### 5.5 Recommended procedure

1. *Today, before any layout work is finished* (the result decides whether the project is buildable):
   with the JLCPCB account, (a) Parts Manager > Order Parts: search C52043392 and attempt a pre-order
   of 100 pieces; record whether it is accepted, the minimum quantity and the quotation that arrives
   within 48 hours; (b) Global Sourcing Parts: search "RTL2832U" and "R860"; record supplier, price,
   stock and lead time; (c) Consign Parts: search C5151452 and C52043392 and confirm both can be
   added to a consignment list (this proves the C-numbers are usable for consignment).
2. Decide per chip, in this order of preference: Global Sourcing from a named franchised
   distributor; JLCPCB pre-order (R860 only, by the flags); consignment from a franchised agent;
   consignment from a broker with the lot test of 5.4.1. Do not use pre-order for a chip that also
   has consigned or globally sourced stock in the same PCBA order.
3. Quantity for the first purchase: first article 2 boards + batch of 10 boards = 96 pieces on
   boards; buy 106 of each (the appendix D allowance of 5 pieces, once for each of the two orders).
   If the pre-order minimum for the R860 is 438, either accept it (54 boards' worth) or consign 106.
4. Have the seller ship in tape or trays, sealed, with an invoice that states manufacturer, part
   number, quantity, unit price and country of origin (the fields CON asks for). From mainland
   China select "Chinese Mainland" (Zhuhai); from anywhere else "Outside Mainland China" (Hong
   Kong). The wrong choice means "JLCPCB will reject the shipment".
5. Wait for status "In Warehouse" and for the quantity to appear in Parts Manager > My Parts Lib
   under C5151452 and C52043392. Request baking.
6. Place the first-article order (5 PCBs, 2 assembled) with the BOM lines of 5.2. On the part
   selection page check that both lines show "My Parts" as the source and the full quantity; if a
   line shows a shortfall, stop, because the board would be built without that chip.
7. Qualify the two boards (7.3). Then order the batch from the same lots.

### 5.6 If neither chip can be booked in

The board design is unaffected, but JLCPCB cannot deliver finished assemblies. Fallback: order the
PCBA with U1 and U2 of every cell marked DNP (JLCPCB fits everything else, 16 fewer QFNs), and have
the two QFNs per cell placed by a rework house or with a stencil-printed mini-reflow. The footprints
must then stay accessible: this is one more reason the shield is a push-on can and not a soldered
frame (6.4). This fallback is expensive in labour and is not "production ready"; it is listed so the
decision is made with eyes open.

---

## 6. Mechanical proposal

### 6.1 Outline and floorplan

Computed in appendix D.

```
 y=100 +-----------+-----------------------------------------------------------+
       | J401 DC   |  U303 leaf hub side: USB strip 4 mm + 3 mm bare edge        |
       | buck,LDOs |  [T5]   [T6]   [leaf hub U303]   [T7]   [T8]    cells 25 x 35 |
       | J301 USB-C|    |      |                       |      |     RF port down   |
       | root hub  |====+======+=======================+======+==  RF spine 15 mm  |
       |  star (*)-+====+======+=======================+======+==  8 x 75 ohm      |
       | LNA, filt.|    |      |                       |      |     RF port up     |
       | J1 F      |  [T1]   [T2]   [leaf hub U302]   [T3]   [T4]                  |
       | GDT       |  U302 leaf hub side: USB strip 4 mm + 3 mm bare edge        |
 y=0   +-----------+-----------------------------------------------------------+
       x=0   rear zone 40 mm      cell field 4 x 25 mm + 15 mm hub gap           x=160
       connector edge
```

| Quantity | Value | Basis |
|---|---|---|
| Rear zone depth | 40 mm | RF front end 30 x 20 mm (RF) + connector, USB entry and root hub 30 x 25 mm, DC entry, buck and LDOs 40 x 30 mm (estimates): 2758 mm2 x 1.4 routing factor over a 100 mm edge = 38.6 mm |
| RF spine width | 15.1 mm | 8 lines of 0.14 mm, 1.5 mm between lines with a stitched guard, 1.0 mm fences |
| Width | 2 x (3 + 4 + 35) + 15.1 = **99 mm** | cell length 35 mm including its fence |
| Length | 40 + 4 x 25 + 15 + 3 = **158 mm** | cell pitch 25 mm (the brief's "roughly 25 x 35 mm incl. shield") |
| Length with TC's 27.5 mm pitch | 168 mm | TC rule 14: parts in 35 x 22.5 mm, pitch 27.5 mm |
| Width with a 40 mm cell | 109 mm | TC rule 14 pitch of 40 mm in the long direction |

**Proposal: 100 x 160 mm, 1.6 mm, corner radius 1.0 mm.** It fits only if the finished cell,
fence included, is 25 x 35 mm; TC's own target is 27.5 x 40 mm pitch, which gives 109 x 168 mm.
The margin in width is 1 mm, i.e. none. Therefore:

* The outline is frozen only after one tuner cell has been laid out and passes DRC. Until then the
  width is "100 mm, at risk".
* The length is free: 100 x 170 or 100 x 180 mm changes nothing else (same connector edge, same
  enclosure family). JLCPCB limits are far away (250 mm panel, 650 cm2 before a size fee; the board
  is 160 to 180 cm2).
* If 100 mm cannot be held, go to 110 x 170 mm and accept a sheet-metal or printed enclosure.

Branch lengths in this floorplan (star at x = 36 mm on the centre line): 24, 48, 88, 114 mm at 25 mm
pitch; 25, 52, 95, 122 mm at 27.5 mm pitch. Loss at 862 MHz: 0.57 to 0.61 dB on the longest, 0.12 dB
on the shortest (2.4).

### 6.2 Connectors and mounting

All on the edge x = 0 ("rear panel"), centres measured along that edge:

| Ref | Part | Position y | Notes |
|---|---|---|---|
| J1 | F female, right angle, C3174829; centre hole 1.19 mm, four 2.36 mm legs at +-3.81 mm (RF 2.1) | 18 mm | thread 3/8-32 through a 9.6 to 10 mm panel hole; nut on the outside bonds shell to panel |
| D (status LEDs) | per USB / PWR | 40 to 48 mm | light pipes or direct view |
| J301 | USB-C 16-pin, C165948 | 62 mm | 44 mm from J1 (RF asks >= 20 mm) |
| J401 | DC jack 5.5 / 2.1 mm, C3096093, body 14.4 x 9.0 x 11.0 mm (datasheet p.2) | 84 mm | 66 mm from J1; buck inductor L401 at y > 60 mm, i.e. > 40 mm from the J1 chain (RF asks >= 25 mm) |

This satisfies RF rule 9 with margin on one edge. It deviates from USB section 6.3, which places J301
"in the middle of the edge opposite the antenna input". Putting USB and DC on the far edge (x = 160)
is electrically cleaner still (it puts 120 mm between J1 and every cable-borne noise source), at the
price of connectors on both ends of the enclosure. The brief
asks for one edge; the floorplan above works either way because the rear zone and the far margin
can swap roles. **Question for the judge in section 10.**

Mounting: 4 x M3. Plated holes 3.2 mm (ISO 273 fine clearance for M3), pad 6.0 mm on all layers, tied
to ground, no solder mask on the pad, keep-out 7.0 mm diameter for screw head or washer. Centres at
(5, 5), (155, 5), (5, 95), (155, 95) mm: copper ring 2.0 mm from the edges. In a card-guide enclosure
the holes are unused but cost nothing (the pad rims may touch the guides; that contact is not relied
upon for grounding); on a base plate use 5 mm or taller spacers (L4 has no parts,
but the through-hole connector pins protrude about 1.5 to 2 mm).

Heights above L1: DC jack 11.0 mm; F connector about 11 mm (catalogue text "11.1 mm"; the datasheet
has no text layer, **UNVERIFIED**); buck inductor and bulk capacitor per PWR (the 220 uF / 35 V can is
10 mm class); shield cans 3 to 6 mm. Clear height needed above the board: 13 mm; below: 3 mm.

### 6.3 Enclosure

* **Extruded aluminium enclosure with internal card guides for 100 mm wide (Eurocard) boards**,
  160 mm deep, two flat end panels. One end panel takes the three connectors (if the one-edge option
  stands), the other is blank or carries ventilation slots and a fan. Such profiles are a commodity
  item from several enclosure makers; no specific model is named because none could be checked from
  this machine (**UNVERIFIED** availability and exact inner dimensions; verify the card-guide slot
  thickness of 1.6 mm, the slot depth of 2 to 3 mm and the clear height before freezing 6.1).
* The board dissipates 12.1 W typical, 16.5 W worst case (PWR section 0); PWR section 7 already says
  that still air is not enough and provides a fan header. In a closed extrusion either the end
  panels are perforated and a 40 mm fan is fitted, or the cells are coupled to the lid with thermal
  pads over the tuners (then the shield cans become part of the thermal path and their height must
  be chosen with the lid distance in mind).
* Panel drawing for the connector end, from L1 top surface as datum: F axis and DC-jack axis heights
  come from the two datasheets; USB-C is a mid-height receptacle. Not drawn here; it belongs with the
  3D export of the finished board (`kicad-cli pcb export step`).
* The enclosure is also the shield against ambient DVB-T pick-up on the unshielded cells; a plastic
  case would make the cans of 6.4 mandatory.

### 6.4 Shields

Catalogue search on 2026-12-01 (keywords "shielding", "shield can", "shield frame", "shielding
cover", "shielding case", "shielding frame", "EMI shield", "RF shield", "BMI-S", the Chinese term for
shield can; in-stock filter):

| Item | C-number | Stock | USD | Use |
|---|---|---|---|---|
| Laird BMI-S-205-F, frame only, 38.10 x 25.40 mm (TC) | C7429170 | 60 | 2.1401 | 60 pieces = 7 boards; the matching cover is not listed. Not usable for production |
| Moda-Innochips ICSRC6508SFR shield clip, "6.5 mm x 1.21 mm", SMT | C238199 | 1 028 311 | 0.0217 | **proposed** |
| Moda-Innochips ICSRC6508-015SFR, -030SFR, -025SFR; ICSRC4408SFR; ICSRC52128SFR; ICSRC3908SFR; ICSRC3910SFR | C238200, C2836609, C5200152, C238201, C238202, C238203, C238204 | 856 290 to 19 702 | 0.019 to 0.031 | variants of the same clip family |
| Harwin S0971-46R shield clip, "1.10 mm x 2.10 mm x 5.92 mm, stainless steel" | C5110240 | 4 566 | 0.3201 | second source, 15 times the price |
| Harwin S1711-46R, S0951-46R, S0911-46R | C3308752, C3308742, C3308714 | 3 512, 821, 317 | 0.31, 0.17, 0.47 | |
| any complete one-piece can, or a frame with its cover | - | none found | | |

Proposal:

1. Each cell and the front end get a ground ring on L1: 1.0 mm wide, exposed (no mask), stitched to
   L2 every 2.5 mm with vias beside the ring. This is the fence TC rule 12 and RF rule 10 already ask
   for.
2. On the ring, SMD shield clips, C238199: two per long side, one per short side, six per cell;
   eight for the front end: 56 per board, USD 1.22, one BOM line, machine-placed in reflow. The
   catalogue marks the part "SMT Assembly", "Economic and Standard" (PD).
3. Cans are not in the JLCPCB BOM. A five-sided folded can of 0.2 to 0.3 mm tin-plated steel or
   nickel silver, 24 x 34 x 4 mm inside the ring, is pushed into the clips after the board has passed
   test. Cans can be ordered from a sheet-metal or photo-etching service to a simple flat pattern.
4. Clip land pattern, the wall thickness the clip accepts and its height: the datasheet could not be
   downloaded (the catalogue link returns a web page, not the PDF). **UNVERIFIED; the footprint must be
   taken from the EasyEDA part (`easyeda2kicad --lcsc_id=C238199`) and checked against the datasheet
   before layout.** If the clip cannot be verified, the fallback is the bare ring: a can is then
   soldered by hand at four points.

Why not solder frames: a soldered frame blocks rework of the QFNs under it, and section 5.6 may
require exactly that.

---

## 7. Design for test

### 7.1 Test points

Bare ENIG pads, 1.0 mm diameter, on L1, labelled in silkscreen, at least 1.5 mm from part bodies,
on a 2.54 mm grid where the layout allows (so that a bed-of-nails remains possible later). KiCad:
`TestPoint:TestPoint_Pad_D1.0mm` (present in the stock library), excluded from BOM and position files. No test point on any RF75 or
USB90 net (USB rule 7), on any crystal or TUN_CLK net, or on the tracking-filter nodes.

| Group | Nets | Count |
|---|---|---|
| Input | `VIN_RP`, `VIN_PROT` | 2 |
| Rails | `VMID`, `+6V2_PRE`, `+5V_RF`, `+3V3` (hubs) | 4 |
| Cell rails | `+3V3_T1..8`, `+1V2` of each cell at its inductor output | 16 |
| Sequencing | `VBUS_OK`, hub `RESET_N`, BUCK1 power-good, `PWR_EN_1..8` | 11 |
| Faults | `OC_N_1..8` (may share pads with the pull-ups) | 8 |
| Tuner control (optional, 0.8 mm pads) | per cell `TUN_SDA`, `TUN_SCL`, `IF_AGC` | 24 |
| Ground | four loop-style test points for scope ground clips: RH-5019, C5199800, 84 699 in stock, USD 0.0969, SMD. One at each of: front end, buck, a cell in each bank | 4 |

Loop test points are a BOM line (USD 1.53 feeder fee, USD 0.39 of parts); drop them and use the M3
pads and the shield rings as ground if the line count matters.

### 7.2 RF and impedance test provisions

1. **Impedance coupon on the board**, unpopulated, 50 x 6 mm, anywhere along a long edge: one 75 ohm
   line (0.14 mm, pour at 0.40 mm) 40 mm long and one 90 ohm pair (0.28 / 0.20 mm) 40 mm long, each
   ending in pads for a soldered-on semi-rigid coax or an edge-launch connector (DNP). It lets a TDR
   or VNA check what JLCPCB actually built, on the first article and on any later batch, without
   touching a signal net. It also documents the controlled structures for JLCPCB's CAM engineer.
2. **Front-end measurement access**: RF owns the nets, so this is a request, not a decision: a
   0402 series-resistor position at `LNA_OUT` that can be turned by 90 degrees onto a DNP coax
   landing (three pads: signal and two grounds) gives S21 of connector-to-LNA and of star-to-tuner
   separately. Without it the front end can only be verified through the tuners.
3. Tuner RF ports: no access; the receiver itself is the instrument (7.3 step 8).

### 7.3 First-article bring-up checklist (outline)

Equipment: bench supply with current limit, DMM, 100 MHz scope, USB host running Linux with
`dvb_usb_rtl28xxu`, an RF signal source or a known-good antenna feed, a reference RTL-SDR dongle,
thermometer or IR camera.

| Step | Action | Pass criterion | Source of the number |
|---|---|---|---|
| 0 | Review JLCPCB's X-ray and placement photos before unpacking; inspect QFN fillets, tombstones, polarity of every diode, LED, electrolytic | no visible defect; pin-1 marks match | 4.7 |
| 1 | Unpowered: resistance to ground of `VIN_PROT`, `VMID`, `+3V3`, `+5V_RF`, each `+3V3_Tn`, each `+1V2` | no short (> 10 ohm; exact values recorded as the golden reference for board 2) | - |
| 2 | 12 V at 0.2 A limit, no USB host | current well under the limit; `VMID` 3.93-4.13 V; `+3V3` hubs present; `+5V_RF` 4.95-5.05 V; all `+3V3_Tn` off; hubs in reset | PWR 10, USB 3.4 |
| 3 | Raise limit to 2 A; sweep the input 8-20 V | thresholds 7.6 / 5.5 V | PWR 10.1 |
| 4 | Connect the host | `VBUS_OK` high; three hubs enumerate (`lsusb -t`: one 4-port hub with two 4-port hubs below it, ID 0424:2514) | USB 1.4 |
| 5 | Port power on (default), one cell at a time by `uhubctl` if needed | each `+3V3_Tn` 3.25-3.35 V; each `+1V2` present; supply current rises by about 0.10 A at 12 V per cell (277 mA drawn from VMID 4.03 V = 1.12 W; 90 % buck efficiency assumed) | PWR 2, TC 4 |
| 6 | Enumeration | eight devices 0bda:2832 (blank EEPROM default) or the programmed ID; kernel log shows the RTL2832U attach and the tuner chip identification for each | TC 2.9 |
| 7 | Program the eight EEPROMs with distinct serial numbers | `rtl_eeprom` read-back | TC 2.9 |
| 8 | RF: feed one DVB-T multiplex at a known level; tune all eight | lock on all eight; SNR per tuner within 1 dB of the others (plus the 0.5 dB line-length spread of 6.1) and not worse than the reference dongle connected directly to the same feed | RF 0, PWR 10.5 |
| 9 | Self-interference: antenna port terminated in 75 ohm, scan the band with each tuner while the other seven stream | no spur above the tuner's own floor at 28.8 MHz harmonics or at the buck frequencies | RF rule 9, PWR 10.5 |
| 10 | Soak: eight streams for 24 h, continuity counters logged | zero continuity errors attributable to USB; no re-enumeration | USB 4.5 |
| 11 | Thermal: 2 h in the enclosure | PWR 7 limits; tuner case temperature recorded | PWR 10.6 |
| 12 | Faults: short one `+3V3_Tn`; unplug and replug USB and DC in every order | only the shorted cell drops; clean recovery | PWR 10.7, USB 3.4 |
| 13 | Impedance coupon on TDR or VNA (if available) | 75 +-7.5 ohm, 90 +-9 ohm | 2.4 |
| 14 | Record: rotation corrections confirmed, any JLCPCB engineering queries, measured rail values | `rotations.csv` and this checklist updated in the repository | 4.7 |

Board 2 of the first article repeats steps 1 to 8 only; differences between the two boards point to
assembly, common failures to design.

---

## 8. What can stop the order (ranked)

1. RTL2832U or R860 cannot be booked into "My Parts Lib" (section 5). Probability unknown until step
   5.5.1 has been done. Everything else on this list is minor by comparison.
2. Cell does not fit 25 x 35 mm: outline grows to 100 x 170/180 mm (harmless) or 110 mm wide
   (changes the enclosure).
3. JLCPCB's CAM changes the 0.14 mm lines or queries the masked exposed-pad vias: answered by the
   PCB remark of 4.9 and "confirm production file".
4. A low-stock catalogue part (crystal C3034369, 418 pieces) sells out between design and order:
   re-run `tools/jlc.py` on the day; alternates are named in TC.
5. Rotation errors on the first order: caught by the placement preview and "confirm parts placement".
6. Solder starvation on exposed pads: avoided by 3.6; verified by X-ray on the first article.

## 9. UNVERIFIED items (complete list)

1. JLCPCB impedance-calculator output for JLC04161H-7628: not obtained; widths are from the solver in
   appendix A, cross-checked against a closed form and against one JLCPCB blog example.
2. What JLCPCB's "impedance control" option physically does (width compensation, coupon, report).
3. Laminate loss tangent (0.020 assumed) and copper roughness; hence the loss figures are estimates.
4. The +-0.02 mm width, +-10 % prepreg and +-0.2 Dk spreads used in 2.4 are assumptions.
5. Surcharge for epoxy-filled and capped vias on a 4-layer board; ENIG thickness options; exact
   wording of order-form options in 4.9.
6. Whether JLCPCB accepts 0.20 mm wide QFN lands without comment given its "minimum SMD pad
   0.25 x 0.25 mm" line (the catalogue lists the RTL2832U for assembly, so the footprint must be
   buildable, but the sentence is there).
7. Whether an impedance-controlled JLC04161H-7628 board is "standard stack-up" for Economic PCBA.
8. PCBA stencil thickness (0.10 mm assumed in 3.6).
9. Meaning of the catalogue fields `leastPatchNumber`, `lossNumber`, `isBuyComponent`,
   `minPurchaseNum`, `preMinPurchaseNum`.
10. X-ray fee basis (per component per order, as computed, or otherwise).
11. Whether JLCPCB places the rails where the remark asks, and how the USB-C shell legs are soldered.
12. Rotation-correction table of 4.7 (every row), and that the CPL needs no coordinate offset.
13. Actual orderability, minimum quantity, price and lead time of R860 by pre-order; existence of any
    Global Sourcing offer for either chip; every external source in 5.3.
14. LCSC availability beyond the two product pages that returned "Part not found".
15. Shield clip C238199: land pattern, accepted wall thickness, height (datasheet not retrievable).
16. F connector body height; enclosure models and their inner dimensions.
17. Part counts used in the fee model of appendix D (100 lines, 75 extended, 2100 joints, 31 leadless
    packages per board) and all area estimates of the rear zone in 6.1.
18. Rules of 3.3 that parsed but were not exercised by a planted violation (list in 3.4).

## 10. Questions for the judge

1. Connectors on one edge (brief) or F on one end and USB + DC on the other (USB 6.3, electrically
   cleaner, two machined panels)? The floorplan supports both; the panel drawing and the position of
   the root hub depend on it.
2. Is 100 mm width (Eurocard enclosure) worth holding if it forces the cell to 25 x 35 mm including
   its fence, against TC's 27.5 x 40 mm target? The alternative is 110 x 170 mm.
3. Sourcing: is a 438-piece R860 pre-order (if that is the minimum) acceptable, or should both chips
   be consigned in exact quantities? And is the project prepared for broker-sourced RTL2832U with a
   lot qualification step, given that JLCPCB flags the part "no longer manufactured"?
4. May step 5.5.1 (three searches and one pre-order attempt in the JLCPCB account) be done now? It
   needs a logged-in account and commits money only at the pre-order payment.
5. Shield clips on every cell (56 placements, USD 1.22 and one BOM line per board) or bare rings
   only?
6. Accept the solder-mask-street exposed-pad pattern (fewer vias than TC specified: 9 instead of 16
   on the RTL2832U, 5 instead of 9 on the R860; 9 unchanged on the hubs), or pay for filled and
   capped vias from the first order?
7. Should RF be asked to add the DNP measurement landing at `LNA_OUT` (7.2 item 2)?

---

## Appendix A - field solver `zcalc.py` (python3 + numpy)

Runs in about ten minutes on this machine. No scipy needed.

```python
#!/usr/bin/env python3
"""OctoTuner - trace geometry for JLCPCB 4-layer stack-ups (05_jlcpcb_dfm.md, appendix A).

Quasi-static 2-D finite-volume field solver on a graded rectangular grid, pure numpy
(matrix-free Jacobi-preconditioned conjugate gradients). Handles
  * single microstrip, with or without coplanar ground (GCPW with lower ground plane),
  * edge-coupled pair (odd mode -> Zdiff, even mode -> Zcommon),
  * layered dielectric (two-ply prepregs), solder mask, trapezoidal trace (etch-back).
Z0 = 1/(c*sqrt(C*C_air)), eeff = C/C_air.  Conductor loss by Wheeler's incremental-
inductance rule evaluated numerically (all conductor surfaces receded by one grid step).

Model parameters are the ones JLCPCB publishes for its own calculator
(https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator and
https://jlcpcb.com/impedance, read 2026-12-01):
  outer copper 1 oz = 1.6 mil, trace top width = base width - 0.7 mil,
  solder mask 1.2 mil on laminate / 0.6 mil on copper / Dk 3.8,
  prepreg Dk: 7628 4.4, 3313 4.1, 2116 4.16, 1080 3.91; core Dk 4.6.
All lengths in mm.
"""
import math, sys
import numpy as np

E0, C0, MU0 = 8.8541878128e-12, 299792458.0, 4e-7 * math.pi
MIL = 0.0254
T_CU = 1.6 * MIL          # 0.0406 mm finished outer copper (JLC calculator value)
ETCH = 0.7 * MIL          # top width = base width - ETCH
SM_SUB, SM_CU, SM_ER = 1.2 * MIL, 0.6 * MIL, 3.8
SIGMA_CU = 5.8e7
TAND = 0.02               # ASSUMPTION for FR-4 (NP-155F class) near 1 GHz

STACKS = {                 # outer dielectric L1-L2, listed from L2 upwards: (thickness, Dk)
    "JLC04161H-7628":  [(0.2104, 4.4)],
    "JLC04161H-3313":  [(0.0994, 4.1)],
    "JLC04161H-2116":  [(0.1164, 4.16)],
    "JLC04161H-1080":  [(0.0764, 3.91)],
    "JLC04161H-7628A": [(0.0764, 3.91), (0.218, 4.4)],
    "JLC04161H-2116B": [(0.2104, 4.4), (0.124, 4.16)],
    "JLC04161H-7628E": [(0.2104, 4.4), (0.218, 4.4)],
    # L1 referenced to L3 through an L2 cut-out on JLC04161H-7628: prepreg + 1.065 mm core
    "7628, L2 removed (ref L3)": [(1.065, 4.6), (0.2104, 4.4)],
}


def axis(fine_to, d, far, ratio=1.18):
    """grid lines: uniform step d on [0, fine_to], then geometric growth out to >= far"""
    n = int(round(fine_to / d))
    xs = [i * d for i in range(n + 1)]
    step = d
    while xs[-1] < far:
        step *= ratio
        xs.append(xs[-1] + step)
    return np.array(xs)


def solve_cap(xl, yl, eps, fixed, vfix, tol=1e-10, itmax=20000):
    """capacitance (F/m) of the modelled domain: C = eps0 * sum(w * dV^2), electrodes at 0/1 V"""
    dx, dy = np.diff(xl), np.diff(yl)
    nx, ny = len(xl), len(yl)
    ep = np.zeros((nx + 1, ny + 1))                    # zero padding = natural (open) boundary
    ep[1:nx, 1:ny] = eps
    dyp = np.concatenate(([0.0], dy, [0.0]))
    dxp = np.concatenate(([0.0], dx, [0.0]))
    # weight of the edge between nodes (i,j)-(i+1,j) and (i,j)-(i,j+1)
    wx = (ep[1:nx, 0:ny] * dyp[None, 0:ny] + ep[1:nx, 1:ny + 1] * dyp[None, 1:ny + 1]) / (2 * dx[:, None])
    wy = (ep[0:nx, 1:ny] * dxp[0:nx, None] + ep[1:nx + 1, 1:ny] * dxp[1:nx + 1, None]) / (2 * dy[None, :])

    def A(v):
        r = np.zeros_like(v)
        fx = wx * (v[1:, :] - v[:-1, :]); r[:-1, :] -= fx; r[1:, :] += fx
        fy = wy * (v[:, 1:] - v[:, :-1]); r[:, :-1] -= fy; r[:, 1:] += fy
        return r

    diag = np.zeros((nx, ny))
    diag[:-1, :] += wx; diag[1:, :] += wx; diag[:, :-1] += wy; diag[:, 1:] += wy
    free = ~fixed
    V = np.where(fixed, vfix, 0.0)
    r = -A(V); r[fixed] = 0.0
    z = r / diag; p = z.copy(); rz = float((r * z).sum()); r0 = math.sqrt(float((r * r).sum())) or 1.0
    for _ in range(itmax):
        Ap = A(p); Ap[fixed] = 0.0
        a = rz / float((p * Ap).sum())
        V += a * p; r -= a * Ap
        if math.sqrt(float((r * r).sum())) < tol * r0:
            break
        z = r / diag; rz2 = float((r * z).sum()); p = z + (rz2 / rz) * p; rz = rz2
    W = float((wx * (V[1:, :] - V[:-1, :]) ** 2).sum() + (wy * (V[:, 1:] - V[:, :-1]) ** 2).sum())
    return E0 * W


def line(w, layers, gap=None, s=None, mode="single", mask=True, trapezoid=True, t=T_CU, d=None,
         recede=0.0, air_only=False):
    """Half-structure model.
    mode 'single': x = 0 is the centre of the trace (magnetic wall).  gap = distance to coplanar
                   ground on L1 (None = plain microstrip).
    mode 'odd' / 'even': x = 0 is the symmetry plane between two traces separated by s.
    recede: move every conductor surface back by this amount (loss calculation, air case).
    returns capacitance per metre of ONE trace (single: whole trace)."""
    if d is None:
        d = 0.005 if sum(th for th, _ in layers) < 0.6 else 0.01
    sn = lambda v: round(v / d) * d                       # every dimension is snapped to the grid
    layers = [(sn(th), er) for th, er in layers]
    h = sum(th for th, _ in layers)
    t, sm_sub, sm_cu = sn(t), sn(SM_SUB), max(d, sn(SM_CU))
    e = ETCH if trapezoid else 0.0
    x0 = 0.0 if mode == "single" else sn(s / 2.0)         # inner bottom edge of the trace
    x1 = sn(w / 2.0) if mode == "single" else x0 + sn(w)  # outer bottom edge
    xg = None if gap is None else x1 + sn(gap)            # bottom edge of coplanar ground
    span = (xg if xg is not None else x1) + max(0.25, 1.5 * h)
    xl = axis(span, d, span + 14 * h + 2.0)
    yl = axis(h + t + sm_cu + max(0.1, 0.5 * h), d, 14 * h + 3.0)
    xc, yc = 0.5 * (xl[1:] + xl[:-1]), 0.5 * (yl[1:] + yl[:-1])
    X, Y = np.meshgrid(xl, yl, indexing="ij")
    XC, YC = np.meshgrid(xc, yc, indexing="ij")
    eps = np.ones((len(xc), len(yc)))
    f = np.clip((Y - h) / t, 0.0, 1.0)                    # 0 at trace bottom, 1 at top
    fc = np.clip((YC - h) / t, 0.0, 1.0)
    q = 1e-9
    rc = recede
    # conductors (node sets)
    in_t = (Y >= h + rc - q) & (Y <= h + t - rc + q)
    if mode == "single":
        trace = in_t & (X <= x1 - e / 2 * f - rc + q)
    else:
        trace = in_t & (X >= x0 + e / 2 * f + rc - q) & (X <= x1 - e / 2 * f - rc + q)
    fixed = trace.copy(); vfix = trace.astype(float)
    gnd = (Y <= -1.0)                                     # placeholder, all False
    if xg is not None:
        gnd = in_t & (X >= xg + e / 2 * f + rc - q)
    fixed |= gnd
    fixed[:, 0] = True                                    # L2 plane (recession handled by caller)
    if mode == "odd":
        fixed[0, :] = True; vfix[0, :] = 0.0
        vfix[trace] = 1.0
    if not air_only:
        y = 0.0
        for th, er in layers:
            eps[(YC > y) & (YC < y + th)] = er
            y += th
        if mask:
            eps[(YC > h) & (YC < h + sm_sub)] = SM_ER                      # on the laminate
            cu_l = (x0 + e / 2 * fc) if mode != "single" else -1.0
            cu_r = x1 - e / 2 * fc
            over = (YC > h) & (YC < h + t + sm_cu) & (XC > cu_l - sm_cu) & (XC < cu_r + sm_cu)
            eps[over] = SM_ER                                              # conformal over the trace
            if xg is not None:
                eps[(YC > h) & (YC < h + t + sm_cu) & (XC > xg + e / 2 * fc - sm_cu)] = SM_ER
    c = solve_cap(xl, yl, eps, fixed, vfix)
    return 2 * c if mode == "single" else c


def z_single(w, layers, gap=None, **kw):
    c = line(w, layers, gap=gap, **kw)
    ca = line(w, layers, gap=gap, air_only=True, **kw)
    return 1 / (C0 * math.sqrt(c * ca)), c / ca


def z_pair(w, s, layers, **kw):
    out = {}
    for m in ("odd", "even"):
        c = line(w, layers, s=s, mode=m, **kw)
        ca = line(w, layers, s=s, mode=m, air_only=True, **kw)
        out[m] = (1 / (C0 * math.sqrt(c * ca)), c / ca)
    return out                                            # Zdiff = 2*Zodd, Zcomm = Zeven/2


def loss_terms(w, layers, gap=None, d=0.0025):
    """Z0, eeff and dL/dn (H/m per metre of surface recession) of a single line.
    Wheeler: all conductor surfaces recede by n.  Lowering the L2 plane by d is the same as lifting
    the L1 copper by d, so the receded air problem is: first layer thicker by d, L1 copper shrunk
    by d on every face."""
    z0, eeff = z_single(w, layers, gap=gap, d=d)
    ca0 = line(w, layers, gap=gap, air_only=True, d=d)
    lay = [(layers[0][0] + d, layers[0][1])] + list(layers[1:])
    ca1 = line(w, lay, gap=gap, air_only=True, recede=d, d=d)
    dLdn = (1 / (C0 ** 2 * ca1) - 1 / (C0 ** 2 * ca0)) / (d * 1e-3)
    return z0, eeff, dLdn, layers[-1][1]


def loss_db_per_100mm(terms, f_hz):
    z0, eeff, dLdn, er = terms
    delta = math.sqrt(1 / (math.pi * f_hz * MU0 * SIGMA_CU))            # skin depth, m
    R = 2 * math.pi * f_hz * dLdn * delta / 2                           # ohm/m
    a_c = R / (2 * z0) * 8.686 / 10
    a_d = math.pi * f_hz / C0 * math.sqrt(eeff) * TAND * (er * (eeff - 1) / (eeff * (er - 1))) * 8.686 / 10
    return a_c, a_d


def hammerstad(w, h, er, t=0.0):
    """Hammerstad & Jensen 1980 microstrip, with their strip-thickness correction"""
    u = w / h
    if t > 0:
        du1 = (t / h / math.pi) * math.log(1 + 4 * math.e / ((t / h) / math.tanh(math.sqrt(6.517 * u)) ** 2))
        dur = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * du1
        u1, ur = u + du1, u + dur
    else:
        u1 = ur = u
    def z01(u):
        fu = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / u) ** 0.7528)
        return 60 * math.log(fu / u + math.sqrt(1 + (2 / u) ** 2))
    def ee(u):
        a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
        b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
        return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    z = z01(ur) / math.sqrt(ee(ur))
    eeff = ee(ur) * (z01(u1) / z01(ur)) ** 2
    return z, eeff


def find_w(target, fn, lo, hi, step=0.01):
    """width giving the target impedance: bisection on grid-aligned widths, then linear interpolation"""
    i0, i1 = int(round(lo / step)), int(round(hi / step))
    z0, z1 = fn(i0 * step), fn(i1 * step)
    if not (z1 <= target <= z0):
        return None, [(i0 * step, z0), (i1 * step, z1)]
    while i1 - i0 > 1:
        im = (i0 + i1) // 2
        zm = fn(im * step)
        if zm >= target: i0, z0 = im, zm
        else: i1, z1 = im, zm
    return step * (i0 + (z0 - target) / (z0 - z1)), [(i0 * step, z0), (i1 * step, z1)]


def main():
    P = lambda *a: print(*a, flush=True)
    S = STACKS
    L7628 = S["JLC04161H-7628"]
    P("== 0. solver self-checks")
    for w, h, er in ((0.37, 0.21, 4.4), (0.15, 0.21, 4.4), (0.10, 0.10, 4.1), (1.0, 1.29, 4.6)):
        zs, es = z_single(w, [(h, er)], mask=False, trapezoid=False, t=0.035 if h < 0.6 else 0.04)
        zh, eh = hammerstad(w, h, er, 0.035 if h < 0.6 else 0.04)
        P(f"  bare rectangular microstrip w {w} h {h} er {er}: solver {zs:6.2f} ohm eeff {es:.3f} | Hammerstad-Jensen {zh:6.2f} ohm eeff {eh:.3f} | diff {100*(zs-zh)/zh:+.1f} %")
    za, _ = z_single(0.15, L7628, d=0.0025); zb, _ = z_single(0.15, L7628, d=0.005); zc, _ = z_single(0.15, L7628, d=0.01)
    P(f"  grid convergence, 7628 w 0.15 with mask and trapezoid: d 10 um {zc:.2f}, d 5 um {zb:.2f}, d 2.5 um {za:.2f} ohm (5 um is the default)")

    P("\n== 1. single-ended microstrip on L1 over L2, JLC calculator parameters (mask, trapezoid, 1.6 mil Cu)")
    w75 = {}
    for name in ("JLC04161H-7628", "JLC04161H-7628A", "JLC04161H-2116B", "JLC04161H-7628E", "JLC04161H-2116", "JLC04161H-3313", "JLC04161H-1080"):
        lay = S[name]; h = sum(t for t, _ in lay)
        row = []
        for tgt in (75.0, 50.0):
            lo, hi = (0.30 * h, 1.1 * h) if tgt == 75 else (1.2 * h, 2.2 * h)
            w, tab = find_w(tgt, lambda w: z_single(w, lay)[0], max(lo, 0.03), hi, step=0.01)
            if tgt == 75: w75[name] = w
            row.append(f"{tgt:.0f} ohm: w = {w:.3f} mm" if w else f"{tgt:.0f} ohm: outside scan ({tab[0][0]:.3f} mm = {tab[0][1]:.1f} ohm, {tab[-1][0]:.3f} mm = {tab[-1][1]:.1f} ohm)")
        P(f"  {name:18s} h {h:.4f} mm | " + " | ".join(row))

    P("\n== 2. JLC04161H-7628, impedance versus width (microstrip, with mask)")
    for w in (0.09, 0.10, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.20, 0.25, 0.30, 0.33, 0.35, 0.37, 0.40):
        z, e = z_single(w, L7628); zn, en = z_single(w, L7628, mask=False)
        P(f"  w {w:.3f} mm: Z0 {z:5.1f} ohm, eeff {e:.2f}  (no mask: {zn:5.1f} ohm, eeff {en:.2f})")

    P("\n== 3. JLC04161H-7628, grounded coplanar (GCPW) on L1 over L2: width for 75 and 50 ohm versus gap")
    for g in (0.15, 0.20, 0.25, 0.30, 0.40, 0.60):
        row = []
        for tgt, lo, hi in ((75.0, 0.09, 0.19), (50.0, 0.22, 0.40)):
            w, tab = find_w(tgt, lambda w: z_single(w, L7628, gap=g)[0], lo, hi, step=0.01)
            row.append(f"{tgt:.0f} ohm: w = {w:.3f} mm" if w else f"{tgt:.0f} ohm: outside {lo}-{hi} mm ({tab[0][1]:.1f}..{tab[-1][1]:.1f} ohm)")
        P(f"  gap {g:.2f} mm | " + " | ".join(row))
    for w, g in ((0.12, 0.20), (0.13, 0.30), (0.14, 0.30), (0.14, 0.40), (0.14, 0.60), (0.15, 0.40), (0.33, 0.30), (0.35, 0.40)):
        z, e = z_single(w, L7628, gap=g)
        P(f"  check w {w:.2f} gap {g:.2f}: {z:5.1f} ohm eeff {e:.2f}")

    P("\n== 4. JLC04161H-7628, 90 ohm edge-coupled pair on L1 over L2 (with mask)")
    for w, s in ((0.20, 0.15), (0.22, 0.15), (0.23, 0.15), (0.25, 0.15), (0.25, 0.18), (0.25, 0.20), (0.27, 0.20), (0.28, 0.20), (0.30, 0.20), (0.30, 0.25)):
        r = z_pair(w, s, L7628)
        P(f"  w {w:.2f} s {s:.2f}: Zdiff {2*r['odd'][0]:5.1f} ohm, Zodd {r['odd'][0]:.1f}, Zeven {r['even'][0]:.1f}, Zcommon {r['even'][0]/2:.1f} ohm, eeff odd {r['odd'][1]:.2f}")
    for w, s in ((0.20, 0.20), (0.20, 0.15)):
        r = z_pair(w, s, L7628)
        P(f"  neck-down at IC pins w {w:.2f} s {s:.2f}: Zdiff {2*r['odd'][0]:5.1f} ohm")
    r = z_pair(0.33, 0.31, [(0.20, 4.4)])
    P(f"  JLC blog example (h 0.20, w 0.33, s 0.31; Dk not stated there, 4.4 used here): Zdiff {2*r['odd'][0]:.1f} ohm; single line {z_single(0.33, [(0.20, 4.4)])[0]:.1f} ohm (blog: 90 / 50.47)")

    P("\n== 5. tolerance of the chosen geometries on JLC04161H-7628")
    def tol(label, fn):
        nom = fn(0.0, 1.0, 0.0)
        dw = (fn(+0.02, 1, 0) - fn(-0.02, 1, 0)) / 2            # +-0.02 mm line width
        dh = (fn(0, 1.1, 0) - fn(0, 0.9, 0)) / 2                # +-10 % prepreg thickness
        de = (fn(0, 1, 0.2) - fn(0, 1, -0.2)) / 2               # +-0.2 Dk
        rss = math.sqrt(dw ** 2 + dh ** 2 + de ** 2); wc = abs(dw) + abs(dh) + abs(de)
        P(f"  {label}: nominal {nom:.1f} ohm; width +-0.02 mm -> {dw:+.1f}; prepreg +-10 % -> {dh:+.1f}; Dk +-0.2 -> {de:+.1f}; RSS +-{rss:.1f} ohm ({100*rss/nom:.1f} %), worst-case sum +-{wc:.1f} ohm ({100*wc/nom:.1f} %)")
    lay = lambda kh, de: [(0.21 * kh, 4.4 + de)]
    tol("75 ohm microstrip w 0.14           ", lambda dw, kh, de: z_single(0.14 + dw, lay(kh, de))[0])
    tol("75 ohm GCPW w 0.14 gap 0.40        ", lambda dw, kh, de: z_single(0.14 + dw, lay(kh, de), gap=0.40 - dw)[0])
    tol("50 ohm microstrip w 0.35           ", lambda dw, kh, de: z_single(0.35 + dw, lay(kh, de))[0])
    tol("90 ohm pair w 0.28 s 0.20 (Zdiff)  ", lambda dw, kh, de: 2 * z_pair(0.28 + dw, 0.20 - dw, lay(kh, de))["odd"][0])
    for dw in (-0.03, 0.03):
        P(f"  JLC published track-width tolerance +-20 % applied to 0.14 mm (w {0.14+dw:.2f}): {z_single(0.14 + dw, L7628)[0]:.1f} ohm")

    P("\n== 6. loss, dB per 100 mm (smooth copper, tan d = %.3f assumed)" % TAND)
    lw = S["7628, L2 removed (ref L3)"]
    w3, _ = find_w(75.0, lambda w: z_single(w, lw)[0], 0.8, 1.6, step=0.1)
    w3 = round(w3 / 0.02) * 0.02
    w7a = round(w75["JLC04161H-7628A"] / 0.01) * 0.01
    cases = (("7628 microstrip 75 ohm w 0.14", 0.14, L7628, None, 0.0025), ("7628 GCPW 75 ohm w 0.14 g 0.40", 0.14, L7628, 0.40, 0.0025),
             ("7628 microstrip 50 ohm w 0.35", 0.35, L7628, None, 0.0025), ("7628A microstrip 75 ohm w %.2f" % w7a, w7a, S["JLC04161H-7628A"], None, 0.0025),
             ("7628 L2 cut-out (ref L3) w %.2f" % w3, w3, lw, None, 0.005))
    for label, w, layr, g, d in cases:
        tm = loss_terms(w, layr, gap=g, d=d)
        row = []
        for f in (200e6, 500e6, 862e6):
            ac, ad = loss_db_per_100mm(tm, f)
            row.append(f"{f/1e6:.0f} MHz: cond {ac:.2f} + diel {ad:.2f} = {ac+ad:.2f}")
        P(f"  {label:34s} Z {tm[0]:.1f} | " + " | ".join(row))

    P("\n== 7. coupling between two parallel 75 ohm lines, no guard trace (k = (Ze-Zo)/(Ze+Zo))")
    for label, w, layr, seps in (("7628 microstrip w 0.14", 0.14, L7628, (0.30, 0.45, 0.60, 1.0, 1.5)), ("L2 cut-out ref L3 w %.2f" % w3, w3, lw, (1.5, 3.0, 5.0, 8.0))):
        for s in seps:
            r = z_pair(w, s, layr)
            ze, zo = r["even"][0], r["odd"][0]
            k = (ze - zo) / (ze + zo)
            dv = (math.sqrt(r["even"][1]) - math.sqrt(r["odd"][1])) / C0          # s/m
            fext = abs(math.pi * 862e6 * dv * 0.1)                                # 100 mm parallel run
            P(f"  {label}: edge-to-edge {s:.2f} mm: near end k = {k:.4f} ({20*math.log10(max(k,1e-9)):.1f} dB); far end, 100 mm at 862 MHz: {20*math.log10(max(fext,1e-9)):.1f} dB")

    P("\n== 8. lumped discontinuities on a 75 ohm line at 862 MHz (parallel-plate estimates, fringe factor 1.6 assumed)")
    zl, el = z_single(0.14, L7628)
    for label, a, b in (("0402 pad 0.6 x 0.5 mm", 0.6, 0.5), ("0603 pad 0.9 x 0.8 mm", 0.9, 0.8), ("SOT-363 pad 0.4 x 0.6 mm", 0.4, 0.6)):
        c_pp = E0 * 4.4 * (a * b * 1e-6) / 0.2104e-3
        c_line = math.sqrt(el) / (C0 * zl) * b * 1e-3
        ex = 1.6 * c_pp - c_line
        P(f"  {label}: plate {c_pp*1e15:.0f} fF, x1.6 = {1.6*c_pp*1e15:.0f} fF, minus the {b} mm of line it replaces = {ex*1e15:.0f} fF excess -> -j{1/(2*math.pi*862e6*ex):.0f} ohm, return loss about {-20*math.log10(2*math.pi*862e6*ex*75/2):.0f} dB")
    for dpad, dap in ((1.8, 3.0), (1.8, 4.0), (1.8, 5.0), (2.0, 5.0)):
        c = 2 * math.pi * E0 * 4.5 * 1.6e-3 / math.log(dap / dpad)
        P(f"  F centre pin: pad/barrel dia {dpad} mm, plane antipad {dap} mm, 1.6 mm FR-4 (coaxial estimate): {c*1e12:.2f} pF -> -j{1/(2*math.pi*862e6*c):.0f} ohm")
    for f in (200e6, 500e6, 862e6):
        P(f"  wavelength on 7628 microstrip (eeff {el:.2f}) at {f/1e6:.0f} MHz: {C0/f/math.sqrt(el)*1e3:.0f} mm, lambda/20 = {C0/f/math.sqrt(el)*1e3/20:.1f} mm")


if __name__ == "__main__":
    main()
```

## Appendix B - output of `zcalc.py` (run 2026-12-01)

```text
== 0. solver self-checks
  bare rectangular microstrip w 0.37 h 0.21 er 4.4: solver  50.03 ohm eeff 3.201 | Hammerstad-Jensen  50.14 ohm eeff 3.186 | diff -0.2 %
  bare rectangular microstrip w 0.15 h 0.21 er 4.4: solver  75.95 ohm eeff 2.937 | Hammerstad-Jensen  76.37 ohm eeff 2.915 | diff -0.5 %
  bare rectangular microstrip w 0.1 h 0.1 er 4.1: solver  64.94 ohm eeff 2.770 | Hammerstad-Jensen  65.40 ohm eeff 2.749 | diff -0.7 %
  bare rectangular microstrip w 1.0 h 1.29 er 4.6: solver  76.63 ohm eeff 3.199 | Hammerstad-Jensen  76.78 ohm eeff 3.184 | diff -0.2 %
  grid convergence, 7628 w 0.15 with mask and trapezoid: d 10 um 70.62, d 5 um 72.65, d 2.5 um 72.70 ohm (5 um is the default)

== 1. single-ended microstrip on L1 over L2, JLC calculator parameters (mask, trapezoid, 1.6 mil Cu)
  JLC04161H-7628     h 0.2104 mm | 75 ohm: w = 0.137 mm | 50 ohm: w = 0.351 mm
  JLC04161H-7628A    h 0.2944 mm | 75 ohm: w = 0.213 mm | 50 ohm: w = 0.519 mm
  JLC04161H-2116B    h 0.3344 mm | 75 ohm: w = 0.250 mm | 50 ohm: w = 0.597 mm
  JLC04161H-7628E    h 0.4284 mm | 75 ohm: w = 0.323 mm | 50 ohm: w = 0.763 mm
  JLC04161H-2116     h 0.1164 mm | 75 ohm: w = 0.065 mm | 50 ohm: w = 0.186 mm
  JLC04161H-3313     h 0.0994 mm | 75 ohm: w = 0.054 mm | 50 ohm: w = 0.159 mm
  JLC04161H-1080     h 0.0764 mm | 75 ohm: w = 0.037 mm | 50 ohm: w = 0.117 mm

== 2. JLC04161H-7628, impedance versus width (microstrip, with mask)
  w 0.090 mm: Z0  85.5 ohm, eeff 3.23  (no mask:  91.2 ohm, eeff 2.84)
  w 0.100 mm: Z0  82.9 ohm, eeff 3.24  (no mask:  88.3 ohm, eeff 2.86)
  w 0.120 mm: Z0  78.4 ohm, eeff 3.25  (no mask:  83.0 ohm, eeff 2.90)
  w 0.130 mm: Z0  76.4 ohm, eeff 3.26  (no mask:  80.7 ohm, eeff 2.92)
  w 0.140 mm: Z0  74.4 ohm, eeff 3.27  (no mask:  78.6 ohm, eeff 2.93)
  w 0.150 mm: Z0  72.7 ohm, eeff 3.27  (no mask:  76.5 ohm, eeff 2.95)
  w 0.160 mm: Z0  71.0 ohm, eeff 3.28  (no mask:  74.6 ohm, eeff 2.96)
  w 0.170 mm: Z0  69.4 ohm, eeff 3.29  (no mask:  72.9 ohm, eeff 2.98)
  w 0.180 mm: Z0  67.8 ohm, eeff 3.29  (no mask:  71.2 ohm, eeff 2.99)
  w 0.200 mm: Z0  65.0 ohm, eeff 3.31  (no mask:  68.1 ohm, eeff 3.02)
  w 0.250 mm: Z0  59.1 ohm, eeff 3.34  (no mask:  61.5 ohm, eeff 3.08)
  w 0.300 mm: Z0  54.2 ohm, eeff 3.38  (no mask:  56.2 ohm, eeff 3.14)
  w 0.330 mm: Z0  51.6 ohm, eeff 3.40  (no mask:  53.5 ohm, eeff 3.17)
  w 0.350 mm: Z0  50.1 ohm, eeff 3.41  (no mask:  51.8 ohm, eeff 3.19)
  w 0.370 mm: Z0  48.6 ohm, eeff 3.42  (no mask:  50.2 ohm, eeff 3.21)
  w 0.400 mm: Z0  46.6 ohm, eeff 3.44  (no mask:  48.1 ohm, eeff 3.23)

== 3. JLC04161H-7628, grounded coplanar (GCPW) on L1 over L2: width for 75 and 50 ohm versus gap
  gap 0.15 mm | 75 ohm: outside 0.09-0.19 mm (72.1..57.0 ohm) | 50 ohm: w = 0.264 mm
  gap 0.20 mm | 75 ohm: w = 0.099 mm | 50 ohm: w = 0.296 mm
  gap 0.25 mm | 75 ohm: w = 0.112 mm | 50 ohm: w = 0.314 mm
  gap 0.30 mm | 75 ohm: w = 0.120 mm | 50 ohm: w = 0.326 mm
  gap 0.40 mm | 75 ohm: w = 0.128 mm | 50 ohm: w = 0.338 mm
  gap 0.60 mm | 75 ohm: w = 0.134 mm | 50 ohm: w = 0.346 mm
  check w 0.12 gap 0.20:  70.7 ohm eeff 3.08
  check w 0.13 gap 0.30:  73.0 ohm eeff 3.13
  check w 0.14 gap 0.30:  71.2 ohm eeff 3.14
  check w 0.14 gap 0.40:  72.8 ohm eeff 3.18
  check w 0.14 gap 0.60:  73.9 ohm eeff 3.23
  check w 0.15 gap 0.40:  71.1 ohm eeff 3.19
  check w 0.33 gap 0.30:  49.7 ohm eeff 3.27
  check w 0.35 gap 0.40:  49.1 ohm eeff 3.32

== 4. JLC04161H-7628, 90 ohm edge-coupled pair on L1 over L2 (with mask)
  w 0.20 s 0.15: Zdiff  96.6 ohm, Zodd 48.3, Zeven 79.5, Zcommon 39.8 ohm, eeff odd 3.01
  w 0.22 s 0.15: Zdiff  93.4 ohm, Zodd 46.7, Zeven 76.0, Zcommon 38.0 ohm, eeff odd 3.01
  w 0.23 s 0.15: Zdiff  91.9 ohm, Zodd 45.9, Zeven 74.4, Zcommon 37.2 ohm, eeff odd 3.02
  w 0.25 s 0.15: Zdiff  89.1 ohm, Zodd 44.5, Zeven 71.3, Zcommon 35.6 ohm, eeff odd 3.03
  w 0.25 s 0.18: Zdiff  93.1 ohm, Zodd 46.5, Zeven 69.9, Zcommon 35.0 ohm, eeff odd 3.03
  w 0.25 s 0.20: Zdiff  95.3 ohm, Zodd 47.6, Zeven 69.1, Zcommon 34.5 ohm, eeff odd 3.04
  w 0.27 s 0.20: Zdiff  92.3 ohm, Zodd 46.2, Zeven 66.4, Zcommon 33.2 ohm, eeff odd 3.05
  w 0.28 s 0.20: Zdiff  90.9 ohm, Zodd 45.5, Zeven 65.2, Zcommon 32.6 ohm, eeff odd 3.05
  w 0.30 s 0.20: Zdiff  88.3 ohm, Zodd 44.1, Zeven 62.8, Zcommon 31.4 ohm, eeff odd 3.06
  w 0.30 s 0.25: Zdiff  92.2 ohm, Zodd 46.1, Zeven 61.4, Zcommon 30.7 ohm, eeff odd 3.08
  neck-down at IC pins w 0.20 s 0.20: Zdiff 103.9 ohm
  neck-down at IC pins w 0.20 s 0.15: Zdiff  96.6 ohm
  JLC blog example (h 0.20, w 0.33, s 0.31; Dk not stated there, 4.4 used here): Zdiff 89.4 ohm; single line 50.2 ohm (blog: 90 / 50.47)

== 5. tolerance of the chosen geometries on JLC04161H-7628
  75 ohm microstrip w 0.14           : nominal 74.4 ohm; width +-0.02 mm -> -3.7; prepreg +-10 % -> +3.1; Dk +-0.2 -> -1.3; RSS +-5.0 ohm (6.7 %), worst-case sum +-8.1 ohm (10.9 %)
  75 ohm GCPW w 0.14 gap 0.40        : nominal 72.8 ohm; width +-0.02 mm -> -3.8; prepreg +-10 % -> +2.7; Dk +-0.2 -> -1.3; RSS +-4.9 ohm (6.7 %), worst-case sum +-7.8 ohm (10.7 %)
  50 ohm microstrip w 0.35           : nominal 50.1 ohm; width +-0.02 mm -> -1.5; prepreg +-10 % -> +2.8; Dk +-0.2 -> -1.0; RSS +-3.3 ohm (6.6 %), worst-case sum +-5.2 ohm (10.4 %)
  90 ohm pair w 0.28 s 0.20 (Zdiff)  : nominal 90.9 ohm; width +-0.02 mm -> -4.7; prepreg +-10 % -> +2.8; Dk +-0.2 -> -1.5; RSS +-5.7 ohm (6.2 %), worst-case sum +-9.0 ohm (9.9 %)
  JLC published track-width tolerance +-20 % applied to 0.14 mm (w 0.11): 80.6 ohm
  JLC published track-width tolerance +-20 % applied to 0.14 mm (w 0.17): 69.4 ohm

== 6. loss, dB per 100 mm (smooth copper, tan d = 0.020 assumed)
  7628 microstrip 75 ohm w 0.14      Z 74.5 | 200 MHz: cond 0.12 + diel 0.06 = 0.18 | 500 MHz: cond 0.18 + diel 0.15 = 0.33 | 862 MHz: cond 0.24 + diel 0.25 = 0.50
  7628 GCPW 75 ohm w 0.14 g 0.40     Z 72.8 | 200 MHz: cond 0.12 + diel 0.06 = 0.18 | 500 MHz: cond 0.19 + diel 0.14 = 0.33 | 862 MHz: cond 0.25 + diel 0.25 = 0.50
  7628 microstrip 50 ohm w 0.35      Z 50.1 | 200 MHz: cond 0.09 + diel 0.06 = 0.15 | 500 MHz: cond 0.15 + diel 0.15 = 0.30 | 862 MHz: cond 0.19 + diel 0.26 = 0.46
  7628A microstrip 75 ohm w 0.21     Z 75.4 | 200 MHz: cond 0.08 + diel 0.06 = 0.14 | 500 MHz: cond 0.13 + diel 0.14 = 0.28 | 862 MHz: cond 0.17 + diel 0.25 = 0.42
  7628 L2 cut-out (ref L3) w 1.02    Z 75.4 | 200 MHz: cond 0.02 + diel 0.06 = 0.08 | 500 MHz: cond 0.04 + diel 0.15 = 0.18 | 862 MHz: cond 0.05 + diel 0.25 = 0.30

== 7. coupling between two parallel 75 ohm lines, no guard trace (k = (Ze-Zo)/(Ze+Zo))
  7628 microstrip w 0.14: edge-to-edge 0.30 mm: near end k = 0.1341 (-17.5 dB); far end, 100 mm at 862 MHz: -19.1 dB
  7628 microstrip w 0.14: edge-to-edge 0.45 mm: near end k = 0.0778 (-22.2 dB); far end, 100 mm at 862 MHz: -20.5 dB
  7628 microstrip w 0.14: edge-to-edge 0.60 mm: near end k = 0.0497 (-26.1 dB); far end, 100 mm at 862 MHz: -22.4 dB
  7628 microstrip w 0.14: edge-to-edge 1.00 mm: near end k = 0.0209 (-33.6 dB); far end, 100 mm at 862 MHz: -27.6 dB
  7628 microstrip w 0.14: edge-to-edge 1.50 mm: near end k = 0.0103 (-39.7 dB); far end, 100 mm at 862 MHz: -33.0 dB
  L2 cut-out ref L3 w 1.02: edge-to-edge 1.50 mm: near end k = 0.1319 (-17.6 dB); far end, 100 mm at 862 MHz: -17.8 dB
  L2 cut-out ref L3 w 1.02: edge-to-edge 3.00 mm: near end k = 0.0540 (-25.4 dB); far end, 100 mm at 862 MHz: -21.2 dB
  L2 cut-out ref L3 w 1.02: edge-to-edge 5.00 mm: near end k = 0.0243 (-32.3 dB); far end, 100 mm at 862 MHz: -26.0 dB
  L2 cut-out ref L3 w 1.02: edge-to-edge 8.00 mm: near end k = 0.0112 (-39.0 dB); far end, 100 mm at 862 MHz: -31.9 dB

== 8. lumped discontinuities on a 75 ohm line at 862 MHz (parallel-plate estimates, fringe factor 1.6 assumed)
  0402 pad 0.6 x 0.5 mm: plate 56 fF, x1.6 = 89 fF, minus the 0.5 mm of line it replaces = 48 fF excess -> -j3815 ohm, return loss about 40 dB
  0603 pad 0.9 x 0.8 mm: plate 133 fF, x1.6 = 213 fF, minus the 0.8 mm of line it replaces = 149 fF excess -> -j1243 ohm, return loss about 30 dB
  SOT-363 pad 0.4 x 0.6 mm: plate 44 fF, x1.6 = 71 fF, minus the 0.6 mm of line it replaces = 23 fF excess -> -j8199 ohm, return loss about 47 dB
  F centre pin: pad/barrel dia 1.8 mm, plane antipad 3.0 mm, 1.6 mm FR-4 (coaxial estimate): 0.78 pF -> -j235 ohm
  F centre pin: pad/barrel dia 1.8 mm, plane antipad 4.0 mm, 1.6 mm FR-4 (coaxial estimate): 0.50 pF -> -j368 ohm
  F centre pin: pad/barrel dia 1.8 mm, plane antipad 5.0 mm, 1.6 mm FR-4 (coaxial estimate): 0.39 pF -> -j471 ohm
  F centre pin: pad/barrel dia 2.0 mm, plane antipad 5.0 mm, 1.6 mm FR-4 (coaxial estimate): 0.44 pF -> -j422 ohm
  wavelength on 7628 microstrip (eeff 3.27) at 200 MHz: 829 mm, lambda/20 = 41.5 mm
  wavelength on 7628 microstrip (eeff 3.27) at 500 MHz: 332 mm, lambda/20 = 16.6 mm
  wavelength on 7628 microstrip (eeff 3.27) at 862 MHz: 192 mm, lambda/20 = 9.6 mm
```

Limits of the model: quasi-static (no dispersion; adequate below 1 GHz for lines 0.2 mm above the
plane); Dk frequency-independent; mask modelled as a conformal layer with the calculator's
thicknesses; 5 um grid (2.5 um for the loss derivative), widths resolved to 10 um; open boundaries
at 14 h + 2 mm. Grid convergence: 72.65 ohm at 5 um against 72.70 ohm at 2.5 um for the 0.15 mm line.
The L3-referenced (1.29 mm) cases use a 10 um grid, validated by the fourth self-check line (-0.2 %).
The far-end coupling figures assume weak coupling and matched ends. The discontinuity figures in
section 8 of the output are parallel-plate estimates with an assumed fringe factor.

## Appendix C - `octotuner.kicad_dru`

The file is the code block of section 3.3, verbatim.

## Appendix D - outline, fee and exposed-pad budget `mech.py` (python3)

```python
#!/usr/bin/env python3
"""OctoTuner - board outline budget (05_jlcpcb_dfm.md, appendix C). All dimensions in mm.
Floorplan: connector edge = one 100 mm edge (x = 0). Rear zone of depth D_REAR holds the three
connectors and the RF front end, power entry and root hub. Behind it the cell field: two banks of
four cells, RF ports facing a central RF spine, USB/power ends facing the two long edges, one leaf
hub in a gap in the middle of each bank."""
EDGE = 3.0            # bare margin on the long edges (card-guide slot / JLC rail side)
# spine: 8 lines, 4 each side of a centre fence: line 0.14, 1.5 mm between lines (guard + vias), 1.0 mm fences
SPINE = 2 * (4 * 0.14 + 3 * 1.5 + 2 * 1.0) + 1.0
def budget(cell_pitch, cell_len, hub_gap=15.0, spine=SPINE, usb_strip=4.0, d_rear=40.0, far_margin=3.0):
    width = 2 * (EDGE + usb_strip + cell_len) + spine
    length = d_rear + 4 * cell_pitch + hub_gap + far_margin
    return width, length
print("rear zone area need: RF front end 30x20 + F connector 13x16, USB entry + root hub 30x25, DC entry + buck + LDOs 40x30")
need = 30*20 + 13*16 + 30*25 + 40*30
print(f"  sum {need} mm2; with 40 % routing overhead {1.4*need:.0f} mm2 -> depth {1.4*need/100:.1f} mm on a 100 mm edge -> D_REAR = 40 mm")
for label, pitch, clen in (("cell 25 x 35 (brief)", 25.0, 35.0), ("cell 27.5 x 35 parts / 40 pitch (01_tuner_core)", 27.5, 35.0), ("cell 27.5 x 40", 27.5, 40.0)):
    w, l = budget(pitch, clen)
    print(f"{label:48s}: width {w:.0f} mm, length {l:.1f} mm, area {w*l/100:.0f} cm2")
# RF branch length estimate for the 100 x 160 floorplan: star at x = 36, spine on the centre line
for pitch in (25.0, 27.5):
    xs = [40 + pitch * (i + 0.5) + (15 if i >= 2 else 0) for i in range(4)]
    lens = [x - 36 + 7 for x in xs]          # run along the spine + 7 mm turn into the cell
    print(f"pitch {pitch}: branch lengths {', '.join('%.0f' % v for v in lens)} mm (each used twice); loss of the longest at 862 MHz at 0.50 dB/100 mm: {max(lens)*0.005:.2f} dB, spread {(max(lens)-min(lens))*0.005:.2f} dB")
# spine width: 8 lines, 4 each side of a centre guard: line 0.14 + clearance 1.5 to the next line (guard trace + via fence in it)
print(f"spine: 2 x (4 x 0.14 + 3 x 1.5 + 2 x 1.0 edge fences) + 1.0 centre fence = {SPINE:.1f} mm")
# JLC panel check
for w, l in ((100, 160), (100, 180), (100, 220)):
    print(f"board {w} x {l}: with 5 mm rails on the long edges {w+10} x {l} mm; JLC PCBA limit 250 x 250 (panel) / 460 x 500 (single): {'ok' if l <= 250 else 'too long'}; area {w*l/100:.0f} cm2 (large-size fee above 650 cm2)")
# M3
print("M3: clearance hole 3.2 mm (ISO 273 fine series), pad 6.0 mm, keep-out 7.0 mm for a pan head / washer; hole centre 5.0 mm from both edges -> copper ring 2.0 mm from the edge")

# ---------------------------------------------------------------- PCBA fee model (JLCPCB price page, 2026-10-22 edition)
# ASSUMPTIONS (not from a finished BOM): 100 unique part numbers of which 75 Extended; 660 SMT placements and
# 2100 SMT joints per board; 8 hand/wave joints (F connector 5, DC jack 3); 31 leadless packages per board.
N_ALL, N_EXT, JOINTS, THT, LEADLESS, AREA_CM2 = 100, 75, 2100, 8, 31, 160
def xray(n):
    for lim, p in ((10, 1.64), (50, 0.82), (200, 0.49), (500, 0.33), (1000, 0.25), (3000, 0.16), (99999, 0.082)):
        if n <= lim: return n * p
def standard(q):
    fixtures = 2 if q < 30 else 3 if q < 100 else 5
    fixed = 25.56 + 8.21 + 1.53 * N_ALL + 8.21 * fixtures + 3.58
    var = q * (0.0016 * JOINTS + 0.0164 * THT + 0.50 + 0.00003 * AREA_CM2)
    return fixed, var, xray(LEADLESS * q)
def economic(q):
    fixed = 8.18 + 1.53 + 3.07 * N_EXT + 3.58 + 0.45
    var = q * (0.0016 * JOINTS + 0.0164 * THT)
    return fixed, var, xray(LEADLESS * q)
print("\nPCBA fees without parts and bare boards (USD); X-ray line = literal reading of the price table, UNVERIFIED")
for q in (5, 10, 30):
    for name, fn in (("Standard", standard), ("Economic", economic)):
        f, v, x = fn(q)
        print(f"  {q:3d} boards {name:8s}: fixed {f:7.2f} + per-board {v:6.2f} + X-ray {x:6.2f} = {f+v+x:7.2f}  ({(f+v+x)/q:6.2f} per board)")
print(f"  feeder fee break-even: Standard 1.53 x all lines vs Economic 3.07 x extended lines -> equal when extended share = {1.53/3.07*100:.0f} %")
# spare quantities for the two consigned / pre-ordered ICs
for q in (5, 10, 30):
    print(f"  {q} boards: {8*q} pcs each of RTL2832U and R860 on the boards; order {8*q + max(5, round(0.05*8*q))} (+5 % or 5 pcs attrition, whichever is larger; own allowance)")

# ---------------------------------------------------------------- exposed-pad via / paste budget
import math
STENCIL = 0.10        # mm, ASSUMPTION (JLCPCB does not publish the PCBA stencil thickness on the pages read)
METAL = 0.5           # solder metal volume fraction of type-4 paste, typical
def ep(name, side, nvia, cover=0.60, drill=0.20, board=1.6, plating=0.018):
    solder = side * side * cover * STENCIL * METAL                    # mm3 of metal printed
    finished = drill - 2 * plating                                    # open barrel diameter
    barrel = math.pi * (finished / 2) ** 2 * board                    # mm3 one open via can take
    r_el = 1.72e-8 * board * 1e-3 / (math.pi * drill * 1e-3 * plating * 1e-3) * 1e3            # mohm per via
    r_th = 0.2104e-3 / (385 * math.pi * drill * 1e-3 * plating * 1e-3)                       # K/W per via, L1 -> L2
    print(f"  {name}: land {side} x {side} mm, paste {cover*100:.0f} % x {STENCIL} mm -> {solder:.2f} mm3 solder metal; "
          f"{nvia} open {drill} mm vias could take up to {nvia*barrel:.2f} mm3 ({100*nvia*barrel/solder:.0f} % of it); "
          f"per via {r_el:.1f} mohm, {r_th:.0f} K/W to L2 -> {nvia} vias {r_th/nvia:.1f} K/W")
print("\nexposed pads: solder available versus what open vias in the pad could wick away (worst case, barrel filled)")
ep("RTL2832U QFN-48, 4 x 4 via array", 4.3, 16)
ep("RTL2832U QFN-48, 9 vias (count used with masked streets)", 4.3, 9)
ep("R860 QFN-24, 3 x 3 via array", 2.7, 9)
ep("R860 QFN-24, 5 vias (count used with masked streets)", 2.7, 5)
ep("USB2514B QFN-36, 3 x 3 via array", 3.7, 9)
# solder-mask web between QFN lands
for pitch, pad in ((0.40, 0.20), (0.50, 0.25)):
    for exp in (0.0, 0.025, 0.05):
        print(f"  pitch {pitch} pad {pad}: mask expansion {exp:.3f} mm -> web {pitch - pad - 2*exp:.3f} mm (JLC minimum 0.10 mm green, 0.13 mm black/white)")
# exposed-pad pattern: copper land divided by a solder-mask cross (street) into 2 x 2 windows
def cross(name, side, street=0.60, paste_inset=0.10, vias_per_arm=2):
    win = (side - street) / 2
    paste = win - 2 * paste_inset
    arm = win
    print(f"  {name}: land {side} mm, cross {street} mm -> 4 mask windows of {win:.2f} mm ({400*win*win/side**2:.0f} % of the land); "
          f"paste {paste:.2f} mm squares = {400*paste*paste/side**2:.0f} % coverage; "
          f"vias in the cross: 1 + 4 x {vias_per_arm} = {1+4*vias_per_arm} (arm length {arm:.2f} mm); via pad 0.45 mm in a {street} mm street leaves {(street-0.45)/2:.3f} mm of mask each side")
print("\nexposed-pad pattern with masked streets")
cross("RTL2832U", 4.3, vias_per_arm=2)
cross("USB2514B", 3.7, vias_per_arm=2)
cross("R860", 2.7, paste_inset=0.025, vias_per_arm=1)
```

Output (2026-12-01):

```text
rear zone area need: RF front end 30x20 + F connector 13x16, USB entry + root hub 30x25, DC entry + buck + LDOs 40x30
  sum 2758 mm2; with 40 % routing overhead 3861 mm2 -> depth 38.6 mm on a 100 mm edge -> D_REAR = 40 mm
cell 25 x 35 (brief)                            : width 99 mm, length 158.0 mm, area 157 cm2
cell 27.5 x 35 parts / 40 pitch (01_tuner_core) : width 99 mm, length 168.0 mm, area 167 cm2
cell 27.5 x 40                                  : width 109 mm, length 168.0 mm, area 183 cm2
pitch 25.0: branch lengths 24, 48, 88, 114 mm (each used twice); loss of the longest at 862 MHz at 0.50 dB/100 mm: 0.57 dB, spread 0.45 dB
pitch 27.5: branch lengths 25, 52, 95, 122 mm (each used twice); loss of the longest at 862 MHz at 0.50 dB/100 mm: 0.61 dB, spread 0.49 dB
spine: 2 x (4 x 0.14 + 3 x 1.5 + 2 x 1.0 edge fences) + 1.0 centre fence = 15.1 mm
board 100 x 160: with 5 mm rails on the long edges 110 x 160 mm; JLC PCBA limit 250 x 250 (panel) / 460 x 500 (single): ok; area 160 cm2 (large-size fee above 650 cm2)
board 100 x 180: with 5 mm rails on the long edges 110 x 180 mm; JLC PCBA limit 250 x 250 (panel) / 460 x 500 (single): ok; area 180 cm2 (large-size fee above 650 cm2)
board 100 x 220: with 5 mm rails on the long edges 110 x 220 mm; JLC PCBA limit 250 x 250 (panel) / 460 x 500 (single): ok; area 220 cm2 (large-size fee above 650 cm2)
M3: clearance hole 3.2 mm (ISO 273 fine series), pad 6.0 mm, keep-out 7.0 mm for a pan head / washer; hole centre 5.0 mm from both edges -> copper ring 2.0 mm from the edge

PCBA fees without parts and bare boards (USD); X-ray line = literal reading of the price table, UNVERIFIED
    5 boards Standard: fixed  206.77 + per-board  19.98 + X-ray  75.95 =  302.70  ( 60.54 per board)
    5 boards Economic: fixed  243.99 + per-board  17.46 + X-ray  75.95 =  337.40  ( 67.48 per board)
   10 boards Standard: fixed  206.77 + per-board  39.96 + X-ray 102.30 =  349.03  ( 34.90 per board)
   10 boards Economic: fixed  243.99 + per-board  34.91 + X-ray 102.30 =  381.20  ( 38.12 per board)
   30 boards Standard: fixed  214.98 + per-board 119.88 + X-ray 232.50 =  567.36  ( 18.91 per board)
   30 boards Economic: fixed  243.99 + per-board 104.74 + X-ray 232.50 =  581.23  ( 19.37 per board)
  feeder fee break-even: Standard 1.53 x all lines vs Economic 3.07 x extended lines -> equal when extended share = 50 %
  5 boards: 40 pcs each of RTL2832U and R860 on the boards; order 45 (+5 % or 5 pcs attrition, whichever is larger; own allowance)
  10 boards: 80 pcs each of RTL2832U and R860 on the boards; order 85 (+5 % or 5 pcs attrition, whichever is larger; own allowance)
  30 boards: 240 pcs each of RTL2832U and R860 on the boards; order 252 (+5 % or 5 pcs attrition, whichever is larger; own allowance)

exposed pads: solder available versus what open vias in the pad could wick away (worst case, barrel filled)
  RTL2832U QFN-48, 4 x 4 via array: land 4.3 x 4.3 mm, paste 60 % x 0.1 mm -> 0.55 mm3 solder metal; 16 open 0.2 mm vias could take up to 0.54 mm3 (97 % of it); per via 2.4 mohm, 48 K/W to L2 -> 16 vias 3.0 K/W
  RTL2832U QFN-48, 9 vias (count used with masked streets): land 4.3 x 4.3 mm, paste 60 % x 0.1 mm -> 0.55 mm3 solder metal; 9 open 0.2 mm vias could take up to 0.30 mm3 (55 % of it); per via 2.4 mohm, 48 K/W to L2 -> 9 vias 5.4 K/W
  R860 QFN-24, 3 x 3 via array: land 2.7 x 2.7 mm, paste 60 % x 0.1 mm -> 0.22 mm3 solder metal; 9 open 0.2 mm vias could take up to 0.30 mm3 (139 % of it); per via 2.4 mohm, 48 K/W to L2 -> 9 vias 5.4 K/W
  R860 QFN-24, 5 vias (count used with masked streets): land 2.7 x 2.7 mm, paste 60 % x 0.1 mm -> 0.22 mm3 solder metal; 5 open 0.2 mm vias could take up to 0.17 mm3 (77 % of it); per via 2.4 mohm, 48 K/W to L2 -> 5 vias 9.7 K/W
  USB2514B QFN-36, 3 x 3 via array: land 3.7 x 3.7 mm, paste 60 % x 0.1 mm -> 0.41 mm3 solder metal; 9 open 0.2 mm vias could take up to 0.30 mm3 (74 % of it); per via 2.4 mohm, 48 K/W to L2 -> 9 vias 5.4 K/W
  pitch 0.4 pad 0.2: mask expansion 0.000 mm -> web 0.200 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)
  pitch 0.4 pad 0.2: mask expansion 0.025 mm -> web 0.150 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)
  pitch 0.4 pad 0.2: mask expansion 0.050 mm -> web 0.100 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)
  pitch 0.5 pad 0.25: mask expansion 0.000 mm -> web 0.250 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)
  pitch 0.5 pad 0.25: mask expansion 0.025 mm -> web 0.200 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)
  pitch 0.5 pad 0.25: mask expansion 0.050 mm -> web 0.150 mm (JLC minimum 0.10 mm green, 0.13 mm black/white)

exposed-pad pattern with masked streets
  RTL2832U: land 4.3 mm, cross 0.6 mm -> 4 mask windows of 1.85 mm (74 % of the land); paste 1.65 mm squares = 59 % coverage; vias in the cross: 1 + 4 x 2 = 9 (arm length 1.85 mm); via pad 0.45 mm in a 0.6 mm street leaves 0.075 mm of mask each side
  USB2514B: land 3.7 mm, cross 0.6 mm -> 4 mask windows of 1.55 mm (70 % of the land); paste 1.35 mm squares = 53 % coverage; vias in the cross: 1 + 4 x 2 = 9 (arm length 1.55 mm); via pad 0.45 mm in a 0.6 mm street leaves 0.075 mm of mask each side
  R860: land 2.7 mm, cross 0.6 mm -> 4 mask windows of 1.05 mm (60 % of the land); paste 1.00 mm squares = 55 % coverage; vias in the cross: 1 + 4 x 1 = 5 (arm length 1.05 mm); via pad 0.45 mm in a 0.6 mm street leaves 0.075 mm of mask each side
```

## Appendix E - `pos2cpl.py`: KiCad position file to JLCPCB CPL

Tested on the position file of the test board; output header and value formats match JLCPCB's sample
CPL (`Designator,Mid X,Mid Y,Layer,Rotation`, `34.0000mm`, `Top`).

```python
#!/usr/bin/env python3
"""KiCad 9 position file (kicad-cli pcb export pos --format csv --units mm) -> JLCPCB CPL.
usage: pos2cpl.py in-pos.csv out-cpl.csv [rotations.csv]
rotations.csv (optional): lines 'regex_on_footprint_name,degrees_to_add[,dx_mm,dy_mm]'. The offsets
are in the part's own frame and are rotated with it. Keep this table in the repository and fill it
from the JLCPCB placement preview of the first order; do not trust a generic table."""
import csv, math, re, sys
src, dst = sys.argv[1], sys.argv[2]
rules = []
if len(sys.argv) > 3:
    for row in csv.reader(open(sys.argv[3])):
        if row and not row[0].startswith("#"):
            rules.append((re.compile(row[0]), float(row[1]), float(row[2]) if len(row) > 2 else 0.0, float(row[3]) if len(row) > 3 else 0.0))
with open(src, newline="") as f, open(dst, "w", newline="") as g:
    w = csv.writer(g)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in csv.DictReader(f):
        x, y, rot = float(r["PosX"]), float(r["PosY"]), float(r["Rot"])
        for rx, add, dx, dy in rules:
            if rx.search(r["Package"]):
                a = math.radians(rot)
                x += dx * math.cos(a) - dy * math.sin(a)
                y += dx * math.sin(a) + dy * math.cos(a)
                rot = (rot + add) % 360
                break
        w.writerow([r["Ref"], f"{x:.4f}mm", f"{y:.4f}mm", "Top" if r["Side"].lower().startswith("t") else "Bottom", f"{rot:.0f}"])
```

`rotations.csv` example (regular expression on the KiCad footprint name, degrees to add, optional
offset in mm in the part's own frame):

```
# pattern,add_degrees[,dx,dy]
^SOT-23,180
^QFN-,270
```

## Appendix F - catalogue queries behind this file (tools/jlc.py endpoint, 2026-12-01)

| C-number | Part | Library | Stock | USD (1+) | Role here |
|---|---|---|---|---|---|
| C5151452 | Realtek RTL2832U, QFN-48 | Extended | 0 | 0.0399 (placeholder); flagged "no longer manufactured" | demodulator, 8 per board |
| C52043392 | Rafael Micro R860, QFN24 | Extended | 0 | 0.0399 (placeholder); flagged orderable | tuner, 8 per board |
| C9900028231 | R820T2, "JLCPCB Assembly" | private placeholder | 0 | - | not orderable |
| C3174829 | Amphenol 531-40047-3 F connector | Extended, wave soldering | 1 950 | 2.8556 | J1 |
| C3096093 | CUI PJ-102AH DC jack | Extended, wave soldering | 1 213 | 1.0783 | J401 |
| C165948 | TYPE-C-31-M-12 USB-C | Extended, SMT | 379 897 | 0.1875 | J301 |
| C16251 | Microchip USB2514B-AEZC-TR | Extended, MSL 3 | 15 630 | 1.8135 | hubs (assembly-type check only) |
| C238199 | Moda-Innochips ICSRC6508SFR shield clip | Extended, SMT | 1 028 311 | 0.0217 | proposed, 56 per board |
| C5110240 | Harwin S0971-46R shield clip | Extended | 4 566 | 0.3201 | alternate |
| C7429170 | Laird BMI-S-205-F shield frame | Extended | 60 | 2.1401 | rejected (no cover, 60 pieces) |
| C5199800 | ronghe RH-5019 SMD loop test point | Extended | 84 699 | 0.0969 | ground test points, 4 per board |
| C5277086 | ronghe RH-5000 through-hole test point | Extended, wave soldering | 288 279 | 0.0803 | not used (through-hole) |
| C238131 | Keystone 5019 SMD test point | Extended | 12 957 | 0.4338 | alternate to RH-5019 |
