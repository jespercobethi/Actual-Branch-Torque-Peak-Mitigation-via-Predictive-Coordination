from pathlib import Path
import struct,numpy as np
def output(path):
 with Path(path).open('rb') as f:
  assert f.read(8)==b'B38OUT01','Explicit B10format required; do not relabel B4'
  n,no,nd,nw=struct.unpack('<4I',f.read(16));assert 2<=n<=1000000 and n-1==10*no and nd==78 and nw<=1000;s=n-1
  fields=[('x',(n,14)),('tau',(n,3)),('Te',(n,3)),('energy',(n,1)),('measurements',(n,14)),('voltage',(s,6)),('raw_voltage',(s,6)),('iq_requested',(s,3)),('iq_applied',(s,3)),('saturated',(s,3)),('sampled_power',(n,3)),('packet',(no,nd)),('monitor',(no,15)),('correction',(no,15)),('outer_lower',(no,15)),('outer_upper',(no,15)),('period_ms',(no,1)),('held_tau',(301,3,nw)),('held_current_check',(nw,1)),('calibrated_lower',(no,15)),('calibrated_upper',(no,15)),('domain_code',(no,10))]
  a={}
  for key,shape in fields:
   count=int(np.prod(shape));v=np.frombuffer(f.read(count*8),dtype='<f8').copy();assert len(v)==count,(key,len(v),count);a[key]=v.reshape(shape,order='F')
  assert not f.read(1),'Unexpected trailing bytes'
 return a
