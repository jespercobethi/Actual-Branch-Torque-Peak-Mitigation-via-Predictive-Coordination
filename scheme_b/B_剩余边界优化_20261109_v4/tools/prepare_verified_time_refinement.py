from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'em/run_verified_loaded_study.py').read_text(encoding='utf-8')
source=source.replace("'transient_v6_verified_current'", "'transient_v7_BE_refinement'")
first=source.index('points=[dict(');last=source.index('\nplan.update(',first)
source=source[:first]+"points=[dict(name='B7_Q80_dt0250',current=80.,dt=.00025,steel=3.,gap=.33,band_segments=600,stop_s=.2),dict(name='B7_Q80_dt0125',current=80.,dt=.000125,steel=3.,gap=.33,band_segments=600,stop_s=.2),dict(name='B7_Q80_dt0125_MeshFine',current=80.,dt=.000125,steel=2.,gap=.2,band_segments=1200,stop_s=.2)]"+source[last:]
source=source.replace('5400','14400').replace('Declared90minute per-invocation budget','Declared4hour per-invocation budget')
source=source.replace('verified_loaded_protocol_v6','verified_loaded_protocol_v7').replace('verified_loaded_progress.json','verified_refinement_progress.json').replace('verified_loaded_partial_v6','verified_refinement_partial_v7').replace('verified_loaded_receipt_v6','verified_refinement_receipt_v7')
source=source.replace('B6_Q80_TimeCoarse','B7_Q80_dt0250').replace('B6_Q80_TimeFine','B7_Q80_dt0125').replace('B6_Q80_MeshFine','B7_Q80_dt0125_MeshFine')
source=source.replace("'single_core_asynchronous_verified_current'", "'single_core_asynchronous_verified_current_BE_refinement_after_RK_fallback_identified'")
source=source.replace("per_invocation_solver_budget_s=14400,", "per_invocation_solver_budget_s=14400, time_integration='BackwardEuler', prior_BE_dt1ms_to_half_ms_PM_change=0.1195575520049217,prior_time_loss_gate_failed_retained=True,RK_with_windings_rejected_by_vendor=True,direct_current_diagnostic_strict_equivalence_failed=True,")
source=source.replace("setup=app.create_setup(point['name']);setup.props['StopTime']", "setup=app.create_setup(point['name']);setup.props['TimeIntegrationMethod']='BackwardEuler';setup.props['StopTime']")
target=root/'em/run_verified_refinement.py';assert not target.exists();target.write_text(source,encoding='utf-8')
print(target)
