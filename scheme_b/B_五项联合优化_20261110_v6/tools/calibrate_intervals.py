from common import *
import numpy as np
from scipy.io import loadmat
from csim_binary import output
spec=read(ROOT/'config/v6_protocol.json')['intervals'];m=read(OLD/'config/monitor_config.json');nodes=np.asarray(m['nodes_s']);indices=np.rint(nodes/.0001).astype(int)
worst=0.;cal=[]
for file in sorted(Path('E:/B_remaining_optimization_20261109_v4/csim/outputs_verified').glob('*.bin')):
 case=file.stem;a=output(file);meta=loadmat(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs')/(case+'_metadata.mat'),simplify_cells=True)
 starts=np.atleast_1d(meta['starts']);mi=np.rint(starts/.001).astype(int);ctx=a['packet'][mi,37].astype(int)
 point=a['monitor'][mi].reshape(-1,5,3);actual=a['held_tau'][indices].transpose(2,0,1)
 margin=np.array([[m['margins_Nm'][str(c)][str(h)] for h in nodes] for c in ctx])
 score=float((abs(actual-point)/margin[:,:,None]).max());worst=max(worst,score)
 cal.append(dict(case_id=case,windows=len(mi),maximum_normalized_error=score,source=str(file),sha256=sha(file)))
assert len(cal)==96
gamma=1.02*worst
result=dict(status='FROZEN_AFTER_OBSERVED96_CALIBRATION_BEFORE_NEW80_OUTCOMES',utc=utc(),gamma=gamma,rule=spec['rule'],maximum_calibration_score=worst,calibration_unique_tasks=96,calibration_tasks=cal,
 new80_outcomes_observed=False,formal_distribution_free_coverage_claim=False,original_tight_failures_not_erased=True,
 point_predictor_unchanged=True,old_margins_sha256=sha(OLD/'config/monitor_config.json'),protocol_sha256=sha(ROOT/'config/v6_protocol.json'))
target=ROOT/'config/calibrated_interval.json';assert not target.exists();write(target,result)
print('INTERVAL_CALIBRATION gamma='+str(gamma)+' tasks=96',flush=True)
