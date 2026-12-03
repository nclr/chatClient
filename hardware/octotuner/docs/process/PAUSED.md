# Process status

## Done
- Phase 3c: all blocks laid out and integrated; full board DRC 0 errors / 0 unconnected /
  parity 0. Three layout reviews: no blocker, 2 majors (DFM), 19 minors
  (docs/layout/REVIEWS_phase3c.md). Rulings V1-V19: docs/ARCHITECTURE.md section 12.

## Running / next
- Phase 3d (layout fixes): docs/process/phase3d_workflow.js - amend (V10 test pads, new stats
  checks), four block fix rounds in parallel, integration, independent verification.
  Same session: resume with Workflow(scriptPath, resumeFromRunId 'wf_0b0546cd-1c6').
  Fresh session: re-run the script; finished steps are visible in git (each block report has a
  'Phase 3d fixes' section when done), so drop the finished agents from the script first.
- Phase 4: fabrication outputs (Gerbers, drill, BOM, CPL with rotation check, stencil without
  DNP pads, order notes: impedance control, mouse-bite rails on the long edges), user docs
  (README, bring-up checklist with every first-article gate, Linux/udev/tvheadend guide).
