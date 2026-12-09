import struct,numpy as np
from pathlib import Path
from csim_binary import output
def inputs(path):
 with Path(path).open('rb') as f:
  assert f.read(8)==b'B4SIM001';n,no,sub,pg,nm,nw=struct.unpack('<6I',f.read(24));dt=struct.unpack('<d',f.read(8))[0]
  data=dict(n=n,no=no,nw=nw,dt=dt)
  shapes=[('true',(31,)),('params',(pg,)),('model',(nm,)),('legacy_margin',(2,5)),('tight_margin',(2,5)),('initial',(14,)),('t',(n,)),('ref',(n,)),('speed',(no,)),('noise',(n,14)),('load',(n,)),('capacity_true',(n,3)),('capacity_reported',(n,3)),('friction',(n,3))]
  for key,shape in shapes:
   count=int(np.prod(shape));a=np.frombuffer(f.read(count*8),dtype='<f8').copy();assert len(a)==count;data[key]=a.reshape(shape,order='F')
  data['starts']=np.frombuffer(f.read(4*nw),dtype='<u4').copy();assert not f.read(1)
 return data
def result(a,b,cfg):
 return dict(cfg=cfg,t=b['t'],beta_ref=b['ref'],capacity_true=b['capacity_true'],capacity_reported=b['capacity_reported'],load=b['load'],
  x=a['x'],tau=a['tau'],Te=a['Te'],energy=a['energy'].ravel(),beta=a['x'][:,12],beta_dot=a['x'][:,13],Ud=a['voltage'][:,[0,2,4]],Uq=a['voltage'][:,[1,3,5]],iq_ref=a['iq_applied'],iq_ref_requested=a['iq_requested'],sampled_power=a['sampled_power'],motion=[dict(fallback=False,U_requested=u[:3]) for u in a['packet']])
def forecasts(a,b):
 from scipy.signal import lfilter
 y=a['measurements'][::10][:-1];p=b['params'];tau=a['packet'][:,3:6];U=a['packet'][:,:3];M=a['packet'][:,76]
 N=p[:3];K=p[6:9];C=p[9:12];rel=y[:,[1,5,9]]/N-y[:,13,None];elastic=K*(y[:,[0,4,8]]/N-y[:,12,None])+C*rel
 lp=lfilter([1-p[62]],[1,-p[62]],elastic,axis=0,zi=(p[62]*elastic[0])[None,:])[0];dx=(elastic-lp)/K
 X=np.zeros((len(y),11));X[:,:3]=y[:,12,None]+(tau-C*rel)/K;X[:,3]=y[:,12];X[:,4:7]=y[:,[1,5,9]]/N;X[:,7]=y[:,13]
 X[:,8:11]=N*1.5*p[50]*(p[15:18]*y[:,[3,7,11]]+(p[18:21]-p[21:24])*y[:,[2,6,10]]*y[:,[3,7,11]])
 model=b['model'];F=model[:165].reshape(15,11,order='F');E=model[330:345];B=np.stack([model[360+9*j:369+9*j].reshape(3,3,order='F') for j in range(5)])
 legacy=X@F.T+M[:,None]*E+np.einsum('ni,hji->nhj',U,B).reshape(-1,15)
 point=legacy+dx@F[:,:3].T
 return legacy,point
