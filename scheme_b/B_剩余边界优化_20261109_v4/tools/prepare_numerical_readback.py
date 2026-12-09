from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'tools/audit_fresh_monitor.py').read_text(encoding='utf-8')
text=text.replace("assert read('evidence/fresh_monitor_process.json')['actual_exit_code']==0", "assert read('evidence/readback_matlab_done.json')['tasks']==56\n    assert read('evidence/fresh_monitor_process.json')['actual_exit_code']!=0\n    assert read('evidence/fresh_monitor_supported_process.json')['actual_exit_code']!=0")
text=text.replace('fresh_monitor_independent_progress.json','numerical_monitor_independent_progress.json').replace('fresh_monitor_node_audit.csv','numerical_monitor_node_audit.csv').replace('fresh_monitor_domain_audit.csv','numerical_monitor_domain_audit.csv').replace('fresh_monitor_independent_audit.json','numerical_monitor_independent_audit.json')
text=text.replace("status='INDEPENDENT_CAUSAL_MONITOR_RAW_AND_HELD_FORECAST_AUDIT_COMPLETE'", "status='NUMERICAL_ONLY_MONITOR_AUDIT_WITH_PRODUCER_EXIT_GATE_FAILED'")
text=text.replace("tasks=56,windows=all_windows", "producer_exit_gate_pass=False,producer_failed_exit_codes=[read('evidence/fresh_monitor_process.json')['actual_exit_code'],read('evidence/fresh_monitor_supported_process.json')['actual_exit_code']],tasks=56,windows=all_windows")
text=text.replace("if __name__=='__main__':run()", "if __name__=='__main__':\n    try:run()\n    except Exception as error:\n        (ROOT/'evidence/readback_parent_failure.json').write_text(json.dumps(dict(error=str(error))),encoding='utf-8')\n        raise")
(ROOT/'tools/audit_numerical_only_monitor.py').write_text(text,encoding='utf-8')
