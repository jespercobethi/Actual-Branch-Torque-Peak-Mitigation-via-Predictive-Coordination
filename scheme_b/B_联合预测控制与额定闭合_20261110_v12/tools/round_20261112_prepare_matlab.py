from round_20261112_common import *
import subprocess
from scipy.io import loadmat,savemat
verify_policy();(W/'build').mkdir(exist_ok=True);source=ROOT/'native/shorter_delay_controller.c';mex=W/'build/b_round20261112_mex.mexw64';assert not mex.exists()
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];libs=[Path('E:/matlab/extern/lib/win64/microsoft')/p for p in ['libmex.lib','libmx.lib']];cmd=[compiler,'cc','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-DMATLAB_MEX_FILE',*PLAN['build']['flags'],'-I','E:/matlab/extern/include',str(source),*[str(p) for p in libs],'-o',str(mex)];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W/'build/cache_mex'));p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(EP/'mex_compile.log').write_bytes(p.stdout+p.stderr);assert p.returncode==0,p.stderr.decode(errors='replace')
cache=loadmat(W/'inputs/K001_metadata.mat',simplify_cells=True)['cache'];cache={k:cache[k] for k in ['params','model','sensor_order']};cachefile=EP/'nominal_cache.mat';savemat(cachefile,dict(cache=cache),do_compression=True)
write(EP/'matlab_interface_frozen.json',dict(utc=utc(),before_frame_replay=True,policy=POLICY,mex=str(mex),mex_sha256=sha(mex),mex_function='b_round20261112_mex',mex_compile_command=cmd,actual_exit_code=0,actor_source_sha256=sha(source),nominal_cache=str(cachefile),nominal_cache_sha256=sha(cachefile),cache_contains_only_public_nominal_parameters=True,wrapper='bround20261112.step(raw14,reference2,receivedcapacity3,state)',raw14_order='theta1,omega1,id1,iq1,...,theta3,omega3,id3,iq3,beta,beta_dot',frame_tasks=[['S001','S005','S009'],['S013','V039','V067']],frame_tolerances=dict(iq_A=1e-6,diagnostics=1e-3),frame_timing_not_full_stack_deadline=True))
reader=(OLD/'src/+csimpost/read_output.m').read_text(encoding='utf-8').replace('function a=read_output(path)','function a=read_actor_output(path)').replace('B4OUT001','B37OUT01');(ROOT/'src/+bround20261112/read_actor_output.m').write_text(reader,encoding='utf-8')
pipeline_reader=(V10/'src/read_b10_output.m').read_text(encoding='utf-8').replace('function a=read_b10_output(path)','function a=read_pipeline_output(path)').replace('B10OUT01','B38OUT01');(ROOT/'src/+bround20261112/read_pipeline_output.m').write_text(pipeline_reader,encoding='utf-8')
step='''function [iq,state,diagnostics]=step(raw14,reference2,received3,state)
persistent cache verified
if isempty(verified)
 root=fileparts(fileparts(fileparts(mfilename('fullpath'))));interface=jsondecode(fileread(fullfile(root,'evidence/round_20261112_r1/matlab_interface_frozen.json')));
 assert(strcmpi(bfinal.sha256_file(interface.mex),interface.mex_sha256));assert(strcmpi(bfinal.sha256_file(interface.nominal_cache),interface.nominal_cache_sha256));q=load(interface.nominal_cache,'cache');cache=q.cache;addpath(fileparts(interface.mex),'-begin');assert(strcmpi(which(interface.mex_function),interface.mex));verified=true;
end
assert(isa(raw14,'double')&&isreal(raw14)&&numel(raw14)==14&&numel(reference2)==2&&numel(received3)==3);
[iq,state,diagnostics]=b_round20261112_mex(raw14(cache.sensor_order),reference2(:),received3(:),cache.params,cache.model,state);
end
''';(ROOT/'src/+bround20261112/step.m').write_text(step,encoding='utf-8')
for session in [1,2]:
 (ROOT/'tools'/f'{RID}_mex_session{session}_entry.m').write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));bround20261112.test_mex_session("+str(session)+");\n",encoding='utf-8')
 (ROOT/'tools'/f'{RID}_full_session{session}_entry.m').write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));bround20261112.run_full_session("+str(session)+");\n",encoding='utf-8')
paths=[ROOT/'src/+bround20261112'/f for f in ['step.m','read_actor_output.m','read_pipeline_output.m','test_mex_session.m','run_full_session.m']]+[ROOT/'tools'/f'{RID}_{kind}_session{s}_entry.m' for kind in ['mex','full'] for s in [1,2]]
write(EP/'matlab_source_frozen.json',dict(utc=utc(),before_replay=True,files=[dict(path=str(q),sha256=sha(q)) for q in paths]));print('ROUND_MATLAB_MEX_AND_FRONTEND_FROZEN',flush=True)
