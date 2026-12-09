from common import *
import sys,numpy as np
sys.path.insert(0,str(ROOT/'em'))
from energy_map import hessian,flux
fit=read(ROOT/'config/frozen_energy_map.json');terms=[tuple(t) for t in fit['powers']];c=np.asarray(fit['coefficients']);reference=np.asarray(read(OLD/'em/dq_map_receipt.json')['incremental_dq_H']['1']);prediction=hessian([[0,80]],c,terms)[0]
write(ROOT/'reports/energy_incremental_calibration_diagnostic.json',dict(status='CALIBRATION_POINT_DIAGNOSTIC_NOT_NEW_INDEPENDENT_TEST',model_H=prediction.tolist(),old_FEA_FD_H=reference.tolist(),relative_Frobenius_error=float(np.linalg.norm(prediction-reference)/np.linalg.norm(reference)),component_relative_errors=(abs(prediction-reference)/abs(reference)).tolist(),physical_full_domain_inductance_validation=False))
testpoints=[[-20,20],[-20,60],[20,20],[20,60],[0,80],[0,0]];pred=flux(testpoints,c,terms);Hs=hessian(testpoints,c,terms)
write(ROOT/'config/energy_MATLAB_test_vectors.json',dict(currents_A=testpoints,flux_Wb=pred.tolist(),L_H=Hs.tolist()))
source=(ROOT/'src/run_merged_backend96_v2.m').read_text(encoding='utf-8').replace('function run_merged_backend96_v2(run_id)','function run_cached_backend96(run_id)',1).replace('config/merged_backend.json','config/cached_timer_backend.json').replace('reports/merged_backend_acceptance.json','reports/cached_timer_acceptance.json').replace('/merged\'','/merged_cached\'')
assert '/merged_cached' in source
(ROOT/'src/run_cached_backend96.m').write_text(source,encoding='utf-8')
entry="b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));run_cached_backend96('matlab_cached_1');\n"
(ROOT/'tools/matlab_cached_entry.m').write_text(entry,encoding='utf-8')
paths=[ROOT/'src/run_cached_backend96.m',ROOT/'src/read_b10_output.m',ROOT/'tools/matlab_cached_entry.m',ROOT/'config/cached_timer_backend.json']
write(ROOT/'evidence/cached_MATLAB_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_cached_session=True))
print('CACHED_MATLAB_AND_ENERGY_TEST_PREPARED')
