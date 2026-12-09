from common import *
import numpy as np
from scipy.io import loadmat
from scipy.linalg import expm
from study_monitor import model,numeric_parameters
from v6_numeric import inputs
source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96/S001.bin');b=inputs(source);meta=loadmat(source.with_name('S001_metadata.mat'),simplify_cells=True);P=numeric_parameters(meta['cfg']['controller']);A,B,E,Ct=model(P,[.001],return_base=True)
aug=np.zeros((15,15));aug[:11,:11]=A;aug[:11,11:14]=B;aug[:11,14:]=E
hs=np.array([.001,.005,.01,.02,.03]);move=.005
free_beta=[];free_speed=[];load_beta=[];load_speed=[];input_beta=[];input_speed=[];delay_tau=[];delay_beta=[];delay_speed=[];max_tau_difference=0.
for j,h in enumerate(hs):
 F=expm(aug*h);D=expm(aug*max(0,h-move));ft=Ct@F[:11,:11];bt=Ct@F[:11,11:14];et=(Ct@F[:11,14:]).ravel()
 oldF=b['model'][:165].reshape(15,11,order='F')[3*j:3*j+3];oldE=b['model'][330+3*j:333+3*j];oldB=b['model'][360+9*j:369+9*j].reshape(3,3,order='F')
 max_tau_difference=max(max_tau_difference,float(abs(ft-oldF).max()),float(abs(bt-oldB).max()),float(abs(et-oldE).max()))
 assert np.allclose(ft,oldF,rtol=1e-11,atol=1e-7) and np.allclose(bt,oldB,rtol=1e-11,atol=1e-10) and np.allclose(et,oldE,rtol=1e-11,atol=1e-10)
 free_beta.append(F[3,:11]);free_speed.append(F[7,:11]);load_beta.append(F[3,14]);load_speed.append(F[7,14]);input_beta.append(F[3,11:14]);input_speed.append(F[7,11:14]);delay_tau.append(Ct@D[:11,11:14]);delay_beta.append(D[3,11:14]);delay_speed.append(D[7,11:14])
for p in Path('E:/B_five_optimization_20261110_v6/inputs_observed96').glob('*_metadata.mat'):
 q=loadmat(p,simplify_cells=True);assert np.array_equal(np.asarray(q['cache']['params'])[:35],b['params'][:35]);assert np.array_equal(np.asarray(q['cache']['model']),b['model'])
def literal(a):
 a=np.asarray(a)
 if a.ndim==0:return repr(float(a))
 return '{'+','.join(literal(x) for x in a)+'}'
arrays=dict(MPC_HORIZONS=hs,MPC_FREE_BETA=np.array(free_beta),MPC_FREE_SPEED=np.array(free_speed),MPC_LOAD_BETA=np.array(load_beta),MPC_LOAD_SPEED=np.array(load_speed),MPC_INPUT_BETA=np.array(input_beta),MPC_INPUT_SPEED=np.array(input_speed),MPC_DELAY_TAU=np.array(delay_tau),MPC_DELAY_BETA=np.array(delay_beta),MPC_DELAY_SPEED=np.array(delay_speed),MPC_PARAMETER_SIGNATURE=b['params'][:35],MPC_MODEL_SIGNATURE=b['model'])
text='#ifndef V12_NOMINAL_MPC_H\n#define V12_NOMINAL_MPC_H\n'
for name,a in arrays.items():text+='static const double '+name+''.join('['+str(n)+']' for n in np.shape(a))+'='+literal(a)+';\n'
text+='#endif\n';p=ROOT/'native/mpc_nominal.h';assert not p.exists();p.write_text(text,encoding='utf-8')
write(ROOT/'config/mpc_nominal_provenance.json',dict(utc=utc(),source=str(source.with_name('S001_metadata.mat')),source_sha256=sha(source.with_name('S001_metadata.mat')),nominal_only=True,true_plant_parameters_not_used=True,current_bandwidth_rad_s=float(P['current_bandwidth']),tau_model_max_abs_difference=max_tau_difference,all_observed96_nominal_models_equal=True,new_header_sha256=sha(p),array_shapes={k:list(np.shape(v)) for k,v in arrays.items()},source_symbols='Original11state nominal current-lag model, beta index3 and beta_speed index7'))
print('MPC_NOMINAL_MATRIX_HEADER_VALIDATED',flush=True)
