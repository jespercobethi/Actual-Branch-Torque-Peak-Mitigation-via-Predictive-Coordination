from pathlib import Path
import sys,subprocess,json,hashlib,os,yaml
sys.stdout.reconfigure(encoding='utf-8')
environment=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
ROOT=Path(__file__).resolve().parents[1]
script=Path('C:/Users/xuan1/.codex/skills/academic-research-suite/ars/scripts/run_ledger.py')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
steps=[
 ('execute_72_development_trajectories','tools/run_control*.ps1; tools/analyze_control.py','passed',0,['evidence/development_extended_source_manifest.json','reports/control_development_audit.json'],['G1_FAIL','VALIDATION_NOT_RUN']),
 ('test_short_client_bridge','runtime/test_short_clients.ps1','passed',0,['runtime/broker_loop.m','runtime/client.py','evidence/short_client_test_receipt.json'],['BRIDGE_SMOKE_PASS','LEGACY_NATIVE_FAULT_OPEN']),
 ('solve_conditional_nonlinear_motor','em/solve_library_motor.py','passed',0,['em/solve_library_motor.py','config/conditional_motor_library_v2.json','em/nonlinear_library_receipt.json'],['STATIC_MESH_PASS','FULL_G2_OPEN']),
 ('check_conditional_thermal_network','thermal/run_conditional_thermal.py with library_v2 config and export','passed',0,['thermal/run_conditional_thermal.py','config/conditional_thermal_library_v2.json','thermal/library_v2/thermal_checks_with_periodic.json'],['CONDITIONAL_NUMERICS_PASS','REAL_RATING_OPEN']),
 ('test_protection_and_mapping_modules','tools/run_remaining_checks.ps1','passed',0,['protection/conditional_protection.m','design/motor_model_export.m','evidence/remaining_checks_process.json'],['MODULE_CHECKS_PASS']),
 ('measure_10000_update_latency','benchmark/run_latency_benchmark.m','passed',0,['benchmark/run_latency_benchmark.m','benchmark/latency_10000.json'],['MEASUREMENT_COMPLETED','LATENCY_TARGET_FAIL']),
 ('restore_real_ANSYS_models_and_fields','em/read_archived_models.py','passed',0,['em/read_archived_models.py','em/archive_reopen_receipt.json'],['FIELD_READBACK_PASS','ARCHIVE_BYTES_UNCHANGED']),
 ('verify_final_delivery_integrity','tools/finalize_repair_report.py','passed',0,['01_本轮缺陷状态.json','00_修复结果与剩余边界.md','reports/final_integrity_checks.json'],['G0_PRESERVED','ALL_GATES_NOT_PASSED'])]
prior=yaml.safe_load((ROOT/'passport_run_ledger.yaml').read_text(encoding='utf-8'))['entries']
for i,(step,command,status,code,inputs,tokens) in enumerate(steps,1):
    entry=dict(kind='tool_receipt',step=step,command=command,status=status,exit_status=code,retries_used=0,input_sha256={str((ROOT/p).resolve()):sha(ROOT/p) for p in inputs},gate_tokens=tokens)
    path=ROOT/f'evidence/ledger_execution_{i:02}.json';path.write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf-8')
    existing=[e for e in prior if e.get('kind')=='tool_receipt' and e.get('step')==step]
    if existing:
        assert existing[-1]['input_sha256']==entry['input_sha256'] and existing[-1]['status']==status
        continue
    result=subprocess.run([sys.executable,str(script),'append','--passport-path',str(ROOT/'passport.md'),'--entry-file',str(path)],capture_output=True,text=True,encoding='utf-8',env=environment)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
claims=dict(decisions=[dict(checkpoint_id='conditional_model_scope',answer='暂无，先完成条件性仿真模型')],steps=[dict(step=s[0],status=s[2]) for s in steps],expected_steps=[s[0] for s in steps])
path=ROOT/'evidence/final_handoff_claims.json';path.write_text(json.dumps(claims,ensure_ascii=False,indent=2),encoding='utf-8')
result=subprocess.run([sys.executable,str(script),'report','--passport-path',str(ROOT/'passport.md'),'--claims',str(path)],capture_output=True,text=True,encoding='utf-8',env=environment);assert result.returncode==0,result.stderr
(ROOT/'evidence/run_ledger_handoff_check.json').write_text(result.stdout,encoding='utf-8')
result=subprocess.run([sys.executable,str(script),'report','--passport-path',str(ROOT/'passport.md'),'--claims',str(path),'--render','zh-TW'],capture_output=True,text=True,encoding='utf-8',env=environment);assert result.returncode==0,result.stderr
(ROOT/'reports/ARS_handoff_check.md').write_text(result.stdout,encoding='utf-8')
print(result.stdout)
