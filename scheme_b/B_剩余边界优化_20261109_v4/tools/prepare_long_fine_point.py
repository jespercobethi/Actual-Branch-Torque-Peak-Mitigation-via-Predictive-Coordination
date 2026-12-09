"""Isolate the long matched spatial point with an explicit compute lease.

Identical physical settings/thresholds to the v7 planned fine point; neither
shortened cycles nor failed four-core equivalence are used for acceptance.
"""
from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
source=(root/'em/run_verified_loaded_study.py').read_text(encoding='utf-8')
source=source.replace("'transient_v6_verified_current'","'transient_v8_long_fine'")
first=source.index('points=[dict(');end=source.index('\nplan.update(',first)
source=source[:first]+"points=[dict(name='B8_Q80_dt0125_MeshFine',current=80.,dt=.000125,steel=2.,gap=.2,band_segments=1200,stop_s=.2)]"+source[end:]
source=source.replace('5400','28800').replace('Declared90minute per-invocation budget','Declared8hour per-invocation budget')
source=source.replace('verified_loaded_protocol_v6','long_fine_protocol_v8').replace('verified_loaded_progress.json','long_fine_progress_v8.json').replace('verified_loaded_partial_v6','long_fine_partial_v8').replace('verified_loaded_receipt_v6','long_fine_receipt_v8')
source=source.replace("    original_3period_runtime_failures_preserved=True", "    purpose='Matched0.125ms spatial point isolated for computation; combine only with v7complete temporal points. Same1core/physical model/currents/mesh/endcycle rule; original failed tests preserved',\n    compute_lease_hours=8,physical_or_acceptance_threshold_changes=False,shorter1point5cycle_diagnostic_rejected=True,four_core_strict_equivalence_not_accepted=True,\n    original_3period_runtime_failures_preserved=True")
needle="(ROOT/'config/long_fine_protocol_v8.json').write_text"
source=source.replace(needle,"# Remove inherited template defaults; actual solve windows are point-specific.\nplan.pop('stop_s',None);plan.pop('last_cycle_start_s',None)\n"+needle)
begin=source.index("    data={p['name']:p for p in r['points']}");end=source.index('\nexcept Exception',begin)
source=source[:begin]+"    r['status']='VERIFIED_ACTUAL_CURRENT_LONG_FINE_POINT_COMPLETE';r['joint_grid_study_acceptance_pending']=True\n"+source[end:]
ast.parse(source)
target=root/'em/run_long_fine_point.py';assert not target.exists();target.write_text(source,encoding='utf-8')
print(target)
