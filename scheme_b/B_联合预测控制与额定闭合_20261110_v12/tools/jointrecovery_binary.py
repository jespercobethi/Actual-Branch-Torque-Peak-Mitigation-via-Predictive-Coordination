from pathlib import Path
import struct,numpy as np
def output(path):
    with Path(path).open('rb') as f:
        assert f.read(8)==b'B22OUT01';n,no,nd,nw=struct.unpack('<4I',f.read(16));s=n-1
        sizes=[('x',(n,14)),('tau',(n,3)),('Te',(n,3)),('energy',(n,1)),('measurements',(n,14)),('voltage',(s,6)),('raw_voltage',(s,6)),('iq_requested',(s,3)),('iq_applied',(s,3)),('saturated',(s,3)),('sampled_power',(n,3)),('packet',(no,nd)),('monitor',(no,15)),('correction',(no,15)),('outer_lower',(no,15)),('outer_upper',(no,15)),('period_ms',(no,1)),('held_tau',(301,3,nw)),('held_current_check',(nw,1))]
        data={}
        for name,shape in sizes:
            length=int(np.prod(shape));a=np.frombuffer(f.read(8*length),dtype='<f8').copy();assert a.size==length;data[name]=a.reshape(shape,order='F')
        assert not f.read(1);return data
