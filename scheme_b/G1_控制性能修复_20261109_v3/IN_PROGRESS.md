## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run
- Origin Date: 2026-11-09
- Verification Status: ANALYZED
- Version Label: G1_handoff_v3

## Final state — completed

The declared G1 primary finite-model validation is complete: `G1_PRIMARY_FINITE_MODEL_GATE_PASS`. Read `G1_CURRENT_STATUS.json`, `00_从这里开始.md` and `reports/G1控制性能修复与独立验收报告.md` first. No declared validation task remains pending.

V80 paired160 trajectories passed all original/additional sample performance gates with3120independent raw checks; heavy ratio-of-means peak reduction5.966036506689432%, completion80/80, original outer runtime pass. Frozen source/calibration/evaluator checks verified577distinct files plus157starting model sources. All declared completed MATLAB/Python success stages exited0.

S16 non-inferiority passed but heavy peak reduction2.93810213086165% misses5%; extra serial ten-PI1ms target failed(max1.2975ms). New-policy frozen held-node margin missed7/18960node rows; baseline missed9/18960. All misses, feature range exits and unavailable features retained. No hard actual-branch safety, hardware WCET or G2/G3 physical acceptance claim.

Final source/evidence-index ZIP and local raw inventory are produced by tools/package_evidence.py. Full MATs remain in results. This historical file is retained for lineage; do not follow the old pending steps below as a new instruction.

## Historical status before final completion

At the start of this run G1 was pending fresh independent V001–V080 validation. User authorized repair under the same frozen M_f model, resources and original raw task.

- Selected policy: blade_handoff, src/+g1switch and native handoff binaries.
- Observed development: 56 tasks, comprising 32 original development and 24 observed v2 calibration tasks. All original/additional development performance gates pass; heavy ratio-of-means peak reduction 5.899697198%. These are not fresh independent validation.
- Fresh calibration K001–K024 uses base3382200, disjoint from all old development/calibration and unseen V/S seeds. Calibration does not tune gains.
- Algorithm/model/native hashes frozen in evidence/algorithm_frozen.json, with a disclosed producer-only amendment evidence/algorithm_frozen_producerfix01.json. The original is preserved.
- First calibration launch failed before the first trajectory: heterogeneous registry JSON decoded as cells. Failed process exit -1073741819 and XML/add-on shutdown access violation are retained. The amended producer supports heterogeneous rows; selected controller/model/gains/gates unchanged.
- Corrected calibration_retry01 and calibration_post both exited naturally with OS exit0. K24 comprises48 paired trajectories,2276 held windows and11380node rows. Independent raw calibration passed936checks; independent held-window readback passed45712checks. All original/additional calibration performance gates pass. Numerical floors frozen at1e-6Nms and100us.
- Final acceptance freeze: evidence/acceptance_frozen.json, UTC2026-11-08T18:49:09.127892. Policy/context/node residual envelopes and all evaluator/task/source hashes fixed before V80. Domain reporting separates confirmed range exits from unavailable features; baseline fast-observer features are genuinely absent, not zero.
- Active long-session runs: validation (160 trajectories then held windows) and stress (32 trajectories). Monitor evidence/validation_progress.json, validation_windows_progress.json, stress_progress.json and actual *_process.json receipts. Do not relaunch/overwrite a running or completed stage.
- Original outer-controller latency scope passed: p99 0.0245ms, max0.7828ms, 10000 measured updates after6000 warmup. Additional serial stack (all ten local PI updates) max1.2975ms fails the extra1ms target; preserve this open limit. No hardware WCET claim.
- Current terminal-PD negative experiment is rejected; preserve terminal_counterexample and terminal_full results. Original G0 certificate remains untouched. G2/G3 physical geometry/material/thermal/rating acceptance is outside G1.

## Historical execution workflow (finished)

V80 and S16 are executing under the frozen source. After stress exit0 run tools/independent_validation.py stress blade_handoff16 config/frozen_numerical_tolerances.json via run_python_script Tag stress_independent. Once all160 V trajectories commit and validation_progress is NUMERICAL_COMPLETE_NATURAL_EXIT_PENDING, the raw validation audit can run in parallel with offline window audit (Tag validation_independent). Require validation's natural OS exit0 before final acceptance.

After validation exit0 run tools/validation_post_entry.m via run_matlab_script Tag validation_post (domain features), independent held artifact readback Tag validation_held_readback, apply frozen empirical margins Tag validation_empirical, descriptive task bootstrap Tag validation_statistics. Current Python runner .venv is in the previous broad-repair directory; see tools/run_python_script.ps1.

Then tools/build_final_report.py requires all listed actual process exits0 and exact frozen hashes, computes primary/stress/extra-runtime statuses, writes G1_CURRENT_STATUS.json and reports/G1控制性能修复与独立验收报告.md. Update this handoff to finished. tools/package_evidence.py verifies all local raw DONE hashes and original G0 accepted hashes, creates a compact source/CSV/log/hash-index ZIP. Full MATs stay in local results, avoiding multi-GB duplication.

Do not adjust a controller or calibration after viewing V outcomes; a counterexample is retained as a failed gate and needs a new version/cohort. Empirical held-node coverage is not a deterministic safety proof.
