"""Add the verified mechanical dead-zone law to the signed coenergy/loss native core."""
import argparse
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

from g4_cpp_common import D34, HERE, EVIDENCE, ROOT, guard, read, sha, utc, write_new
from g4_signed_cycle_run_v1 import SignedCycleBackend, D, OUTER, CURRENT, TaskABI, TraceABI, array, ct, ptr, public_frame
from g4_signed_loss_backend_v1 import NativeSignedLossPlant
from g4_signed_loss_regression_v1 import fixture, synthetic, plant
from h22_fullsuite_new_location_v1 import NEW,PLAN,LAYOUT

CP_PARENT=EVIDENCE/'g4_signed_cycle_build_20261118a_compile_receipt.json'
OUT=NEW/'S_release'/'contact_port_v1'


def source(path):
    return dict(path=str(path),sha256=sha(path))


def swap(text,a,b):
    assert text.count(a)==1,(a,text.count(a))
    return text.replace(a,b)


def link_build():
    guard()
    configuration=read(PLAN)
    assert not configuration['G4_pass'] and configuration['actual_geometric_placement']['angle_clockwise_deg']==[0,120,240]
    x=read(CP_PARENT)
    assert x['actual_exit_code']==0 and sha(x['dll'])==x['dll_sha256']
    assert sha(x['generated']['path'])==x['generated']['sha256']
    src=Path(x['source_signed_receipt']['path'])
    assert sha(src)==x['source_signed_receipt']['sha256']
    p=read(src)
    assert p['actual_exit_code']==0 and all(sha(path)==h for path,h in p['sources'].items())
    assert not OUT.exists()
    OUT.mkdir()
    original={Path(path).name:Path(path) for path in p['sources']}
    original['g4_signed_cycle.cpp']=Path(x['generated']['path'])
    names=(
        'g4_signed_cycle.cpp','g4_fast_helpers_signed_v1.cpp','g4_regression_signed_v1.cpp',
        'g4_dissipative_signed_v1.cpp','g4_backend_fast_v1.cpp','g4_backend.h','g4_signed_loss_kernel_v1.h')
    saved=[]
    for name in names:
        old=original[name]
        new=OUT/name
        code=old.read_text(encoding='utf-8')
        if name=='g4_backend_fast_v1.cpp':
            code=swap(code,'struct Plant {Map m[3];double p[18];};','struct Plant {Map m[3];double p[18], gap[3];};')
            code=swap(code,'memcpy(q->p,p,18*sizeof(double));return q;',
                    'memcpy(q->p,p,18*sizeof(double));memset(q->gap,0,3*sizeof(double));return q;')
            code=swap(code,
                '  double rel=q[0]/N-x[12],dv=q[1]/N-x[13],tau=k*rel+c*dv,em[21];',
                '  double rel=q[0]/N-x[12],dv=q[1]/N-x[13],tau=k*rel+c*dv,em[21];\n'
                '  double deflection=rel,contact_dissipation=c*dv*dv;\n'
                '  const double half=p->gap[j];\n'
                '  if(half>0.){\n'
                '    if(fabs(rel)<=half){deflection=0.;tau=0.;contact_dissipation=0.;}\n'
                '    else{\n'
                '      const double flank=rel>0.?1.:-1.;\n'
                '      deflection=rel-flank*half;\n'
                '      tau=flank*fmax(0.,flank*(k*deflection+c*dv));\n'
                '      contact_dissipation=(tau-k*deflection)*dv;\n'
                '    }\n'
                '  }')
            code=swap(code,'.5*k*rel*rel;viscous+=bj*q[1]*q[1]+c*dv*dv;',
                '.5*k*deflection*deflection;viscous+=bj*q[1]*q[1]+contact_dissipation;')
        if name=='g4_signed_cycle.cpp':
            code+='''
// Called only while binding a plant, not during an experiment update.
extern "C" G4_API int g4_h22_apply_contact_geometry(void*ptr0,const double*gap){
    error_text[0]=0;
    if(!ptr0 || !finite_array(gap,3))return error("INVALID_H22_CONTACT_FACTORY_INPUT");
    for(int j=0;j<3;j++)if(gap[j]<0. || gap[j]>.002)return error("INVALID_H22_CONTACT_HALF_GAP");
    LossPlant*p=(LossPlant*)ptr0;
    memcpy(p->base.gap,gap,3*sizeof(double));return 0;
}
'''
        with new.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(code)
        saved.append(dict(old=source(old),new=source(new)))
    compiler=Path(x['command'][0]);assert compiler.is_file()
    args=[str(compiler),'c++','-std=c++17','-shared','-target','x86_64-windows-gnu','-O2',
          '-fno-fast-math','-ffp-contract=off','-fno-exceptions','-fno-rtti','-nostdlib++',
          '-I',str(OUT),str(OUT/'g4_signed_cycle.cpp'),'-o',str(OUT/'g4_h22_contact_cycle.dll')]
    start=time.monotonic()
    code=subprocess.run(args,cwd=OUT,env=dict(os.environ),capture_output=True,timeout=300,
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    log=OUT/'compile.log'
    log.write_bytes(code.stdout+code.stderr)
    dll=OUT/'g4_h22_contact_cycle.dll'
    receipt=OUT/'compile_receipt.json'
    write_new(receipt,dict(utc=utc(),status='H22_SIGNED_CONTACT_PORT_COMPILE',compile_args=args,
        actual_exit_code=code.returncode,elapsed_s=time.monotonic()-start,
        dll=source(dll) if dll.exists() else None,compiler=source(compiler),log=source(log),
        original_cycle_receipt=source(CP_PARENT),original_signed_receipt=source(src),
        saved_sources=saved,physical_domain_or_formal_S_released=False,G4_pass=False))
    if code.returncode:raise RuntimeError(code.stderr.decode(errors='replace'))
    guard()
    return dll,Path(x['dll']),receipt


def binding(port,native,gap):
    f=port.lib.g4_h22_apply_contact_geometry
    f.argtypes=[ct.c_void_p,D];f.restype=ct.c_int
    values=array(gap,(3,));port.check(f(native.handle,ptr(values)))


def independent_torque(x,m,g):
    j=x[:12].reshape(3,4)
    a=j[:,0]/m.N-x[12]
    v=j[:,1]/m.N-x[13]
    f=np.sign(a)
    penetration=f*np.maximum(np.abs(a)-g,0.)
    force=np.where(np.abs(a)<=g,0.,f*np.maximum(0.,f*(m.k*penetration+m.c*v)))
    diss=(force-m.k*penetration)*v
    return force,diss


def check_port(dll,old_dll,receipt):
    guard()
    back=SignedCycleBackend(dll);orig=SignedCycleBackend(old_dll)
    loss,coef=fixture()
    m=plant(synthetic())
    assert tuple(m.N)==(600.,600.,600.)
    gear=read(LAYOUT)
    assert gear['geometric_pre_design_pass'] and gear['mechanical_screen']['total_ratio']==600
    total=gear['mesh_and_backlash']['bounded_total_reversal_travel_deg']
    g=np.array([math.radians(total)/2]*3)
    flank=NativeSignedLossPlant(back,m,[loss]*3)
    before=NativeSignedLossPlant(orig,m,[loss]*3)
    T=np.full(3,72.)
    u=np.array([[.1,6],[.2,5.],[-.1,4]])
    x=np.array([.01,30.,.1,5., .012,-31.,-.4,-4., -.008,.3,.5,3.,0.,.01])
    d,ledger=flank.rhs(x,u,200.,T)
    d0,ledger0=before.rhs(x,u,200.,T)
    assert np.array_equal(d,d0) and ledger==ledger0
    assert np.array_equal(flank.step(x,u,200.,T),before.step(x,u,200.,T))
    binding(back,flank,g)
    scenarios=[]
    for i in range(3):
        for fraction in (.45,1.15,2.3,-.6,-1.4,-2.5):
            y=x.copy()
            y[4*i]=fraction*g[i]*m.N[i]
            update,data=flank.rhs(y,u,200.,T)
            expected,amp=independent_torque(y,m,g)
            assert np.max(abs(data['actual_branch_torque_Nm']-expected))<1e-7
            assert min(amp)>=-1e-8
            k=1e-9
            e0=flank.rhs(y-k*update,u,200.,T)[1]['energy_J']
            e1=flank.rhs(y+k*update,u,200.,T)[1]['energy_J']
            power=data['electrical_W']-data['copper_W']-data['viscous_W']-data['load_power_W']-data['total_noncopper_W']
            rate=(e1-e0)/(2*k)
            delta=abs(rate-power)
            assert delta<=3e-4
            scenarios.append(dict(channel=i+1,relative_angle_fraction_of_half_gap=fraction,
                case_torque=float(expected[i]),power_check_difference_W=delta))
    try:binding(back,flank,[-.01,0.,0.])
    except ValueError as error:assert 'INVALID_H22_CONTACT_HALF_GAP' in str(error)
    else:raise RuntimeError('Negative contact gap was accepted.')

    # Software fixture only: a short cycle with new backlash. Checks real
    # compiled ABI, causal frame fields, and actual reconstructed branch torque.
    n=31; ncycle=(n-1)//10
    tm=np.tile(T,(n,1)); ref=np.zeros(n); sp=np.zeros(n);no=np.zeros((n,14))
    ld=np.full(n,200.); cp=np.full((n,3),80.);frames=[]
    start=x.copy();start[0]=1.1*g[0]*m.N[0];start[4]=-1.2*g[1]*m.N[1]
    a=TaskABI(n,1,.0001,ptr(ref),ptr(sp),ptr(no),ptr(ld),ptr(cp),ptr(cp),ptr(tm),ptr(tm),ptr(None),ptr(start))
    @OUTER
    def outer(y,r,c,out,ctx):
        f=public_frame(np.ctypeslib.as_array(y,(14,)),np.ctypeslib.as_array(r,(2,)),np.ctypeslib.as_array(c,(3,)))
        frames.append((list(f),[np.asarray(f[k]).size for k in f]))
        np.ctypeslib.as_array(out,(3,))[:]=0.;return 0
    @CURRENT
    def current(raw,iq,dt,bus,out,ctx):
        np.ctypeslib.as_array(out,(6,))[:]=0.
        return 0
    states=np.zeros((n,14));data=np.zeros((n-1,27));req=np.zeros((n-1,3));app=np.zeros_like(req);voltage=np.zeros((n-1,3,2))
    cy=np.full(ncycle,np.nan)
    trace=TraceABI(ptr(states),ptr(data),ptr(req),ptr(app),ptr(voltage),0,0,-1)
    back.check(back.lib.g4_loss_run_timed(flank.handle,ct.byref(a),outer,current,None,ct.byref(trace),ptr(cy),ncycle))
    assert trace.completed_states==n and trace.completed_steps==n-1
    assert len(frames)==ncycle and all(set(k)=={'raw14','reference2','received3'} and sorted(sh)==[2,3,14] for k,sh in frames)
    error=max(float(abs(independent_torque(states[idx],m,g)[0]-data[idx,:3]).max()) for idx in range(n-1))
    assert error<1e-6
    assert np.all(np.isfinite(cy)) and np.min(cy)>=0.
    out=OUT/'contact_software_only_proof.json'
    write_new(out,dict(schema='H22_SIGNED_CONTACT_NATIVE_ABI_TEST_V1',utc=utc(),compiled=source(receipt),
        inlet_assembly=source(LAYOUT),fixture='analytical independent motor and loss grid; not H22 field evidence',
        branches_zero_gap_bitwise_equal_to_parent=True,case_scenarios=scenarios,compiled_full_cycle_fixture_steps=n-1,
        cycle_branch_torque_reconstruction_max_error_Nm=error,public_widths_unchanged=[14,2,3],
        new_S_cases_evaluated=0,S_release=False,real_continuous_rating_pass=False,G4_pass=False))
    flank.close();before.close()
    guard()
    print('H22_NEW_GEAR_DQ_ABI_SOFTWARE_CHECK_PASSED',out,'maxNm',error,flush=True)


if __name__=='__main__':
    checks=link_build()
    check_port(*checks)
