"""Read-only B4SIM001 adapter. Old 450 entries are never a new-Md cache."""
from g4_backend import *
from g4_fourway_driver_v2 import Task
import struct,hashlib


def read_b4(path):
    with Path(path).open('rb') as f:
        if f.read(8)!=b'B4SIM001':raise ValueError('WRONG_B4_MAGIC')
        n,no,sub,pg,nm,nw=struct.unpack('<6I',f.read(24));dt=struct.unpack('<d',f.read(8))[0]
        if n<2 or n-1!=10*no or pg!=81 or nm!=450 or abs(dt-.0001)>1e-14:raise ValueError('UNSUPPORTED_B4_LAYOUT')
        def get(length,shape=None):
            data=np.frombuffer(f.read(length*8),dtype='<f8').copy()
            if len(data)!=length:raise ValueError('TRUNCATED_B4')
            return data if shape is None else data.reshape(shape,order='F')
        true=get(31);params=get(pg);legacy_model=get(nm);ml=get(10);mt=get(10);x0=get(14)
        times=get(n);reference=get(n);outer_speed=get(no);noise=get(14*n,(n,14));load=get(n)
        truecap=get(3*n,(n,3));received=get(3*n,(n,3));friction=get(3*n,(n,3))
        starts=np.frombuffer(f.read(4*nw),dtype='<u4').copy()
        if len(starts)!=nw or f.read(1):raise ValueError('B4_WINDOW_OR_TRAILING_DATA')
    return dict(n=n,no=no,substeps=sub,dt=dt,true=true,params=params,legacy_model=legacy_model,
        ml=ml,mt=mt,x0=x0,times=times,reference=reference,outer_speed=outer_speed,noise=noise,
        load=load,true_capacity=truecap,received_capacity=received,friction=friction,starts=starts,
        source=str(path),source_sha256=sha(path),old_450_cache_for_audit_only=True)


def task_from_b4(source,name='B4_SOFTWARE_REGRESSION_ONLY',temperature_C=20):
    speed=np.r_[np.repeat(source['outer_speed'],10),0.]
    fields=dict(times=source['times'],reference=source['reference'],reference_speed=speed,
        noise=source['noise'],load=source['load'],true_capacity=source['true_capacity'],
        received_capacity=source['received_capacity'],temperatures_C=np.full((source['n'],3),temperature_C),
        initial_state=source['x0'])
    digest=hashlib.sha256(b''.join(np.asarray(v,dtype='<f8').tobytes(order='C') for v in fields.values())).hexdigest()
    return Task(name,**fields,content_sha256=digest)


def linear_map(Rs,Ld,Lq,psi,pole_pairs,label):
    # This entire analytic map is a software stand-in for old Mf only.
    return CoenergyMap([(1,0,0,'cos'),(2,0,0,'cos'),(0,2,0,'cos')],
        [[psi, .5*Ld, .5*Lq]],[20],[0,0],[1,1],
        dict(id_A=[-200,200],iq_A=[-200,200],temperature_C=[20,20],omega_rad_s=[-10000,10000],
             dq_norm_max_A=250,minimum_differential_inductance_H=0),pole_pairs,Rs,
        metadata=dict(evidence='EXACT_ANALYTIC_OLD_MF_SOFTWARE_STAND_IN',label=label,
                      real_FEA_dynamic_map=False))
