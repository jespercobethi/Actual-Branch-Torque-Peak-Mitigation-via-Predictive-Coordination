"""One natural-exit validation:56known software regressions+40new interval tasks."""
from pathlib import Path
import json,hashlib,datetime,ast
root=Path(__file__).resolve().parents[1]
assert json.loads((root/'evidence/msvc_backend_regression_process.json').read_text(encoding='utf-8-sig'))['actual_exit_code']==0
assert json.loads((root/'evidence/msvc_backend_regression_done.json').read_text(encoding='utf-8'))['exact_physical_arrays']==84
for name in ['run_fresh.m','run_windows.m']:
    text=(root/'src/+gmonver'/name).read_text(encoding='utf-8').replace('gmonver.','gmonmsvc.').replace('native/bin/versioned','native/bin/msvc3').replace('fresh_monitor_versioned','fresh_monitor_msvc').replace('evidence/versioned_','evidence/msvc_')
    (root/'src/+gmonmsvc'/name).write_text(text,encoding='utf-8')
folder=root/'src/+gboundsmsvc';folder.mkdir(exist_ok=False)
for name in ['run_fresh.m','run_windows.m']:
    text=(root/'src/+gbounds'/name).read_text(encoding='utf-8').replace('gmonver.','gmonmsvc.').replace('gbounds.run_windows','gboundsmsvc.run_windows').replace('native/bin/versioned','native/bin/msvc3').replace('fresh_outer_interval','fresh_outer_interval_msvc').replace('evidence/outer_interval_progress','evidence/outer_interval_msvc_progress').replace('evidence/outer_interval_windows_progress','evidence/outer_interval_msvc_windows_progress').replace('evidence/outer_interval_source_freeze','evidence/msvc_combined_source_freeze')
    (folder/name).write_text(text,encoding='utf-8')
known=(root/'tools/audit_versioned_producer.py').read_text(encoding='utf-8').replace('versioned_source_freeze','msvc_combined_source_freeze').replace('versioned_numerical_done','msvc_numerical_done').replace('fresh_monitor_versioned','fresh_monitor_msvc').replace('versioned_independent_audit','msvc_known56_independent_audit').replace('VERSIONED_AUDIT','MSVC_KNOWN56_AUDIT')
ast.parse(known);(root/'tools/audit_msvc_known56.py').write_text(known,encoding='utf-8')
new=(root/'tools/audit_outer_interval_study.py').read_text(encoding='utf-8').replace('outer_interval_source_freeze','msvc_combined_source_freeze').replace('outer_interval_numerical_done','outer_interval_msvc_numerical_done').replace('fresh_outer_interval','fresh_outer_interval_msvc').replace('outer_interval_independent40_audit','outer_interval_msvc_independent40_audit').replace('outer_interval_node_audit','outer_interval_msvc_node_audit').replace('outer_interval_domain_audit','outer_interval_msvc_domain_audit')
ast.parse(new);(root/'tools/audit_msvc_new40.py').write_text(new,encoding='utf-8')
protocol=dict(status='FROZEN_BEFORE_MSVC96_PRODUCTION',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    software_regression_tasks=56,new_independent_outer_interval_tasks=40,new_independent_control_tasks=0,
    old56_not_pooled_into_new_interval_acceptance=True,controller_equations_and_resources_unchanged=True,native_binaries_rebuilt=True,
    backend='Clang10MSVCinterface/staticCRT/explicitMATLABR2017bAPI;not a vendor-supportedcompiler claim',
    six_case_exact_arrays=84,six_case_natural_exit=0,old_Zig_and_version_only_full_production_failures_preserved=True,
    point_interval_formula_source='config/outer_interval_study_protocol.json',coefficient_refit_after_outcomes=False,
    independent_audits_required_before_exit=['tools/audit_msvc_known56.py','tools/audit_msvc_new40.py'],actual_natural_exit_required=0,
    allowed_compute_budget_minutes=90,physical_G2_G3_rating_claim=False)
(root/'config/msvc_combined_validation_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
shared=json.loads((root/'evidence/outer_interval_source_freeze.json').read_text(encoding='utf-8'))['files']
for f in shared:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
paths=list((root/'src/+gmonmsvc').glob('*.m'))+list(folder.glob('*.m'))+list((root/'native/bin/msvc3').glob('*.mexw64'))
paths += [root/p for p in ['native/handoff_controller_mex.c','native/handoff_current_mex.c','native/monitor_mex.c','native/handoff_layout.h','native/qp_core.h','native/msvc_timing/windows.h','tools/build_msvc_interface_mex_v3.ps1','tools/audit_msvc_known56.py','tools/audit_msvc_new40.py','tools/msvc_combined_entry.m','tools/run_msvc_combined.ps1','config/msvc_combined_validation_protocol.json']]
files=shared+[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
(root/'evidence/msvc_combined_source_freeze.json').write_text(json.dumps(dict(status='MSVC96_SOURCE_FROZEN_BEFORE_NEW_OUTCOMES',utc=protocol['utc'],files=files),indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2));print('Frozenfiles',len(files))
