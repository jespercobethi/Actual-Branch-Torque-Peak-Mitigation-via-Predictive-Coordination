from v36_common import *
frozen()
write(E36/'empty_window_harness_fix.json',dict(utc=utc(),
 reason='Original observed96 inputs legitimately contain no held windows; empty reduction was a harness error after a successful native run',
 failed_process_receipt_sha256=sha(ROOT/'evidence/v36_full_development_process.json'),
 helper_before_sha256=sha(D36/'v36_case_runner_before_empty_window_fix.py'),
 helper_after_sha256=sha(ROOT/'tools/v36_case_runner.py'),
 change='Assert the number of read check entries equals declared window count; evaluate maximum only when count is nonzero',
 actor_or_gates_changed=False,failed_output_preserved=True,no_timing_best_run_selection=True))
source=ROOT/'tools/v36_full_development.py'
code=source.read_text(encoding='utf-8').replace('full_development','full_development_v2')
exec(compile(code,str(source),'exec'),globals())
