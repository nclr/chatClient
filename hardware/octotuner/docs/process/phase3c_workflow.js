export const meta = {
  name: 'octotuner-phase3c-pcb-layout',
  description: 'OctoTuner phase 3c: apply judge rulings B1-B10 (L301 pin swap, toolkit escape zones, bottom-row order), finish five block layouts in parallel, integrate the board, three independent reviews',
  phases: [
    { title: 'Amend', detail: 'B2 schematic pin swap + re-verification, then toolkit rulings B1/B3/B4, re-proved' },
    { title: 'Blocks', detail: 'cell, rf, usb root, usb leaves, power: finished and DRC-clean standalone' },
    { title: 'Integrate', detail: 'compose the board, planes, links, stitching, silkscreen, full DRC' },
    { title: 'Review', detail: 'RF/signal integrity, DFM/assembly, power/thermal' },
  ],
}

const ROOT = '/home/user/chatClient/hardware/octotuner'
const PRE = `You are a senior PCB layout engineer on the OctoTuner project (8 x RTL2832U + R860 DVB-T tuner board, 4-layer, for JLCPCB fabrication and assembly). FIRST read, in full: ${ROOT}/docs/PROJECT_BRIEF.md (ground rules: no personal data, no commits, no GitHub, no third-party binaries; PyPI is fine), ${ROOT}/docs/ARCHITECTURE.md (the judge's BINDING rulings; section 7 is the PCB floorplan decree, sections 6, 8 and 9 the circuit rulings, section 10 the rulings on the PCB toolkit, and section 11 - rulings B1-B10 - the NEWEST rulings, made after the first block layouts; where they differ from older text, section 11 wins) and ${ROOT}/design/pcb/README.md (the layout-as-code toolkit you must use). The DFM spec is ${ROOT}/docs/research/05_jlcpcb_dfm.md (stack-up and trace geometry in section 2, rules in 3, assembly placement rules in 4.6, exposed-pad policy in 3.6). Schematic: netlist ${ROOT}/kicad/out/octotuner.net, PDF ${ROOT}/kicad/out/octotuner_schematic.pdf, sheet sources ${ROOT}/design/sheets/*.py (their 'Place' fields and notes carry placement requirements), footprint reports ${ROOT}/docs/footprints/*.md, datasheets ${ROOT}/docs/datasheets/. The layout reports of the first round are in ${ROOT}/docs/layout/. KiCad 9.0.9 is installed. The whole layout is Python code that regenerates the board; nothing is drawn by hand and kicad-cli DRC with the project rule file is the arbiter. Do not commit or push.\n\n`
const FROZEN = `\nThe schematic is frozen (ruling S27): never regenerate it, never edit the schematic sources or the netlist. Do not edit the toolkit core under design/pcb/octopcb (other engineers are using it right now); work around limitations in your own files and report them.\n`

const BLOCK_RULES = `\n\nRULES FOR EVERY BLOCK:
- You own exactly the files named in your brief: your block module under ${ROOT}/design/pcb/blocks/ (plus helper modules with your block name as prefix), your standalone build under ${ROOT}/design/pcb/standalone/<block>/, and your report under ${ROOT}/docs/layout/. Never write ${ROOT}/kicad/octotuner.kicad_pcb. Never edit another block's files (importing another block's helper read-only is fine).
- Stay inside your zone(s) (copper, courtyards, silk), except at published PORTS. Publish PORTS exactly as the README prescribes, including every net of yours that the integrator must connect. Use floorplan.cell_port(k, name) for every cell port coordinate - never hand-computed numbers (the bottom-row transform changed with ruling B4).
- Placement: all parts on the top side; courtyards and the JLCPCB spacing rules of spec 05 section 4.6; decoupling capacitors at their pins in the order the schematic 'Place' fields state; polarised parts oriented consistently; 0402 parts on a 0.05 mm grid, in rows where possible; placement written relative to anchors (IC centres, pads).
- Routing: controlled-impedance nets only on L1 over unbroken L2 with the geometry of ruling M2 (RF75 0.14 mm, RF50 0.35 mm, USB90 0.28/0.20), no layer change (only exception: the B3 hub-to-hub twists), no stubs, 45-degree or arc corners, pours >= 0.40 mm from RF/USB tracks; critical nets (RF, USB, crystal, IF pair, switch nodes, feedback, exposed-pad vias) by hand-written waypoints; the rest with the toolkit router; every GND pin reaches L2 by the shortest via; power pins reach their plane or rail with vias sized for the current; exposed-pad vias exactly at the EP_VIAS positions (ruling S3).
- Silkscreen: reference designators of 0402/0603 passives on the fab layer only; silk shows references of ICs, connectors, crystals, inductors >= 0805, LEDs and test pads, pin-1 marks, polarity marks and short functional labels. No silk on pads.
- Acceptance: in your standalone build, kicad-cli DRC with the project rules reports 0 errors and 0 unconnected items for nets complete inside your block (list the nets that end at PORTS or planes), schematic parity clean for your parts, region check passes, toolkit stats PROBLEMS none. Render your block (composite, each copper layer, silk+fab) and LOOK at the images with the Read tool at a zoom where 0402 pads are clearly visible; fix what a senior reviewer would reject. If you run short of time, a smaller fully-clean result with an exact list of what is missing is worth more than a complete-looking board with violations.
- Your report: placement rationale, PORTS table, critical-net table (net, layer, width, length, vias), DRC result, what is left for the integrator, deviations from ARCHITECTURE sections 7 and 11 (with reason), and what a reviewer should look at.
Report real numbers from real runs.`

const REPORT = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'partial', 'blocked'] },
    summary: { type: 'string', description: '<= 250 words: what exists, DRC numbers, what was inspected visually' },
    files: { type: 'array', items: { type: 'string' } },
    drc: { type: 'string', description: 'exact DRC result of the last run: errors, warnings by type, unconnected, parity' },
    ports: { type: 'array', items: { type: 'string' }, description: 'published PORTS: net @ x,y layer direction' },
    left_for_integrator: { type: 'array', items: { type: 'string' } },
    deviations: { type: 'array', items: { type: 'string' } },
    unverified_or_open: { type: 'array', items: { type: 'string' } },
  },
  required: ['status', 'summary', 'files', 'drc', 'ports', 'left_for_integrator', 'deviations', 'unverified_or_open'],
}

phase('Amend')
const amend = await agent(PRE + `YOUR JOB (sequential, before any block engineer starts): apply rulings B2, B1, B3 and B4 of ARCHITECTURE section 11. You are the only engineer running now; for this task you may edit the schematic sources (B2 only) and the toolkit core under ${ROOT}/design/pcb/octopcb.

PART A - schematic amendment B2 (pin assignment only, nothing else). Read docs/layout/usb.md section 5 F2 and the usb_geo.pad_side / needs_twist analysis in ${ROOT}/design/pcb/blocks/usb_geo.py, and docs/footprints/usb.md for L301 (TDK ACM2012: winding A = 1-4, winding B = 2-3, pad 1 top-left, 4 top-right, 2 bottom-left, 3 bottom-right) and U304 (USBLC6-2SC6: I/O1 = 1/6, I/O2 = 3/4, pin 5 stays on ESD_VCLAMP, pin 2 GND). First PROVE from the pad geometry of J301, U304, L301 and U301 as placed in the current USB root layout that swapping L301's windings (D+ on 2 -> 3, D- on 1 -> 4) makes the path J301 -> U304 -> L301 -> U301 planar for both lines; if it does not, find the minimal combination with U304's symmetric channels that does. Then change design/sheets/usb.py (and its header text), regenerate the schematic with the project toolchain (design/octo: gen, erc, netlist, parity, bom, pdf - see its README), update design/tools/netlist_check.py for the new pins, and require: ERC 0/0, netlist_check all pass, parity PASS, BOM identical (same lines and quantities), PDF regenerated. Update docs/footprints/usb.md (the L301 pin table) to the new assignment. Never run schematic generation and PCB generation at the same time (S27): finish part A completely before part B.

PART B - toolkit. You maintain ${ROOT}/design/pcb/octopcb for this task.
1. B1 escape zones: the ESCAPE_<ref> rule areas become the courtyard of every IC with an RF75/RF50/USB90 pad grown by 1.0 mm (track cutting at the zone border adapts). Extend the four controlled-impedance clearance rules so that vias of other nets count like tracks outside the zones (GND exempt; keep the exemptions the rules already have). Add to the stats target: per IC and per other net, the length of that net's copper inside the zone that lies closer to an RF75/RF50/USB90 track than the class rule distance; build fails above 1.5 mm (report IC, net, length). Prove with planted faults: an other-net track 1.3 mm beyond a courtyard and 0.30 mm from a USB pair fires; an other-net via 0.30 mm from a USB track outside the zone fires; a GND via there does not; a pin escape inside the grown zone passes DRC and is counted by stats; 2.0 mm of waived length fails stats.
2. B3: stats whitelist for the hub-to-hub twist: on HUBA_P/N and HUBB_P/N exactly 2 vias per line and at most 4 mm of L4 track per line are allowed (report them); every other controlled-impedance net must still have 0 vias and 0 tracks off L1. Provide a toolkit primitive for the twist if one is reasonably general (the first USB engineer's usb_geo.twist_geometry is a working model; it avoided KiCad diff_pair_gap false hits by never letting two P/N L1 segments face each other at a non-pair gap), with an L3 GND island under the L4 pieces.
3. B4: floorplan.cell_transform for k = 5..8 becomes origin (400 - 40k, 92), rotation 180 (local (x, y) -> board (400 - 40k - x, 92 - y)); update cell_port, cell_instances, any zone or label helpers and the README; print the 32 cell port coordinates (RF_IN, USB_N, USB_P, PWR_EN for k = 1..8) in your report.
4. Regenerate the rule file and the board skeleton from the NEW netlist (python3 -m octopcb.build all: 961 footprints, 0 errors, 0 parity); re-run the demo proof, the negative test (old and new planted faults, all flagged), determinism. Update the README (authors read only the README) including the 'what DRC does NOT check for you' list.
Do not lay out any block. Report exact rule-file changes, the B2 proof and its verification numbers, and what block authors must know.`,
  { label: 'amend', phase: 'Amend', schema: {
    type: 'object',
    properties: {
      status: { type: 'string', enum: ['done', 'partial', 'blocked'] },
      summary: { type: 'string' },
      schematic_change: { type: 'string', description: 'exact pin changes, proof of planarity, ERC/netlist_check/parity/BOM results' },
      rule_changes: { type: 'array', items: { type: 'string' } },
      cell_ports: { type: 'array', items: { type: 'string' } },
      verification: { type: 'array', items: { type: 'string' } },
      authors_must_know: { type: 'array', items: { type: 'string' } },
    },
    required: ['status', 'summary', 'schematic_change', 'rule_changes', 'cell_ports', 'verification', 'authors_must_know'],
  } })
if (!amend || amend.status === 'blocked') {
  log('Amend step failed - stopping so the run can be resumed')
  return { stage: 'amend', amend }
}
const KNOW = `\n\nNOTES FROM THE AMEND ENGINEER (schematic pin swap B2 and toolkit rulings B1/B3/B4, finished just before you started):\nSchematic: ${amend.schematic_change}\n- ${(amend.authors_must_know || []).join('\n- ')}\nThe router is sound but weak: use it for decoupling, straps and short stubs inside a sensible placement with escape lanes; draw critical nets, wide rails and anything it fails on by waypoints. Work in small groups (place a group, route it, DRC it, look at it).`

phase('Blocks')
const BLOCKS = [
  { key: 'cell', prompt: `YOUR BLOCK: the TUNER CELL (ARCHITECTURE 7.2), laid out once for cell 1 in the 40 x 33 mm cell-local frame and replicated by the toolkit to all eight positions. Your files: ${ROOT}/design/pcb/blocks/cell.py, cell_*.py, standalone/cell/, docs/layout/cell.md.
CONTINUATION: a first engineer built this block (status partial; placement and replication accepted by the judge, ruling B8). Read docs/layout/cell.md and the code first and keep what is good. Tasks:
1. B1: connect U1102 pin 42 (+1V2_USB) using the grown escape zone, with C1140 (100 nF) moved next to pin 42; the stats waived-length check must pass.
2. B8: crystal guard of at least six GND vias within 3 mm of the crystal outline (C1113/C1114 may move up to 1 mm).
3. The rule file now counts other-net vias near RF75/USB90 tracks outside escape zones: fix every via that fires.
4. B4: the bottom-row transform changed. Rebuild the single cell, the pair (cells 1 + 5) and all eight; print the 32 port coordinates and compare them with floorplan.cell_port.
5. Original requirements still binding: RF path port -> C1 -> BAV99 -> C2 -> L1 -> R860 pin 24 short and straight, two ground vias at every shunt element; R860 per the R820T datasheet layout notes; crystal within 3 mm of pins 8/9; CLK_Out -> RTL2832U XI short and away from RF input and IF pair; IF pair tight and symmetric; RTL2832U USB pair from pads 40/41 to the port as USB90, skew < 0.15 mm, no via; 1.2 V switcher loop small and far from the R860 input and crystal; LDO U1104 with FB7, its capacitors and the 1 nF at EN near the USB edge; T9 ring with the two decreed gaps; L3 under the cell is VMID and not cut up.
Acceptance: single, pair and eight-cell builds with 0 errors, 0 unconnected except the allowed VMID plane join, parity 0, stats PROBLEMS none. Update docs/layout/cell.md.` + FROZEN },
  { key: 'rf', prompt: `YOUR BLOCK: RF FRONT END and RF SPINE (zones x 0-40 and x 40-200 / y 46-59). Your files: ${ROOT}/design/pcb/blocks/rf.py, rf_*.py, standalone/rf/, docs/layout/rf.md.
CONTINUATION: the block is accepted (ARCHITECTURE 11, rulings B6/B7). Read docs/layout/rf.md and the code first. Tasks:
1. B4: the bottom-row cells moved: RF_T5..RF_T8 now end at floorplan.cell_port(k, 'RF_IN') = (180, 59), (140, 59), (100, 59), (60, 59). Re-assign the branch nets and the star parts so that no branch crosses another and the branch geometry stays as it is (T5/T8 and T6/T7 are equal pairs); state every branch length again.
2. B7: place TP406 (+5V5_PRE), TP407 (+5V_RF) and TP421 (GND loop) per their 'Place' fields in the free room around x 24-39, y 78-96, reachable with a probe and labelled on silk.
3. The rule file now counts other-net vias near RF tracks and the escape zones are larger: rebuild, fix what fires, keep stats clean.
4. Re-run rf_check and the match script with the routed RF_LINK50 length and state the table (L9 stays 13 nH unless the numbers changed).
Acceptance as before: standalone DRC 0 errors, parity 0, region and net check PASS, stats PROBLEMS none. Update docs/layout/rf.md.` + FROZEN },
  { key: 'usb_root', prompt: `YOUR BLOCK: the USB ROOT (zone x 200-240, y 0-34, plus the corridor stub x 200-204, y 34-44 that already carries the HUBB trunk). Your files: ${ROOT}/design/pcb/blocks/usb.py and usb_geo.py (another engineer imports usb_geo read-only right now: do not rename or remove existing functions), standalone/usb/, docs/layout/usb.md. Do NOT lay out the leaf hubs (another engineer does them in blocks/usb_leaves.py at this moment).
CONTINUATION: the first engineer placed all 57 root parts (accepted, ruling B9) and left 11 DRC errors plus two twists. Read docs/layout/usb.md and the code first. Tasks:
1. B2: L301 is re-assigned (see the amend engineer's notes below). Redraw USB_CONN and USB_UP as plain L1 USB90 pairs with zero vias and skew < 0.15 mm; remove the L3 GND islands and L4 pieces of the old twists.
2. B1: escape U301 pins 5, 29 and 32 as ordinary tracks inside the grown zone: 0 DRC errors, stats waived-length check passing.
3. B9: root crystal X_OUT within 5 mm of its pin (at most 6.5 mm with a GND guard); redraw the long router-drawn LED lines short by hand.
4. Keep the published ports HUBA_P/N (201.76 / 202.24, 11.0), HUBB_P/N (200.69 / 200.21, 44.0) and +3V3 (204, 40) EXACTLY where they are - the leaves engineer continues from them right now. Publish LEAFA_EN and LEAFB_EN as ports at your zone border (the integrator joins them on L4 to the leaf engineer's ports). Keep the S11/S12/S13/S17 parts as placed unless a fix needs a move.
Acceptance: standalone DRC 0 errors, 0 unconnected for nets complete in the root, parity 0, region check PASS, stats PROBLEMS none. Update docs/layout/usb.md (root only).` + FROZEN },
  { key: 'usb_leaves', prompt: `YOUR BLOCK (new module): the USB LEAVES. Zones: strip A x 40-200 / y 0-13, strip B x 40-200 / y 92-105, corridor x 200-204 / y 44-105. Your files: ${ROOT}/design/pcb/blocks/usb_leaves.py and usb_leaves_*.py, standalone/usb_leaves/, docs/layout/usb_leaves.md. You may import ${ROOT}/design/pcb/blocks/usb_geo.py read-only (pad-side, twist helpers of the root engineer, who is editing the root zone in blocks/usb.py right now); copy into your own module whatever you need to change.
Parts (78): leaf hub A U302 with Y302, FB331, D331, C321, C330-C340, R331, R336-R339, R341-R345; leaf hub B U303 with Y303, FB351, D351, C322, C350-C360, R351, R356-R359, R361-R365; PWR_EN / stagger network C382-C384, C386-C388, R381-R388, R391-R398; S17 test pads TP381, TP384, TP385, TP388. Read docs/layout/usb.md sections 3 and 5 (F3-F5 analysis) and the rulings B1, B3, B4, B5 of ARCHITECTURE 11 first.
Routes you own: HUBA from the root's published port (201.76 / 202.24, 11.0) to U302's upstream pins; HUBB from (200.69 / 200.21, 44.0) down the corridor and along strip B to U303; each with exactly one B3 twist within 10 mm of the leaf hub; leaf A ports 1-4 -> T1-T4 and leaf B ports 1-4 -> T5-T8 (U5; with B4, T5 is the cell at x 160-200) to floorplan.cell_port(k, 'USB_N' / 'USB_P'); PWR_EN_1..8 from the stagger networks to floorplan.cell_port(k, 'PWR_EN'). Publish LEAFA_EN and LEAFB_EN input ports (at the leaf hubs' RESET_N side) for the integrator, and the +3V3 connections to the L3 +3V3 plane under your strips (bead inputs by vias; the integrator draws the plane).
Requirements: B5 - each leaf hub east of its middle mounting hole (120, 4.5) / (120, 100.5), 4.5 mm keep-out; only the two farthest pairs pass the hole on L1, their PWR_EN lines may pass on L4; state every leaf-pin to RTL-pin length (cell-internal part from docs/layout/cell.md): target <= 100 mm, hard limit 130 mm. All pairs USB90 on L1 over L2, no via except the B3 twists, >= 0.6 mm from other signals and from each other (state your number), never under a crystal or beside a switching node, intra-pair skew < 0.15 mm. Hub crystals within 5 mm of XTALIN/XTALOUT with load capacitors and GND guard; RBIAS at its pin; bead + bulk + six 100 nF at the pins; exposed-pad vias from EP_VIAS; strap resistors (10 k / 100 k of U3/U4/S14) physically at the hub pins; stagger capacitors and series resistors near the hub; PWR_EN tracks 0.20 mm on L1 (L4 where they must cross a pair or pass a hole); test pads reachable (>= 2 mm from taller parts), labelled on silk. Do leaf A first, completely clean, then leaf B (largely the same construction rotated).
Acceptance: standalone DRC 0 errors, 0 unconnected for nets complete in your block (the cell ports, root ports and plane joins are open ends), parity 0, region check PASS, stats PROBLEMS none.` + FROZEN },
  { key: 'power', prompt: `YOUR BLOCK: POWER (zone x 204-240, y 34-105; rulings P1-P6, S8, S15, S16, S23, B10). Your files: ${ROOT}/design/pcb/blocks/power.py, power_*.py, standalone/power/, docs/layout/power.md.
CONTINUATION: an earlier engineer on exactly this task was cut off part-way; blocks/power.py and power_geo.py exist but nothing in them is proved. Read them, keep what is correct and finish the job.
Contents: DC jack J401 on the right edge at about y = 78, input common-mode choke, fuse, reverse-protection P-FET, TVS, bulk electrolytic, BUCK1 LM61460 with inductor and 8 x 22 uF -> VMID, hub LDO TLV75733P -> +3V3, BUCK2 TPS62933F with inductor -> +5V5_PRE, power LED, fan header J402, the power test pads and ground loops. NOT yours: U403 (TLV76750) with FB402, C441, C442 and its output capacitors, and TP406/TP407/TP421 (the rf block has them); you publish the +5V5_PRE output as a port. Mounting holes and fiducials are placed by the integrator (keep 4.5 mm clear around (236, 101)).
Requirements: follow the layout guidelines and example layouts in the LM61460 and TPS62933 datasheets literally: input capacitors at VIN/PGND pins with the smallest hot loop (LM61460 symmetric VIN/PGND pairs - use both sides), SW node copper small, bootstrap part at the pins, feedback divider at the FB pin with the sense trace from the output capacitors away from inductor and SW, AGND/PGND per datasheet, thermal vias as the package allows; state the part-to-pin distances achieved. VMID carries up to 3.5 A: the L3 plane under your zone and under the cells is VMID; connect BUCK1's output bank to it with >= 8 vias of 0.60/0.30 after the capacitors, not at the inductor. Input path jack -> choke -> fuse -> FET -> BUCK1 as wide copper (>= 2.5 mm or pours; state widths). Publish ports: VMID plane tie, +3V3 at about (204, 40) towards the USB zones, +5V5_PRE at about (206, 103) on L4 towards the RF zone, GND everywhere. Switching nodes and inductors >= 10 mm from the USB corridor (x 200-204) and from the zone's left border; BUCK2 and its inductor farthest from the tuner cells; no switch-node copper on L4. Thermal copper on L1 for the P-FET tab and both bucks, stitched to L4. Silkscreen at the jack exactly '12 V DC (9-20 V), centre +' (P5) and at the fan header 'FAN = VIN (9-20 V)  1 = +  2 = -' (S16); test pads labelled with their net names. Through-hole parts with JLCPCB-compatible spacing to SMT parts (spec 05 section 4.4).
Standalone build: your zone with the L3 VMID plane and L2/L4 ground under it.` + FROZEN },
]
const blocks = await parallel(BLOCKS.map(b => () =>
  agent(PRE + b.prompt + BLOCK_RULES + KNOW, { label: `block:${b.key}`, phase: 'Blocks', schema: REPORT })
    .then(r => r ? { key: b.key, ...r } : null)))
const okBlocks = blocks.filter(Boolean)
if (okBlocks.length < BLOCKS.length) {
  log(`Blocks incomplete: ${okBlocks.length}/${BLOCKS.length} - stopping so the run can be resumed`)
  return { stage: 'blocks', amend, blocks: okBlocks }
}

phase('Integrate')
const integ = await agent(PRE + `YOUR JOB: integrate the whole board. Five block engineers have delivered block modules under ${ROOT}/design/pcb/blocks/ (cell, rf, usb = root, usb_leaves, power) with reports in ${ROOT}/docs/layout/. Their summaries:\n${JSON.stringify(okBlocks, null, 1)}\n\nYou now own everything under ${ROOT}/design/pcb/ (including the toolkit core and the block modules - fix what integration needs, keep the authors' intent, and record every change you make to a block) and ${ROOT}/kicad/octotuner.kicad_pcb. The schematic stays frozen (S27). Do this:
1. ${ROOT}/design/pcb/layout.py composes the board: outline 240 x 105 mm with 2 mm corners, the five block modules, the cell block instantiated 8 times per ARCHITECTURE 7.2 with the B4 transform, six M3 mounting holes and three fiducials at the decreed positions, every remaining part placed (nothing parked off-board).
2. Planes and pours: L2 solid GND over the whole board (only the S26 cut-out may open it); L3 split into GND / VMID / +3V3 regions along the zone borders of 7.1 with >= 0.5 mm split gaps, plus the B3 GND islands under the twists (state the check that no controlled-impedance track depends on L3); L4 GND pour; L1 GND pour between everything, >= 0.40 mm from RF/USB tracks. Stitching vias L1-L2-L4 on a grid of about 5 mm in open areas, <= 3 mm along board edges and zone borders, none where they violate anything.
3. Inter-block links from PORTS to PORTS: +5V5_PRE from the power port to the RF port (38, 100) on L4 (>= 0.5 mm; note the middle hole at (120, 100.5) leaves only y 92-96 at x = 120, shared with the leaves engineer's L4 PWR_EN lines - plan it), +3V3 from the hub LDO to the L3 +3V3 regions (strips, root, corridor - prove they are one connected piece with adequate copper), VMID plane to every cell (count vias per cell), LEAFA_EN / LEAFB_EN from the root ports to the leaf ports on L4, and every USB pair / PWR_EN / RF branch meeting its cell port exactly (zero offset, same width).
4. Board silkscreen: 'OctoTuner rev A', tuner numbers T1..T8 at each cell and LED (T5-T8 now run east to west in the bottom row), 'ANT 75R', 'USB', the jack and fan texts of P5/S16, test-pad net names, pin-1/orientation marks for every IC, the placeholder 'JLCJLCJLCJLC' on the bottom silk in an unobtrusive place; no personal names, no date beyond the revision letter.
5. Iterate fill -> DRC until the FULL board passes: 0 errors, 0 unconnected items, schematic parity clean; justify every remaining warning class. Run stats: RF/USB widths exactly as ruled; no controlled-impedance net off L1 except the B3 twists; B1 waived lengths; branch lengths, USB pair lengths (leaf pin to RTL pin) and skews tabulated; via count; minimum annular ring, track and clearance actually used.
6. Render the whole board and zoomed views of: RF front end, star node, one top-row and one bottom-row cell, each hub, both twists, the power zone, each connector. LOOK at them and fix what a senior reviewer would reject. Check the 8 cells are geometrically identical (compare track/via/pad sets after the inverse transform).
7. Write ${ROOT}/docs/layout/BOARD.md: layer usage, plane map, the tables from step 5, DRC result, every deviation from ARCHITECTURE sections 7 and 11, open items for review.
Report real results.`,
  { label: 'integrator', phase: 'Integrate', schema: REPORT })
if (!integ) {
  log('Integration did not finish - stopping so the run can be resumed')
  return { stage: 'integrate', amend, blocks: okBlocks }
}

phase('Review')
const FINDINGS = {
  type: 'object',
  properties: {
    verdict_summary: { type: 'string' },
    findings: { type: 'array', items: { type: 'object', properties: {
      severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
      where: { type: 'string', description: 'references / nets / board coordinates' },
      problem: { type: 'string' },
      evidence: { type: 'string', description: 'measured on the board file or seen in a render you made' },
      fix: { type: 'string' },
    }, required: ['severity', 'where', 'problem', 'evidence', 'fix'] } },
    checked_ok: { type: 'array', items: { type: 'string' } },
    not_checked: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict_summary', 'findings', 'checked_ok', 'not_checked'],
}
const REV_COMMON = `\n\nYou are an independent reviewer: read-only on the design (write scripts, renders and notes only in your scratch directory). Work from the board file ${ROOT}/kicad/octotuner.kicad_pcb itself with your own pcbnew scripts and your own renders (kicad-cli pcb export / render, zoomed crops you LOOK at with the Read tool) - not from the engineers' reports, which are attached only so you know what was claimed:\n${JSON.stringify({ integrator: integ }, null, 1)}\n\nRe-run kicad-cli pcb drc --schematic-parity --severity-all yourself first and report the numbers. A finding needs evidence measured on the board. Severity: blocker = board would not work or cannot be built; major = likely respin or clear performance/yield loss; minor = improvement. Do not pad the list: unverifiable worries go under not_checked.`
const REVIEWS = [
  { key: 'rf_si', prompt: `REVIEW SCOPE: RF and signal integrity. Check by measurement: every RF75/RF50/USB90 track segment's width and (for pairs) gap against ruling M2; continuity of the L2 reference under every controlled-impedance track (no opening other than the S26 cut-out); layer changes (only the B3 twists may have them: check their construction, via symmetry, L4 length, the L3 GND island under them); the B1 escape zones (list every waived proximity with its length); ground-pour clearance to RF tracks; via fences and shunt-part ground vias; the antenna cut-out against docs/footprints/rf.md; LNA input/output isolation; star node size and symmetry; the eight branch lengths and bends; the tuner input path in the cell; crystal placement and guard, what runs beneath on L3/L4; IF pair symmetry; the 1.2 V switcher loop and its distance to the R860 input and crystal; hub crystals; USB pair lengths (leaf pin to RTL pin), skew, spacing to aggressors (buck switch nodes, crystals, PWR_EN lines), what crosses the pairs on L4; L3 split positions relative to L1 tracks; return-path vias; stitching density; the shield ring gaps; coupling of the +5V5_PRE link. Estimate with stated formulas where measurement is impossible.` },
  { key: 'dfm_assembly', prompt: `REVIEW SCOPE: manufacturability and assembly at JLCPCB. Check by measurement: the full DRC against the project rule file and independently against the JLCPCB limits in spec 05 section 1 (track/space, via drill and annular ring, hole-to-hole, copper-to-edge, mask web between 0.4 mm-pitch pads, silk width/height and silk over pads/holes); courtyard overlaps and part-to-part spacing per spec 05 section 4.6 (0402 neighbours, tall parts next to small ones, parts near connectors and mounting holes, parts under the F connector / jack overhang); through-hole parts and their clearance; exposed-pad via pattern versus footprint EP_VIAS on every QFN/WSON (count and position); paste layers of the masked-street footprints; fiducials (3, clearances) and mounting holes (position, keep-out); board outline, corner radius, connector overhang; polarity/pin-1 marks for every polarised part and IC; reference-designator policy; every part on the board is in the BOM or DNP list and vice versa (kicad/out/octotuner_bom.csv and _dnp.csv - note the B2 pin swap changed no part); DNP parts have pads but are excluded from placement; list every polarised part with footprint rotation and pin-1 location for the later CPL rotation check; test-pad accessibility; anything that would make JLCPCB's DFM check reject the Gerbers.` },
  { key: 'power_thermal', prompt: `REVIEW SCOPE: power integrity and thermal. Check by measurement: the input path copper widths and via counts from the jack through fuse and FET to BUCK1 against 3.5 A at 9 V worst case (IPC-2221/2152 estimate, state formula); BUCK1 and BUCK2 layouts against the datasheet layout guidelines (input-capacitor loop, SW copper, bootstrap, feedback routing and sense point, grounding, thermal vias) with distances measured; the VMID path: output capacitors -> vias -> L3 plane -> each cell's bead (via count, plane neck widths at the narrowest points including around the USB corridor and via anti-pads; estimate the DC drop to the farthest cell at 330 mA per cell and 3 A total); the +3V3 L3 regions (both strips really fed? neck widths, drop at 430 mA); the +5V5_PRE link width/length/drop at 150 mA and what it couples to; each cell LDO's exposed-pad vias and copper; decoupling capacitor placement at every IC supply pin (distance pin-to-capacitor-to-via, list the worst ten); ground return of the switchers versus the RF ground; thermal estimate per zone from docs/research/04_power.md and the copper available (anything contradicting the 35 C free-air statement of P6?); creepage of the 20 V input nets to low-voltage nets; fuse and TVS placement relative to the jack; test pads on every rail.` },
]
const reviews = await parallel(REVIEWS.map(r => () =>
  agent(PRE + r.prompt + REV_COMMON, { label: `review:${r.key}`, phase: 'Review', schema: FINDINGS })
    .then(x => x ? { key: r.key, ...x } : null)))

return { stage: 'reviewed', amend, blocks: okBlocks, integ, reviews: reviews.filter(Boolean) }
