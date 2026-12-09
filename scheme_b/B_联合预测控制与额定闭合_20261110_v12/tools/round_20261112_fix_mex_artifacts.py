from round_20261112_common import *
declaration=read(EP/'matlab_interface_frozen.json');ids=[c for group in declaration['frame_tasks'] for c in group];artifacts=read(RP/'development_decision.json')['artifacts'];expected=[]
for case in ids:
 a=next(q for q in artifacts if q['case']==case);assert sha(a['output'])==a['sha256'];expected.append(dict(case=case,output=a['output'],sha256=a['sha256']))
write(EP/'mex_expected_frames_v3.json',dict(utc=utc(),artifacts=expected,exact_same_predeclared_cases=True))
source=ROOT/'src/+bround20261112/test_mex_session_v2.m';text=source.read_text(encoding='utf-8').replace('function test_mex_session_v2(session)','function test_mex_session_v3(session)').replace("fullfile(plan.reports,'development_decision.json')","fullfile(plan.evidence,'mex_expected_frames_v3.json')").replace("'mex_session%d_v2.json'","'mex_session%d_v3.json'")
text=text.replace('assert(numel(artifact)==1);a=','assert(numel(artifact)==1);assert(strcmpi(bfinal.sha256_file(artifact.output),artifact.sha256));a=')
target=ROOT/'src/+bround20261112/test_mex_session_v3.m';assert not target.exists();target.write_text(text,encoding='utf-8');paths=[target,EP/'mex_expected_frames_v3.json']
for s in [1,2]:
 p=ROOT/'tools'/f'{RID}_mex_session{s}_v3_entry.m';p.write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));bround20261112.test_mex_session_v3("+str(s)+");\n",encoding='utf-8');paths.append(p)
write(EP/'mex_artifact_reader_fix_v3.json',dict(utc=utc(),cause='Thedevelopmentartifactarraymixesreusedandnewrecordswithdifferentfields; R2021bdecodesitasacellarray. PreviousreplaystoppedbeforeMEXcall.',repair='Providehomogeneous6expectedartifactrecords, exactsamefiles/cases/SHA, andcheckSHAbeforeread',actor_binary_or_source_or_parameters_or_metrics_changed=False,all_failed_harness_attempts_retained=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]));print('MEX_EXPECTED_ARTIFACTS_NORMALIZED_NO_ACTOR_CHANGE')
