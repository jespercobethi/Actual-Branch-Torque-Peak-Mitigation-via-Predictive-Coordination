from common import *
from scipy.io import loadmat,savemat
source=loadmat(Path('E:/B_five_optimization_20261110_v6/inputs_observed96/S001_metadata.mat'),simplify_cells=True)['cache'];cache={key:source[key] for key in ['params','model','sensor_order']};savemat(ROOT/'config/frozen_nominal_controller_cache.mat',dict(cache=cache),do_compression=True)
folder=ROOT/'src/+bfinal';folder.mkdir(exist_ok=True)
hashsource=(G1/'source_g0/dependency/week4_matlab/+bweek4/sha256_file.m')
if not hashsource.exists():
 candidates=list((G1/'source_g0').rglob('sha256_file.m'));assert len(candidates)>=1;hashsource=next(p for p in candidates if p.parent.name=='+bweek4')
(folder/'sha256_file.m').write_text(hashsource.read_text(encoding='utf-8'),encoding='utf-8')
reader=(OLD/'src/+csimpost/read_output.m').read_text(encoding='utf-8').replace('function a=read_output(path)','function a=read_final_output(path)').replace('B4OUT001','B26OUT01');(ROOT/'src/read_final_output.m').write_text(reader,encoding='utf-8')
write(ROOT/'config/final_MATLAB_interface.json',dict(utc=utc(),before_frame_tests=True,entry='bfinal.step(raw14,reference2,received_capacity3,state)',raw14_order='theta1,omega1,id1,iq1,theta2,omega2,id2,iq2,theta3,omega3,id3,iq3,beta,beta_dot',reference='rawbeta[rad],rawspeed[rad/s]',capacity='currentreceivedphasepeakA',cache_scope='OriginalfrozenM_f nominal controller only, not newgeometryM_d',nominal_cache_sha256=sha(ROOT/'config/frozen_nominal_controller_cache.mat'),MEX_build_sha256=sha(ROOT/'evidence/final_mex_build.json'),direct_MEX='Grouped14,reference2,received3,params81,model450,state -> iq3,state,diagnostics80',MATLAB_tests='Two freshR2021bsessions,3oldobservedtasks each,all6000frames per task; no new statistical control units',tests_expected_physics='ExactCactor numericalactions except timing, tolerance1e-6A and1e-3diagnostic units'))
for session in [1,2]:
 (ROOT/'tools'/f'final_MEX_session{session}_entry.m').write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));test_final_MEX_session("+str(session)+");\n",encoding='utf-8')
print('FINAL_MATLAB_INTERFACE_PREPARED',flush=True)
