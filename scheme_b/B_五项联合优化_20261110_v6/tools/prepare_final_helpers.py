from common import *
text=(OLD/'src/+csimpost/read_output.m').read_text(encoding='utf-8').replace('function a=read_output(path)','function a=read_csim_output(path)',1)
p=ROOT/'src/read_csim_output.m';assert not p.exists();p.write_text(text,encoding='utf-8')
text=(OLD/'tools/verify_original_frozen_evidence_final.py').read_text(encoding='utf-8');p=ROOT/'tools/verify_original_preservation_v6.py';assert not p.exists();p.write_text(text,encoding='utf-8')
assert all(not read(p)['pilot_per_case_eligible'] for p in (ROOT/'reports').glob('v9_pilot_*.json'))
write(ROOT/'reports/v9_stage_disposition.json',dict(status='ALL9_REJECTED_AT_PILOT_NO_EXTENSION_NO_ADOPTION',utc=utc(),changed_pilot_trajectories=54,zero_gain_regressions=1,changed_extension_trajectories=0,new_independent_control_units=0,original_gates_unchanged=True))
print('FINAL_HELPERS_PREPARED')
