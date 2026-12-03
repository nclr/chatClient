export const meta = {
  name: 'octotuner-phase3d-layout-fixes',
  description: 'OctoTuner phase 3d: close the 21 layout review findings per rulings V1-V19 (test-pad amendment and new stats checks, four block fix rounds in parallel, integration, independent verification)',
  phases: [
    { title: 'Amend', detail: 'V10 test-pad amendment, new stats checks V1-V4/V11, baseline fix list' },
    { title: 'Fix', detail: 'cell, rf, usb, power fix rounds in parallel' },
    { title: 'Integrate', detail: 'board-level fixes, full DRC/stats clean, BOARD.md' },
    { title: 'Verify', detail: 'independent check that every finding is closed' },
  ],
}

const ROOT = '/home/user/chatClient/hardware/octotuner'
const PRE = `You are a senior PCB layout engineer on the OctoTuner project (8 x RTL2832U + R860 DVB-T tuner board, 4-layer, JLCPCB fabrication and assembly). FIRST read: ${ROOT}/docs/PROJECT_BRIEF.md (ground rules: no personal data, no commits, no GitHub, no third-party binaries; PyPI is fine), ${ROOT}/docs/ARCHITECTURE.md (the judge's BINDING rulings; section 12 - rulings V1-V19 on the layout reviews - is the NEWEST and wins over older text; sections 7, 10 and 11 govern the layout), ${ROOT}/design/pcb/README.md (the layout-as-code toolkit), ${ROOT}/docs/layout/REVIEWS_phase3c.md (the 21 review findings with coordinates and measurements) and ${ROOT}/docs/layout/BOARD.md (how the board is integrated). DFM spec: ${ROOT}/docs/research/05_jlcpcb_dfm.md. Block reports: ${ROOT}/docs/layout/{cell,rf,usb,usb_leaves,power}.md. Netlist ${ROOT}/kicad/out/octotuner.net, sheet sources ${ROOT}/design/sheets/*.py, datasheets ${ROOT}/docs/datasheets/. KiCad 9.0.9 is installed. The layout is Python code that regenerates the board; kicad-cli DRC with the project rule file plus the toolkit stats target are the arbiters. Do not commit or push.\n\n`
const FROZEN = `\nThe schematic is frozen (S27): never regenerate it or edit the sheet sources or netlist. Do not edit the toolkit core under design/pcb/octopcb (other engineers use it right now); work around limitations in your own files and report them.\n`
const BLOCK_RULES = `\n\nRULES: You own only the files named in your brief, plus your standalone build directory and your report. Never write ${ROOT}/kicad/octotuner.kicad_pcb and never edit another block's files. Keep everything that the reviews found in order; change only what a ruling asks, and keep the published PORTS unchanged unless a ruling forces a move (then say so exactly). Acceptance in your standalone build: kicad-cli DRC 0 errors, 0 unconnected for nets complete inside the block, parity 0, region check PASS, toolkit stats PROBLEMS none including the new checks. Render the changed areas and LOOK at them (Read tool, zoom where 0402 pads are visible). Update your block report with a short 'Phase 3d fixes' section: each ruling / finding id, what changed, the measured result. Report real numbers from real runs.`

const REPORT = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'partial', 'blocked'] },
    summary: { type: 'string', description: '<= 250 words' },
    closed: { type: 'array', items: { type: 'string' }, description: 'ruling or finding id: what changed, measured result' },
    not_closed: { type: 'array', items: { type: 'string' }, description: 'ruling or finding id: why, and what would close it' },
    drc: { type: 'string' },
    ports_changed: { type: 'array', items: { type: 'string' } },
    left_for_integrator: { type: 'array', items: { type: 'string' } },
  },
  required: ['status', 'summary', 'closed', 'not_closed', 'drc', 'ports_changed', 'left_for_integrator'],
}

phase('Amend')
const amend = await agent(PRE + `YOUR JOB (sequential, before the block engineers start). You may edit the schematic sources for PART A only and the toolkit core under ${ROOT}/design/pcb/octopcb for PART B. Never run schematic generation and PCB generation at the same time (S27): finish PART A completely first.

PART A - ruling V10 schematic amendment (test pads only). Add, in the same style and with the same footprint as the S17 test pads (bare pads, no BOM line, no paste): one test pad on the cell LDO output net (+3V3_T1 in the tuner sheet, so all eight cells get one; 'Place' field: at U1x04 output capacitor) and two GND test pads on the power sheet ('Place' fields: about (219, 62) and about (215, 40), near TP403/TP405/TP409 and between TP402/TP404). Regenerate with the project toolchain (design/octo: gen, erc, netlist, parity, fpcheck, bom, pdf), update design/tools/netlist_check.py with checks for the new pads, and require: ERC 0/0, netlist_check all pass, parity PASS, BOM and DNP list byte-identical, PDF regenerated. State the new references.

PART B - toolkit checks (stats target; each fails the build and names the item):
1. V1: every part's lands and body (courtyard is fine as the body proxy - state which you use) >= 3.0 mm from the long edges y = 0 and y = 105.
2. V2: the outer line of every USB90 pair >= 1.0 mm from the edge of the L2 GND fill (measure on the filled board; report the minimum per pair).
3. V3: except EP_VIAS vias inside exposed pads, every via's copper keeps >= 0.10 mm of solder mask to the mask opening of any SMD land (any net).
4. V4: every via on HUBA_P/N and HUBB_P/N has a GND via whose centre is within 1.0 mm (and >= 0.60 mm away); each twist's L3 GND island has >= 4 GND vias; the L4 GND fill touches all sides of every L4 twist piece (no other-net copper encircling a twist on L4).
5. V11: footprint silkscreen strokes narrower than 0.15 mm are widened to 0.15 mm by the toolkit when the board is generated (state the mechanism and its effect on DRC warnings), and stats checks that no silk stroke is below 0.15 mm.
Prove each new check with a planted fault that fires and a clean case that passes (on a copy). Re-run the demo proof and determinism. Then build the FULL board as it stands (layout.py with all blocks; the new test pads will be unplaced - that is expected) and write ${ROOT}/docs/layout/FIXLIST_phase3d.md: every failure of the new checks and every open review finding, grouped by owning block (cell, rf, usb = root and leaves, power, integrator), with references and coordinates. Update the README for the new checks.`,
  { label: 'amend', phase: 'Amend', schema: {
    type: 'object',
    properties: {
      status: { type: 'string', enum: ['done', 'partial', 'blocked'] },
      summary: { type: 'string' },
      schematic_change: { type: 'string' },
      new_checks: { type: 'array', items: { type: 'string' } },
      baseline_failures: { type: 'array', items: { type: 'string' }, description: 'per block: check, count, examples' },
      authors_must_know: { type: 'array', items: { type: 'string' } },
    },
    required: ['status', 'summary', 'schematic_change', 'new_checks', 'baseline_failures', 'authors_must_know'],
  } })
if (!amend || amend.status === 'blocked') {
  log('Amend step failed - stopping so the run can be resumed')
  return { stage: 'amend', amend }
}
const KNOW = `\n\nNOTES FROM THE AMEND ENGINEER (finished just before you started):\nSchematic: ${amend.schematic_change}\nNew checks: ${(amend.new_checks || []).join(' | ')}\nBaseline failures: ${(amend.baseline_failures || []).join(' | ')}\n- ${(amend.authors_must_know || []).join('\n- ')}\nThe fix list per block is ${ROOT}/docs/layout/FIXLIST_phase3d.md.`

phase('Fix')
const FIXES = [
  { key: 'cell', prompt: `YOUR BLOCK: the TUNER CELL (files ${ROOT}/design/pcb/blocks/cell.py, cell_*.py, standalone/cell/, docs/layout/cell.md; laid out once, replicated eight times). Close: V7 (the missing ring via at cell-local (14.0, 0.25), silk references off the ring), V9 (C1x43/C1x45/C1x46 >= 1.0 mm from the LDO body), V10 (place the new +3V3_T1 test pad at the LDO output capacitor, labelled on silk, >= 0.8 mm from bodies), V13 (C1105/C1106 at R860 pins 2/11 and C1128/C1135 at RTL2832U pins 43/44/47 moved to the pin side of their fan-out, <= 1.5 mm pad edge to pad edge, each with its own GND via), V15 (two more GND vias at the LDO exposed pad), plus anything the new checks or FIXLIST list for the cell. Rebuild single, pair and eight-cell builds; all clean; 32 ports unchanged.` },
  { key: 'rf', prompt: `YOUR BLOCK: RF FRONT END and SPINE (files ${ROOT}/design/pcb/blocks/rf.py, rf_*.py, standalone/rf/, docs/layout/rf.md; you may also edit the match model ${ROOT}/design/standalone/rf/tools/antenna_match.py). Close: V5 (GND vias so that no gap along the S26 cut-out outline exceeds 2.5 mm, in particular either side of the LNA_IN exit near (14.85, 60.9) and in the (11.0, 62.38)-(9.43, 63.10) gap, keeping the LNA_IN 0.6 mm rule), V6 (add the star-island copper capacitance, computed from the island polygon and the stack-up, to the match model; re-run it with the routed RF_LINK50 length and state the return-loss table and the tolerance run), plus anything the new checks or FIXLIST list for the rf block.` },
  { key: 'usb', prompt: `YOUR BLOCK: USB, root and leaves (files ${ROOT}/design/pcb/blocks/usb.py, usb_geo.py, usb_leaves*.py, usb_check.py, standalone/usb/ and standalone/usb_leaves/, docs/layout/usb.md and usb_leaves.md). Close: V1 (every part >= 3.0 mm from y = 0 and y = 105: the leaf strap and decoupling rows ROW_Y / STRAP_Y / STRAP_YB and their mirrors, R320/R321, D310/D311 and anything else the check lists; the hubs may move towards the cells if the strips need it, keeping every rule of B1-B5), V2 (HUBA and HUBB lanes: outer line >= 1.0 mm from the L2 fill edge, L1 GND strip stitched at <= 3 mm pitch between pair and edge where it fits), V3 (C335/C355 pad-1 vias, U302/U303 pin-5 vias, Y302/Y303 GND vias: >= 0.10 mm mask web), V4 (a GND via within 1.0 mm of every twist via, >= 4 GND vias per twist island, nothing of yours encircling a twist on L4), V8 (spread T1/T2 and T7/T8 to a 0.9 mm edge gap where V1/V2 leave room), V13 (C316 at root pin 36, C336/C356 at leaf pin 5 if room), plus anything the new checks or FIXLIST list for usb. Keep pair lengths <= 100 mm leaf pin to RTL pin, skew < 0.15 mm, the B3 twists within 10 mm of the leaf hub. State the new lengths, gaps and edge distances per pair.` },
  { key: 'power', prompt: `YOUR BLOCK: POWER (files ${ROOT}/design/pcb/blocks/power.py, power_*.py, standalone/power/, docs/layout/power.md). CONTINUATION: an earlier engineer on exactly this fix round was cut off part-way; their unproved edits to blocks/power.py are in git (see 'git -C ${ROOT} diff 161d6c0 -- design/pcb/blocks/power.py'). Start there, keep what is correct and finish. Also close V23 (ARCHITECTURE section 12 addendum): pull the VIN_RP L1 pour back to x >= 204.85 for y <= 48.5 so LEAFB_EN keeps >= 1.5 mm. Close: V14 (FB401.2 copper extended with >= 4 vias of 0.60/0.30 into the L4 strap; BUCK1: C411/C412 turned so their GND terminals face PGND, one more GND via per PGND side within 1.5 mm, CBOOT C415 next to pins 13/14 with the SW connection under the device per the LM61460 datasheet; BUCK2: C432 directly across pins 3/4, VIN copper >= 1.0 mm wide, two GND vias at pin 4 / C432.2, C431 turned with its GND pad towards pin 4), V3 (FB401, C431, FB403 vias: >= 0.10 mm mask web), V9 (U404 / U401 neighbours to 1.0 mm where it costs < 0.5 mm of decoupling, else >= 0.65 mm), V10 (place the two new GND test pads; TP410 and TP412 >= 2.0 mm from C404 / J402 and the inductors; others >= 0.8 mm from bodies), V1 (C424, C429 and anything else within 3.0 mm of y = 105), plus anything the new checks or FIXLIST list for power. State the new loop distances.` },
]
const fixes = await parallel(FIXES.map(f => () =>
  agent(PRE + f.prompt + FROZEN + BLOCK_RULES + KNOW, { label: `fix:${f.key}`, phase: 'Fix', schema: REPORT })
    .then(r => r ? { key: f.key, ...r } : null)))
const okFixes = fixes.filter(Boolean)
if (okFixes.length < FIXES.length) {
  log(`Fixes incomplete: ${okFixes.length}/${FIXES.length} - stopping so the run can be resumed`)
  return { stage: 'fix', amend, fixes: okFixes }
}

phase('Integrate')
const integ = await agent(PRE + `YOUR JOB: integrate the fixed blocks and close the board-level rulings. The block engineers' reports:\n${JSON.stringify(okFixes, null, 1)}\n\nYou own everything under ${ROOT}/design/pcb/ (toolkit core and block modules included - record every change you make to a block) and ${ROOT}/kicad/octotuner.kicad_pcb. The schematic stays frozen. Do this:
1. Rebuild the full board with layout.py; every part placed, including the V10 test pads.
2. Close: V16 (+5V5_PRE on L4 widened to >= 1.0 mm wherever the route allows; state width/length/drop at 150 mA), V17 (LEAFB_EN >= 1.5 mm from VIN_RP / VIN_FUSED copper), V4 at board level (no net encircles a twist on L4; the L4 GND fill touches all sides of each L4 twist piece), V15 board part (in cells 2, 3, 5, 6 pull the VMID tie / PWR_EN copper back about 0.5 mm so the LDO GND island opens; state the L1 GND area per cell LDO), V19 (stitching gaps <= 5 mm except where connector footprints forbid; list the remaining ones), plus every 'left_for_integrator' item above and anything in docs/layout/FIXLIST_phase3d.md owned by the integrator.
3. Iterate fill -> DRC -> stats until the FULL board passes: 0 errors, 0 unconnected, parity 0, stats PROBLEMS none with all checks (V1-V4, V11 included). Justify every remaining warning class.
4. Render the whole board and zooms of every changed area; LOOK at them and fix what a senior reviewer would reject. Check the eight cells are still geometrically identical apart from board-level vias.
5. Update ${ROOT}/docs/layout/BOARD.md (tables, DRC, deviations) with a 'Phase 3d' section mapping every V-ruling and every review finding id to its status.
Report real results.`,
  { label: 'integrator', phase: 'Integrate', schema: REPORT })
if (!integ) {
  log('Integration did not finish - stopping so the run can be resumed')
  return { stage: 'integrate', amend, fixes: okFixes }
}

phase('Verify')
const verify = await agent(PRE + `YOUR JOB: independent verification, read-only on the design (scripts, renders and notes only in your scratch directory). Work from ${ROOT}/kicad/octotuner.kicad_pcb with your own pcbnew scripts and renders, not from the engineers' claims (attached only so you know what was claimed):\n${JSON.stringify({ integrator: integ }, null, 1)}\n\nFirst run kicad-cli pcb drc --schematic-parity --severity-all and report the numbers, and the toolkit stats target. Then, for EVERY finding in docs/layout/REVIEWS_phase3c.md (rf_si-1..6, dfm_assembly-1..6, power_thermal-1..9) and every ruling V1-V19 of ARCHITECTURE section 12, measure whether it is closed as ruled, accepted as ruled, or still open, with the measured numbers. Then look for anything the fix round broke: regressions in controlled-impedance geometry, L2 continuity, pour clearances, port alignment, cell identity, part spacing, and new DRC warning classes. Severity: blocker = board would not work or cannot be built; major = likely respin or clear yield/performance loss; minor = improvement. Put every finding id and ruling into checked_ok (closed/accepted, with numbers) or findings (still open or regressed).`,
  { label: 'verifier', phase: 'Verify', schema: {
    type: 'object',
    properties: {
      verdict_summary: { type: 'string' },
      findings: { type: 'array', items: { type: 'object', properties: {
        severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
        where: { type: 'string' }, problem: { type: 'string' }, evidence: { type: 'string' }, fix: { type: 'string' },
      }, required: ['severity', 'where', 'problem', 'evidence', 'fix'] } },
      checked_ok: { type: 'array', items: { type: 'string' } },
      not_checked: { type: 'array', items: { type: 'string' } },
    },
    required: ['verdict_summary', 'findings', 'checked_ok', 'not_checked'],
  } })

return { stage: 'verified', amend, fixes: okFixes, integ, verify }
