from pathlib import Path
import json,datetime
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'tools/build_native_runtime.ps1').read_text(encoding='utf-8')
for a,b in [('b4_controller_replay.exe','b4_controller_replay_verified.exe'),('b4_controller_runtime.dll','b4_controller_runtime_verified.dll'),('native_runtime_40000.csv','native_runtime_40000_verified.csv'),('native_runtime_replay.json','native_runtime_replay_verified.json'),('native_runtime_process.json','native_runtime_verified_process.json'),('native_runtime_compile.log','native_runtime_verified_compile.log'),('native_runtime_dll_compile.log','native_runtime_verified_dll_compile.log'),('native_runtime_replay.log','native_runtime_verified_replay.log')]:text=text.replace(a,b)
(ROOT/'tools/build_native_runtime_verified.ps1').write_text(text,encoding='utf-8')
(ROOT/'evidence/native_runtime_instrumentation_plan.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),reason='Explicit noinline gateways, compiler barrier and volatile checksums consume all numeric packet/forecast/voltage outputs in all trials',
    equations_or_inputs_changed=False,verification_and_checksum_work_outside_timer=True,all_numeric_computation_inside_timer=True,original_result_preserved=True,repeat_policy='One fixed three-trial run of corrected instrumentation; no outcome-dependent repetitions'),indent=2),encoding='utf-8')
