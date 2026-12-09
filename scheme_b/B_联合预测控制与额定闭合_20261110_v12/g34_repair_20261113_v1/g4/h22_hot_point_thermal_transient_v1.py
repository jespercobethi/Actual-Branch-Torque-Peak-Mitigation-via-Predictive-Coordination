"""Provisional continuous temperature trajectories driven by a verified H22 hot witness."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import block_diag, csc_matrix, diags, lil_matrix
from scipy.sparse.linalg import splu

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from h22_initial_protocol_v1 import H
from h22_thermal_rating_check_v3 import (
    W,D,L,F_END,ALPHA,R20,R_MULT,AC_MULT,MODELS,GEO,cell_pack,pass_model,solve_all)
from g4_native_queue_runner_v3 import check_sources, source, write_new


def full_network(separation,model,Ipeak,loss_tuple,mechanical_node):
    # The three phases have equal RMS under this test. Their nodes have identical
    # temperatures, so collapse equal-phase packs, scaling C/G/P by exactly 3.
    define=[cell_pack(separation,depth,model['k_pack'],cond) for depth,cond in
            zip(L,(model['h_active'],model['h_end']),strict=True)]
    counts=[len(bd) for _,bd in define];cut=sum(counts);total=cut+3
    K=block_diag([3.*define[0][0],3.*define[1][0],csc_matrix((3,3))],format='lil')
    s0=0
    cu=1.5*R20*(1+ALPHA*100.)*R_MULT*AC_MULT*Ipeak**2
    powers=np.zeros(total)
    capacity=[]
    for depth,(old,boundary),n,frac,node in zip(L,define,counts,(1-F_END,F_END),(0,2),strict=True):
        bt=3.*boundary
        sl=slice(s0,s0+n)
        K[sl,cut+node]=-bt[:,None]
        K[cut+node,sl]=-bt[None,:]
        K[cut+node,cut+node]+=bt.sum()
        powers[sl]=cu*frac/n
        k_vol=0.5*8960*385+0.5*1200*1100
        capacity.extend([3*24*W*D*depth*k_vol/n]*n)
        s0+=n
    for a,b,cond in ((0,1,4.),(0,2,model['g_sh']),(1,2,3.)):
        a+=cut;b+=cut
        K[a,a]+=cond;K[b,b]+=cond;K[a,b]-=cond;K[b,a]-=cond
    K[-1,-1]+=model['g_jacket']
    powers[cut:cut+2]+=loss_tuple[:2]
    powers[cut+mechanical_node]+=loss_tuple[-1]
    geom=read(GEO)
    C=np.r_[capacity,geom['stator_steel_mass_kg']*460,
                   (geom['rotor_steel_mass_kg']+geom['magnet_mass_kg'])*460,12000.]
    assert min(C)>0 and abs(powers.sum()-sum(loss_tuple)-cu)<1e-8
    K=K.tocsc()
    return K,C,powers


def run_decay(model,ipk,heat,spacing,dt,seconds,source_node):
    k,c,p=full_network(spacing,model,ipk,heat,source_node)
    coolant=model['boundary_C']
    # Constant-source upper model. The copper bound at 120 C was already checked
    # by the cold-start steady solution. No interpolation of physical materials.
    ss=splu(k).solve(p)
    assert ss.min()>=0 and abs(ss[-1]*model['g_jacket']-p.sum())<1e-7
    cstep=c/dt
    lu=splu(k+diags(cstep))
    # Two initial conditions in the same system, including a separate hot restart.
    resp=np.column_stack((np.zeros_like(c),np.full_like(c,100.-coolant)))
    peak=resp.max(axis=0)+coolant;when=np.zeros(2)
    table=[]
    last_err=np.zeros(2)
    for i in range(1,round(seconds/dt)+1):
        temp=lu.solve(resp*cstep[:,None]+p[:,None])
        if np.any(temp < -1e-8):raise RuntimeError('conditional graph lost positivity')
        updated=temp.max(axis=0)+coolant
        idx=updated>peak
        peak=np.maximum(peak,updated)
        when[idx]=i*dt
        last_err=(np.max(abs(temp-ss[:,None]),axis=0))
        resp=temp
        if i%round(60/dt)==0:
            table.append(dict(time_s=i*dt,max_C=updated.tolist()))
    return dict(dt_s=dt,spacing_m=spacing,simulated_s=seconds,nodal_count=len(c),power_sum_W=float(p.sum()),
        cold_start_and_uniform_100C_start_peak_C=peak.tolist(),peak_time_s=when.tolist(),
        steady_max_C=float(ss.max()+coolant),final_distance_from_steady_C=last_err.tolist(),minute_series=table)


def main(case,out):
    guard()
    q=read(case)
    assert q['conditional_22kW_point_on_charged_shaft_screen'] and not q['real_continuous_rating_pass']
    c=q['case'];assert c['rpm']==1160 and c['temperature_C']==120 and c['id_A']==-52 and c['iq_A']==102
    check_sources([c[key] for key in ('raw_waveform','native_axes','native_project','worker_result','watchdog_result')])
    stat=1.05*c['samples']['stator_core_W']['maximum']
    rotor=1.05*sum(c['samples'][key]['maximum'] for key in ('rotor_core_W','PM_eddy_W'))
    mech=q['test_conditions']['mechanical_allowance_W']
    ipk=math.hypot(c['id_A'],c['iq_A'])
    heat=(stat,rotor,mech); checks=solve_all(ipk,heat)
    B=MODELS[-1]
    sims=[]
    for source_node in (1,2):
        coarse=run_decay(B,ipk,heat,.0006,2.,14400,source_node)
        fine=run_decay(B,ipk,heat,.0003,1.,14400,source_node)
        ss=next(item['fine']['max_motor_temperature_C'] for item in checks[-1]['mechanical_placement_cases']
                if item['fine']['mechanical_source_deposited_at']==('rotor' if source_node==1 else 'housing'))
        assert abs(fine['steady_max_C']-ss)<1e-6
        delta=abs(np.array(fine['cold_start_and_uniform_100C_start_peak_C'])-coarse['cold_start_and_uniform_100C_start_peak_C'])
        assert max(delta)<1.
        sims.append(dict(source_node='rotor' if source_node==1 else 'housing',coarse=coarse,fine=fine,
                         mesh_and_timestep_peak_delta_C=delta.tolist()))
    peak=max(max(x['fine']['cold_start_and_uniform_100C_start_peak_C']) for x in sims)
    assert out.resolve().parent==H.resolve()
    write_new(out,dict(schema='B_H22_HOT_NATIVE_POINT_COOLING_TRANSIENT_V1',utc=utc(),native_hot_point=source(case),
        measured_only_in_simulation=True,heat_input_from_finite_native_samples_W=list(heat),source_pad=1.05,
        transient_bound_assumptions=B,steady_cooling_options=checks,constant_envelope_thermal_transients=sims,
        worst_peak_for_two_simulated_start_states_C=peak,temperature_115C_hypothesis_screen_pass=peak<=115.,
        numerical_CONTINUOUS_rated_gate_with_cold_and_mesh_fields_not_yet_released=True,
        real_continuous_rating_pass=False,G4_pass=False))
    guard()
    print('H22_CONDITIONAL_HOT_POINT_HEAT',[(d['thermal_boundary']['name'],d['worst_hotspot_C']) for d in checks],peak,out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--case',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    main(a.case,a.out)
