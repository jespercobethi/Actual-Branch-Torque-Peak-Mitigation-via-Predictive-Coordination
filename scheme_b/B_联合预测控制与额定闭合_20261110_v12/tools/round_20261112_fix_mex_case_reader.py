from round_20261112_common import *
source=ROOT/'src/+bround20261112/test_mex_session.m';text=source.read_text(encoding='utf-8');anchor='cases=interface.frame_tasks{session};';assert text.count(anchor)==1
text=text.replace('function test_mex_session(session)','function test_mex_session_v2(session)').replace(anchor,"groups={{'S001','S005','S009'},{'S013','V039','V067'}};cases=groups{session};").replace("'mex_session%d.json'","'mex_session%d_v2.json'")
target=ROOT/'src/+bround20261112/test_mex_session_v2.m';assert not target.exists();target.write_text(text,encoding='utf-8')
paths=[target]
for s in [1,2]:
 p=ROOT/'tools'/f'{RID}_mex_session{s}_v2_entry.m';assert not p.exists();p.write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));bround20261112.test_mex_session_v2("+str(s)+");\n",encoding='utf-8');paths.append(p)
write(EP/'mex_case_reader_fix_v2.json',dict(utc=utc(),reason='R2021bdecodedrectangularnestedJSONstringarrayasacellmatrix, notcellofcasegroups; firstteststoppedbeforeanyMEXcontrollercall',repair='UseexactpredeclaredcasegroupsasexplicitnestedMATLABcells; bothgroupsunchanged',actor_source_or_binary_or_nominal_cache_or_tolerance_changed=False,failed_first_attempt_preserved=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
print('MEX_TEST_CASE_SELECTION_FIXED_NO_ACTOR_CHANGE',flush=True)
