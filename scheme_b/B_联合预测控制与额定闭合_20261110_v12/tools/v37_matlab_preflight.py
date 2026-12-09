from v37_validation_common import *
verify_policy()
for kind in ['mex','full']:
 for session in [1,2]:assert not (ROOT/'evidence'/f'v37_{kind}_session{session}_process.json').exists()
path=ROOT/'src/+g1v37/run_full_session.m';text=path.read_text(encoding='utf-8')
old="assert(startsWith(target,'E:/'));";new="assert(strcmpi(target(1:2),'E:'));"
assert text.count(old)==1
before=sha(path);(E36/'run_full_session_before_drive_guard_fix.m').write_text(text,encoding='utf-8')
path.write_text(text.replace(old,new),encoding='utf-8')
record=read(E36/'matlab_sources_frozen.json');write(E36/'matlab_sources_before_preflight.json',record)
for row in record['files']:row['sha256']=sha(row['path'])
record.update(utc=utc(),preflight_drive_guard_normalized=True,preflight_before_any_replay=True)
write(E36/'matlab_sources_frozen.json',record)
write(E36/'matlab_preflight.json',dict(utc=utc(),reason='MATLAB fullfile on Windows returns backslashes; check canonical drive prefix rather than a slash spelling',
       file=str(path),before_sha256=before,after_sha256=sha(path),actor_or_acceptance_gate_changed=False,before_any_MATLAB_replay=True))
print('MATLAB_PREFLIGHT_PASS')
