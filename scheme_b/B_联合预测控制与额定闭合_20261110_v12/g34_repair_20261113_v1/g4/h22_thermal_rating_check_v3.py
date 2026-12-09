"""Prospective continuous-operation thermal screen; reuse geometry, not old heating data."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import G2, guard, read, utc
from h22_initial_protocol_v1 import H
from h22_rated_acceptance_v2 import REFINED_PLAN as PLAN
from g4_native_queue_runner_v3 import check_sources, source, write_new

W,D,L,F_END=.0066,.012,(.18,.175),.35/.71
GEO=G2/'geometric_export_AH.json'
R20=read(GEO)['Rs_phase_20C_ohm']
R_MULT, AC_MULT, ALPHA=1.10,1.15,.00393
MODELS=[
    dict(name='legacy_air_boundary',k_pack=.4,h_active=480.,h_end=30.,g_sh=35.,g_jacket=24.,boundary_C=40.,end_returns_to='stator'),
    dict(name='liquid_jacket_only',k_pack=.4,h_active=480.,h_end=30.,g_sh=35.,g_jacket=100.,boundary_C=45.,end_returns_to='stator'),
    dict(name='jacket_and_end_conduction_A',k_pack=.65,h_active=600.,h_end=85.,g_sh=55.,g_jacket=80.,boundary_C=45.,end_returns_to='stator'),
    dict(name='jacket_with_potted_endcaps_B',k_pack=.8,h_active=650.,h_end=120.,g_sh=65.,g_jacket=100.,boundary_C=45.,end_returns_to='housing')]
MOTOR_TEMP_LIMIT=115.0


def cell_pack(spacing,depth,k,h):
    nx,ny=math.ceil(W/spacing),math.ceil(D/spacing)
    dx,dy=W/nx,D/ny;n=nx*ny
    M=lil_matrix((n,n)); bd=np.zeros(n); multiplier=24.
    gx=multiplier*k*depth*dy/dx; gy=multiplier*k*depth*dx/dy
    bx=multiplier*depth*dy/(dx/(2*k)+1/h)
    by=multiplier*depth*dx/(dy/(2*k)+1/h)
    for i in range(nx):
        for j in range(ny):
            idx=i*ny+j
            if i+1<nx:
                M[idx,idx]+=gx;M[idx+ny,idx+ny]+=gx;M[idx,idx+ny]-=gx;M[idx+ny,idx]-=gx
            if j+1<ny:
                M[idx,idx]+=gy;M[idx+1,idx+1]+=gy;M[idx,idx+1]-=gy;M[idx+1,idx]-=gy
            bd[idx]=(bx if i in (0,nx-1) else 0)+(by if j in (0,ny-1) else 0)
            M[idx,idx]+=bd[idx]
    assert (bd>=0).all() and bd.sum()>0
    return M.tocsc(),bd


def modes(a,h,k,n):
    b=h*a/k
    x=np.array([brentq(lambda z:z*np.tan(z)-b,j*math.pi+1e-11,j*math.pi+math.pi/2-1e-11) for j in range(n)])
    m=x/a
    coeff=(2*np.sin(x)/m)/(a+np.sin(2*x)/(2*m))
    return m,coeff


def pack_center_spectral(P,L0,k,h,n=80):
    mx,cx=modes(W/2,h,k,n);my,cy=modes(D/2,h,k,n)
    density=P/(24*W*D*L0)
    return float(density/k*np.sum(cx[:,None]*cy[None,:]/(mx[:,None]**2+my[None,:]**2)))


def pass_model(model,Ipeak,noncu,placement,spacing):
    k=model['k_pack']; hs=(model['h_active'],model['h_end'])
    jc=model['g_jacket']; T0=model['boundary_C']
    sh=model['g_sh']; sr=4.;rh=3.
    dissip_stator,dissip_rotor,mech=noncu
    # Bound the winding resistance by the originally modelled 120 C endpoint.
    # Every phase and torque-source treatment stays explicit; this excludes inverter losses.
    R_hot=R20*R_MULT*AC_MULT*(1+ALPHA*(120.-20.))
    cu=1.5*R_hot*Ipeak**2
    p=(cu*(1-F_END)/3,cu*F_END/3)
    nodes=[0,0 if model['end_returns_to']=='stator' else 2]
    out=np.array([dissip_stator,dissip_rotor,0.],float)
    out[1 if placement=='rotor' else 2]+=mech
    for row,n in zip(p,nodes,strict=True):
        out[n]+=3*row
    K=np.array([[sr+sh,-sr,-sh],[-sr,sr+rh,-rh],[-sh,-rh,sh+rh+jc]],float)
    ext=np.linalg.solve(K,out)
    assert ext.min()>=0 and np.max(abs(K@ext-out))<1e-10
    assert abs(jc*ext[2]-out.sum())<1e-8
    coils=[]
    for i,(length,h,pow,ref) in enumerate(zip(L,hs,p,nodes,strict=True)):
        local_K,bd=cell_pack(spacing,length,k,h)
        uniform=np.full(len(bd),pow/len(bd))
        d=spsolve(local_K,uniform)
        assert d.min()>0 and abs(np.dot(bd,d)-pow)<1e-6
        assert np.max(abs(local_K@d-uniform))<1e-7
        independent=pack_center_spectral(pow,length,k,h)
        warm=T0+ext[ref]
        coils.append(dict(pack='active' if i==0 else 'end',reference_node=ref,
                          cell_hotspot_C=warm+float(d.max()),spectral_hotspot_C=warm+independent,
                          independent_temperature_delta_C=abs(independent-float(d.max())),
                          power_one_phase_W=pow,boundary_power_balance_W=float(abs(np.dot(bd,d)-pow))))
    ext_temperature=(ext+T0).tolist()
    hot=float(max(ext_temperature+[row['cell_hotspot_C'] for row in coils]))
    return dict(grid_spacing_m=spacing,mechanical_source_deposited_at=placement,external_temperature_C=ext_temperature,
        winding_active_end=coils,copper_at_120_plus_allowances_W=cu,all_modeled_motor_loss_W=float(out.sum()),
        min_ideal_waterflow_L_per_min_at_5K_rise=float(out.sum()*60/(4180*5)),
        max_motor_temperature_C=hot,margin_to_115C=115-hot,conditional_temperature_pass=hot<=MOTOR_TEMP_LIMIT,
        actual_cooling_or_unit_efficiency_identified=False)


def solve_all(Ipeak,noncu):
    records=[]
    for item in MODELS:
        cases=[]
        for location in ('rotor','housing'):
            coarse=pass_model(item,Ipeak,noncu,location,.0006)
            fine=pass_model(item,Ipeak,noncu,location,.0003)
            delta=abs(fine['max_motor_temperature_C']-coarse['max_motor_temperature_C'])
            spec=max(v['independent_temperature_delta_C'] for v in fine['winding_active_end'])
            assert delta<1. and spec<1.
            cases.append(dict(coarse=coarse,fine=fine,coarse_fine_delta_C=delta,spectral_delta_C=spec))
        records.append(dict(thermal_boundary=item,mechanical_placement_cases=cases,
                        worst_hotspot_C=max(r['fine']['max_motor_temperature_C'] for r in cases),
                        conditional_115C_pass=all(r['fine']['conditional_temperature_pass'] for r in cases)))
    return records


def thermal_preflight():
    guard()
    plan=read(PLAN); check_sources([plan['h22_target'],source(GEO)])
    peak=math.hypot(*plan['selected_current_dq_A'])
    bounds=[400.,80.,130.]
    checks=solve_all(peak,bounds)
    out=H/'h22_continuous_thermal_q102_preflight_20261119i.json'
    write_new(out,dict(schema='B_H22_CONTINUOUS_THERMAL_DESIGN_BEFORE_NATIVE_OUTCOMES_V1',utc=utc(),
        declared_fixed_design_cooling_variants=MODELS,design_temperature_limit_C=MOTOR_TEMP_LIMIT,
        temporary_placeholder_losses_not_a_measured_upper_bound_W=bounds,selected_phase_peak_A=peak,
        copper_hot_endpoint_C=120.,geometric_copper_multiplier=R_MULT,ac_copper_multiplier=AC_MULT,
        source_files=[source(Path(__file__)),source(PLAN),source(GEO)],
        tests=checks,real_native_heat_sources_not_yet_used=True,
        continuous_22kW_conditional_rating_pass=False,real_continuous_rating_pass=False,G4_pass=False))
    guard()
    print('H22_HEAT_STRESS_BUDGET',[round(v['worst_hotspot_C'],3) for v in checks],out,flush=True)


def thermal_from_native(em_summary,path):
    guard()
    prior=read(H/'h22_continuous_thermal_q102_preflight_20261119i.json')
    check_sources(prior['source_files'])
    assert prior['declared_fixed_design_cooling_variants']==MODELS
    verify=read(em_summary)
    check_sources([verify['plan']])
    assert verify['plan']==source(PLAN)
    assert verify['finite_electromagnetic_rating_pass'] and len(verify['actual_completed_cases'])==5
    assert all(verify['gates'].values())
    p=read(PLAN)
    t=read(p['h22_target']['path'])
    friction=t['raw_shaft_screen']['mechanical_assumption_W']
    cases=[r['readback']['case'] for r in verify['actual_completed_cases']]
    stat=1.05*max(r['samples']['stator_core_W']['maximum'] for r in cases)
    rotor=1.05*max(r['samples']['rotor_core_W']['maximum']+r['samples']['PM_eddy_W']['maximum'] for r in cases)
    assert min(stat,rotor)>0
    for r in cases:
        check_sources([r[k] for k in ('raw_waveform','native_axes','native_project','worker_result','watchdog_result')])
    pk=math.hypot(*p['selected_current_dq_A'])
    assert pk==prior['selected_phase_peak_A']
    assessed=solve_all(pk,[stat,rotor,friction])
    chosen=[m for m in assessed if m['conditional_115C_pass']]
    result=dict(schema='B_H22_CONDITIONAL_S1_NUMERICAL_SOURCE_ENVELOPE_V1',utc=utc(),
        source=source(em_summary),preregistered_thermal_conditions=source(H/'h22_continuous_thermal_q102_preflight_20261119i.json'),
        sampled_peak_source_padded_5percent_W=dict(stator=stat,rotor_PM=rotor,friction_allowance=friction),
        selected_current_dq_A=p['selected_current_dq_A'],temperature_limit_C=115.,evidence_scope=
        'Continuous fixed-current operation, cold start at named coolant/ambient. Finite five native EM witnesses. '
        'Envelope uses sampled maxima; a simulation hypothesis, not identification of global loss bounds or actual convection.',
        rows=assessed,conditional_cooling_choices=[m['thermal_boundary']['name'] for m in chosen],
        joint_22kW_conditional_numerical_point_pass=bool(chosen),actual_cooling_measured=False,
        real_continuous_rating_pass=False,G4_pass=False)
    write_new(path,result)
    guard()
    print('H22_CONTINUOUS_NUMERICAL_THERMAL',result['joint_22kW_conditional_numerical_point_pass'],path,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--electromagnetic-summary',type=Path);parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    if a.preflight:thermal_preflight()
    else:thermal_from_native(a.electromagnetic_summary,a.output)
