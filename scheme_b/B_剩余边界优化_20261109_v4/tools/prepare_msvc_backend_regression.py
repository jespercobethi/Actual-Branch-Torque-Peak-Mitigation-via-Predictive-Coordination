from pathlib import Path
import json,hashlib,datetime
from inspect_mex_exports import exports
root=Path(__file__).resolve().parents[1];folder=root/'src/+gmonmsvc';folder.mkdir(exist_ok=False)
for name in ['simulate.m','step_frame.m','actor_frame.m']:
    text=(root/'src/+gmonver'/name).read_text(encoding='utf-8').replace('gmonver.','gmonmsvc.').replace('frozen_versioned_','frozen_msvc_')
    (folder/name).write_text(text,encoding='utf-8')
rows=[exports(p) for p in sorted((root/'native/bin/msvc3').glob('*.mexw64'))];assert len(rows)==3 and all(r['has_explicit_MATLAB_API_version'] for r in rows)
(root/'reports/msvc_interface_mex_export_audit.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
source=(root/'tests/benchmark_versioned_strict_stack.m').read_text(encoding='utf-8').replace('benchmark_versioned_strict_stack','benchmark_msvc_strict_stack').replace('native/bin/versioned','native/bin/msvc3').replace('gmonver.step_frame','gmonmsvc.step_frame').replace('frozen_versioned_current','frozen_msvc_current').replace('versioned_strict_','msvc_strict_').replace('STRICT_VERSIONED_','STRICT_MSVC_')
(root/'tests/benchmark_msvc_strict_stack.m').write_text(source,encoding='utf-8')
(root/'tools/msvc_strict_timing_entry.m').write_text("root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'tests'));benchmark_msvc_strict_stack(root);\n",encoding='utf-8')
protocol=dict(status='DECLARED_BEFORE_MSVC_CLOSED_LOOP_REGRESSION',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    cases=['S001','S005','S009','S013','V039','V067'],changed_policy=False,mathematical_source_changed=False,comparison='Original14physical arrays must exactly equal frozen G1v3 actor on all6observedcases; case label/layout/timingdiagnostics not compared',
    native_interface='Clang10MSVC, staticCRT, installedMATLABexplicitR2017bversion,Microsoftimportlibraries',compiler_still_not_in_MathWorks_supported_list=True,
    root_cause_claim=False,new_statistical_units=0,natural_exit_required_zero=True,project_local_timing_header='native/msvc_timing/windows.h',
    timing_header_only_exposes='Win64BOOL QueryPerformanceCounter/Frequency(LARGE_INTEGER*) with compile-time8byte/4byte ABI checks')
(root/'config/msvc_backend_regression_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2))
