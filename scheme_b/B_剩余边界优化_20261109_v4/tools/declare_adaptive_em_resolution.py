"""Declare deterministic resolution choice before inspecting quarter-step output.

This changes the compute plan, never the frozen2%/5%/5% acceptance thresholds.
"""
from pathlib import Path
import json,datetime,hashlib
root=Path(__file__).resolve().parents[1];output=root/'config/adaptive_em_resolution_choice.json';assert not output.exists()
quarter=root/'em/verified_refinement_partial_v7.json'
plan=dict(status='DECLARED_BEFORE_READING_QUARTER_STEP_RESULTS',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    quarter_output_file_already_exists=quarter.exists(),quarter_output_content_read_by_this_declaration=False,
    thresholds=dict(average_torque_relative=.02,each_mean_loss_relative=.05,geometric_active_R_relative=.05,periodicity_each_metric=.01),
    unchanged=True,method='BackwardEuler, identical physical geometry/materials/current80A/200rpm/nonlinearresidual and original full final0.1s window after2cycle periodicity check',
    rule='Compare completed B7dt0.25ms against completed B6dt0.5ms on the SAME3mm/.33mm/band600mesh. If torque and EACH core/PM/copper loss satisfy original thresholds AND actual-current/R/periodicity checks pass, use0.25ms for the matched fine spatial point. Otherwise retain the predeclared0.25/0.125ms pair and existing0.125ms long fine point.',
    accepted_half_ms_source='em/verified_loaded_receipt_v6.json',quarter_source='em/verified_refinement_partial_v7.json',
    if_quarter_passes='Preserve all results; explicitly cancel the unused0.125ms temporal/fine attempts via vendor clean stop on owned projects only; launch NEW0.25ms fine2mm/.2mm/band1200point. No cancelled or partial point is calledpassed.',
    if_quarter_fails='Continue0.125ms temporal and matched0.125ms fine. Stop only a future duplicate fine computation once the separately planned finejob is healthy.',
    cannot_claim_spatial_gate_from_mismatched_timestep=True,original_1ms_to_half_ms_PM_failure_retained=True,
    shorter_1p5cycle_window_rejected_based_on19p95percent_residual=True,parallel4core_strict_diagnostic_failed_and_not_adopted=True,
    rationale='Finite-element resolution is selected by numerical convergence, with matched axes and no change to physical/control resources or thresholds. This is a disclosed compute-plan revision, not a retuned control or statistical holdout.',
    old_v7_plan_sha256=hashlib.sha256((root/'config/verified_loaded_protocol_v7.json').read_bytes()).hexdigest())
output.write_text(json.dumps(plan,indent=2),encoding='utf-8');print(json.dumps(plan,indent=2))
