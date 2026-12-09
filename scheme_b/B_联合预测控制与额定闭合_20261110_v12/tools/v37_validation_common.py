from v36_common import *
import numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from v36_binary import output as actor_output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
VALIDATION=read(ROOT/'config/g1_v37_validation_protocol.json')
POLICY=VALIDATION['policy']

def verify_policy():
 f=read(E36/'frozen_policy.json')
 for q in f['source_files']:assert sha(q['path'])==q['sha256'],q['path']
 for q in [f['build'],f['baseline']]:assert sha(q['exe'])==q['sha256']
 storage_guard()
 return f

def features(a,b):
 z=a['packet'];y=a['measurements'][::10][:-1];cap=b['capacity_reported'][::10][:-1]
 return np.column_stack([z[:,38],z[:,39],cap.min(axis=1),cap.max(axis=1),z[:,42],z[:,43],
  np.hypot(y[:,[2,6,10]],y[:,[3,7,11]]).max(axis=1),abs(z[:,3:6]).max(axis=1),
  abs(z[:,59])/np.maximum(z[:,41],1),abs(a['correction'][:,:3]).max(axis=1)])

def collect(a,b):
 maxima=np.zeros((2,2,5));lo=np.full((2,10),np.inf);hi=np.full((2,10),-np.inf)
 feature=features(a,b);context=a['packet'][:,37].astype(int)-1;assert set(context)<=set([0,1])
 for c in [0,1]:
  part=feature[context==c]
  if len(part):lo[c]=np.nanmin(part,axis=0);hi[c]=np.nanmax(part,axis=0)
 for wi,start in enumerate(b['starts']):
  j=int(start)//10;c=context[j];truth=a['held_tau'][[10,50,100,200,300],:,wi]
  for kind,pred in enumerate([a['packet'][j,21:36].reshape(5,3),a['monitor'][j].reshape(5,3)]):
   maxima[kind,c]=np.maximum(maxima[kind,c],np.max(abs(truth-pred),axis=1))
 return maxima,lo,hi

def domain_codes(a,b,cal):
 context=a['packet'][:,37].astype(int)-1;f=features(a,b);lo=np.asarray(cal['domain_min'])[context];hi=np.asarray(cal['domain_max'])[context]
 return np.where(~np.isfinite(f)|~np.isfinite(lo)|~np.isfinite(hi),2,np.where((f<lo)|(f>hi),1,0))
