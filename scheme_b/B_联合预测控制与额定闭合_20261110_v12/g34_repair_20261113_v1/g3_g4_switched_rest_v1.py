"""Independent 6 s/54 s affine comparison with a nonzero standby source."""
import argparse
import json
from pathlib import Path

from g3_g4_rest_heat_margin_v1 import EXTRA_EXT_W, RESERVE_C, WITNESS_REST_A, src
from g34_common import R34, guard, read, sha, utc
from g3_envelopes import symmetric
import g3_thermal_model_v2 as thermal
import numpy as np
from scipy.linalg import eigh
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve


def solve(k, c, power_on, power_rest, step, *, on=6., off=54., ambient=40., hot=100.):
    croot = np.sqrt(c); invroot = 1/croot
    normalized = (diags(invroot)@k@diags(invroot)).toarray()
    offdiag=k-diags(k.diagonal())
    assert (k.sum(axis=1).A.ravel()>=-1e-9).all() and offdiag.data.max()<=0
    eig, vec = eigh(normalized, driver='evd')
    eig_error=float(np.max(abs(normalized@vec-vec*eig[None,:])))
    assert eig[0]>0 and eig_error<1e-8
    on_equilibrium=spsolve(k,power_on); off_equilibrium=spsolve(k,power_rest)
    eq_err=float(max(np.max(abs(k@on_equilibrium-power_on)),np.max(abs(k@off_equilibrium-power_rest))))
    assert eq_err<1e-6 and min(on_equilibrium.min(),off_equilibrium.min())>=-1e-8
    on_modal=vec.T@(croot*on_equilibrium); off_modal=vec.T@(croot*off_equilibrium)
    uniform=vec.T@(croot*(hot-ambient)); physical=invroot[:,None]*vec
    n_on=round(on/step);n_off=round(off/step)
    assert n_on*step==on and n_off*step==off

    def compare(averager):
        if averager=='exact':
            one_step=np.exp(-eig*step)
            dr_on=-np.expm1(-eig*on);dr_off=-np.expm1(-eig*off)
            d_period=-np.expm1(-eig*(on+off))
        else:
            lr=-np.log1p(step*eig)
            one_step=np.exp(lr)
            dr_on=-np.expm1(n_on*lr);dr_off=-np.expm1(n_off*lr)
            d_period=-np.expm1((n_on+n_off)*lr)
        periodic0=((1-dr_off)*dr_on*on_modal+dr_off*off_modal)/d_period

        def evolve(initial):
            on_path=on_modal[:,None]+(initial-on_modal)[:,None]*one_step[:,None]**np.arange(n_on+1)
            rest_path=off_modal[:,None]+(on_path[:,-1]-off_modal)[:,None]*one_step[:,None]**np.arange(n_off+1)
            return physical@on_path,physical@rest_path

        periodic=evolve(periodic0); from_hot=evolve(uniform)
        residual=float(np.max(abs(periodic[0][:,0]-periodic[1][:,-1])))
        assert residual<1e-7
        return periodic,from_hot,residual

    periodic, first, cyc_error=compare('exact'); be_periodic, be_first, _=compare('BE')
    be_error=max(max(float(np.max(abs(a-b))) for a,b in zip(periodic,be_periodic)),
                 max(float(np.max(abs(a-b))) for a,b in zip(first,be_first)))
    rate=np.array([np.max(power_on/c),np.max(power_rest/c)])
    end_margin=float((hot-ambient)-first[1][:,-1].max())
    upper_p=float(ambient+max(float(v.max())+dr*step for v,dr in zip(periodic,rate)))
    upper_first=float(ambient+max(float(v.max())+dr*step for v,dr in zip(first,rate)))
    # K is dissipative and cooperative. If x(60)<=x(0) componentwise from hot,
    # all later trajectories at a given phase are bounded by the first cycle.
    if end_margin>1e-6:
        upper=upper_first
    else:
        upper=upper_p+max(0.,float(((hot-ambient)-periodic[0][:,0]).max()))
    return dict(step_s=step,intersample_padding_by_segment_C=(rate*step).tolist(),
        hot_sampled_first_cycle_max_C=ambient+max(float(v.max()) for v in first),
        periodic_max_upper_C=upper_p,uniform_hot_first_cycle_upper_C=upper_first,
        hot_all_cycles_upper_C=upper,first_cycle_end_below_uniform_initial_by_C=end_margin,
        first_cycle_dominates_all_later_cycles=end_margin>1e-6,eigen_residual=eig_error,
        periodic_residual_C=cyc_error,BE_vs_exact_max_trajectory_difference_C=be_error,
        thermal_steady_residual=eq_err)


def main(screen_path, conservative_path, output):
    guard()
    data=read(screen_path); prev=read(conservative_path)
    assert prev['input_screen']==src(screen_path)
    assert prev['extra_external_W']==EXTRA_EXT_W.tolist() and prev['off_abs_phase_current_envelope_A']==WITNESS_REST_A
    assert data['all_sampled_source_screens_pass'] and prev['schema']=='B_G3_G4_CONDITIONAL_REST_HEAT_MARGIN_V1'
    for key in ('source_audit','protocol','thermal_model'):
        assert sha(data[key]['path'])==data[key]['sha256']
    limit=data['limit_C']; cool=data['cooling_multiplier']; results=[]
    assert (data['on_s'],data['off_zero_loss_s'],data['ambient_C'],data['hot_start_C'],limit)==(6,54,40,100,120)
    for motor in data['motor_results']:
        records=[]
        for spacing in (.0006,.0003):
            net=thermal.Network(spacing,cool)
            a2_copper=net.copper(np.ones(3))*data['resistance_ratio']*(1+thermal.ALPHA*(limit-20))
            on=a2_copper*data['phase_current_envelope_A']**2
            off=a2_copper*WITNESS_REST_A**2
            on[-3:]+=[motor['simulated_external_sources_W'][key] for key in ('stator','rotor_and_magnet','housing')]
            off[-3:]+=EXTRA_EXT_W
            k,c,on_reduced=symmetric(net,on)
            _,_,off_reduced=symmetric(net,off)
            samples=[solve(k,c,on_reduced,off_reduced,step) for step in (.5,.25)]
            err=float(abs(samples[0]['hot_all_cycles_upper_C']-samples[1]['hot_all_cycles_upper_C']))
            records.append(dict(spacing_m=spacing, nodes=len(c),samples=samples,time_delta_C=err,
                copper_rest_total_W=float(off[:-3].sum()),
                maximum_checked_hot_all_cycles_upper_C=max(row['hot_all_cycles_upper_C'] for row in samples),
                numerical_checks_pass=err<=1 and all(s['BE_vs_exact_max_trajectory_difference_C']<=1 for s in samples)))
        spatial=float(abs(records[0]['maximum_checked_hot_all_cycles_upper_C']-records[1]['maximum_checked_hot_all_cycles_upper_C']))
        hot=max(row['maximum_checked_hot_all_cycles_upper_C'] for row in records)
        result=dict(tilt_deg=motor['tilt_deg'],all_cycles_temperature_bound_C=hot,
                    margin_to_assumed_limit_C=limit-hot,grid_comparison_C=spatial,details=records,
                    specified_condition_pass=(spatial<=1 and all(row['numerical_checks_pass'] for row in records)
                                              and hot<=limit-RESERVE_C))
        results.append(result)
        print(f"SWITCHED_WITNESS V{motor['tilt_deg']} {hot:.6f} C {result['specified_condition_pass']}",flush=True)
    result=dict(utc=utc(),schema='B_G3_G4_SWITCHED_REST_CONDITIONAL_SCREEN_V1',input_screen=src(screen_path),
        previous_conservative_rest_bound=src(conservative_path),native_source_full_range_bound=False,
        assumptions=dict(on_s=6,rest_s=54,rest_abs_phase_limit_A=WITNESS_REST_A,rest_external_heat_W=EXTRA_EXT_W.tolist(),
                         ambient_C=40,hot_start_C=100,limit_C=120,reserve_C=RESERVE_C,cooling_multiplier=cool),
        motors=results,all_specified_conditions_pass=all(m['specified_condition_pass'] for m in results),
        real_thermal_rating_pass=False,G4_pass=False)
    assert output.resolve().parent==R34.resolve()
    encoded=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    with output.open('x',encoding='utf-8',newline='\n') as fp:
        fp.write(encoded+'\n')
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('screen','conservative','out'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();main(args.screen,args.conservative,args.out)
