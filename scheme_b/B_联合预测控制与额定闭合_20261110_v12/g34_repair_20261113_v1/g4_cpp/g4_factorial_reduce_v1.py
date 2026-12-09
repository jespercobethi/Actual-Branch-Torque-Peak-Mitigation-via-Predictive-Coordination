"""Keep the same-motor controller gates apart from the two-factor decomposition."""
import argparse
from copy import deepcopy
from pathlib import Path

import numpy as np

from g4_cpp_common import REPORTS,guard,utc,write_new
from g4_joint_metrics_v1 import compare_paired,check

CELLS=((20,'ref'),(20,'new'),(21,'ref'),(21,'new'))
PERFORMANCE=('tau_peak_Nm','angle_rmse_deg','current_peak_A','capacity_share_rms_Nm',
             'completion_observed','tail_settled_observed','legacy_software_failure')


def panel(cases, rows, stage):
    """Consumes already reconstructed raw-trace metrics. Caller must prove physical release separately."""
    expected={'validation':80,'stress':16}[stage]
    check(len(cases)==expected and len(rows)==4*expected,'incomplete registered case panel')
    registration={row['index']:row for row in cases}
    check(set(registration)==set(range(1,expected+1)),'incorrect registered indices')
    check(sum(row['original_predeclared_heavy'] for row in cases)==expected//4,'incorrect predeclared heavy population')
    cells={}
    for row in rows:
        key=(row['tilt_deg'],row['policy']); index=row['index']; ref=registration[index]
        check(row['stage']==stage and key in CELLS,'unknown cell or stage')
        check((index,key) not in cells,'duplicate task cell')
        check((row['plant_seed'],row['noise_seed'])==(ref['plant_seed'],ref['noise_seed']),'unregistered seed')
        metrics=row['metrics']
        check(int(metrics['scenario_class'])==ref['original_class'] and bool(ref['original_predeclared_heavy'])==(
              int(metrics['scenario_class'])==3),'reclassified task after the fact')
        check(metrics['case_id']==f'{stage}:{index}', 'unbound case identifier')
        cells[index,key]=row
    for i in registration:
        quartet=[cells[i,key] for key in CELLS]
        for field in ('exogenous_sha256','shared_uncertainty_draw_sha256','equal_resource_protocol_sha256'):
            check(len({row[field] for row in quartet})==1 and all(len(row[field])==64 for row in quartet),
                  'four cells are not paired on '+field)
        check(quartet[0]['nominal_geometry_sha256']!=quartet[2]['nominal_geometry_sha256'], 'same motor used twice')
        for a,b in ((quartet[0],quartet[1]),(quartet[2],quartet[3])):
            for field in ('nominal_geometry_sha256','actual_realization_sha256','nominal_cache_sha256'):
                check(a[field]==b[field] and len(a[field])==64,'same-motor compare changed '+field)

    def effect(group, metric):
        values=np.asarray([[cells[i,key]['metrics'][metric] for key in CELLS] for i in group],dtype=float)
        check(np.isfinite(values).all(),'nonfinite factorial value')
        a,b,c,d=values.T
        return dict(four_cell_mean=dict(zip(('V20_ref','V20_new','V21_ref','V21_new'),values.mean(axis=0).tolist())),
            motor_main_effect=float(np.mean(.5*(c+d-a-b))),
            controller_main_effect=float(np.mean(.5*(b+d-a-c))),
            motor_controller_interaction=float(np.mean((d-c)-(b-a))))

    population=list(registration)
    heavy=[i for i,r in registration.items() if r['original_predeclared_heavy']]
    gates={str(m):compare_paired((cells[i,(m,'ref')]['metrics'],cells[i,(m,'new')]['metrics'])
                                for i in population) for m in (20,21)}
    return dict(stage=stage,paired_tasks=expected,cells=len(rows),prespecified_heavy_cases=len(heavy),
        same_motor_acceptance=gates,same_motor_trajectory_scope_pass=all(g['trajectory_performance_pass'] for g in gates.values()),
        all_case_effects={metric:effect(population,metric) for metric in PERFORMANCE},
        preregistered_heavy_effects={metric:effect(heavy,metric) for metric in PERFORMANCE},
        scope='Keep validation and stress separate. Negative peak/RMSE effects denote reduction. '
              'All-case stress effects include all 16 elevated-load cases; frozen class 3 remains the heavy subset.')


def software_regression(out):
    guard()
    h=lambda n:f'{n:064x}'
    results={}
    for stage,count in (('validation',80),('stress',16)):
        cases=[]; rows=[]
        for i in range(1,count+1):
            sc=(i-1)%4+1
            seed=100_000+i
            cases.append(dict(index=i,plant_seed=seed,noise_seed=seed+count,original_class=sc,original_predeclared_heavy=sc==3))
            for j,(m,k) in enumerate(CELLS):
                base=dict(case_id=f'{stage}:{i}',scenario_class=sc,tau_peak_Nm=[100,93,98,90][j]+sc,
                    angle_rmse_deg=.01,current_peak_A=75.,capacity_share_rms_Nm=123.,minimum_blade_speed_deg_s=-.035,
                    reverse_duration_s=.01,common_excess_integral_Nms=0.,common_excess_any_branch_s=0.,
                    legacy_software_failure=0,completion_observed=1,tail_settled_observed=1,numeric_failure_steps=0,
                    candidate_numeric_failures=0,completion_confirmed_s=2.1,tail_settled_confirmed_s=2.15)
                rows.append(dict(stage=stage,index=i,tilt_deg=m,policy=k,plant_seed=seed,noise_seed=seed+count,
                    exogenous_sha256=h(i),shared_uncertainty_draw_sha256=h(count+i),equal_resource_protocol_sha256=h(20),
                    nominal_geometry_sha256=h(m),actual_realization_sha256=h(1000*m+i),nominal_cache_sha256=h(m-10),metrics=base))
        result=panel(cases,rows,stage)
        effect=result['all_case_effects']['tau_peak_Nm']
        assert (effect['motor_main_effect'],effect['controller_main_effect'],effect['motor_controller_interaction'])==(-2.5,-7.5,-1.)
        assert result['same_motor_trajectory_scope_pass']
        perturbed=deepcopy(rows);perturbed[1]['shared_uncertainty_draw_sha256']=h(0)
        try:panel(cases,perturbed,stage)
        except ValueError:pass
        else:raise AssertionError('unpaired rows accepted')
        disturbed=deepcopy(rows);disturbed[1]['metrics']['angle_rmse_deg']=.02
        failed=panel(cases,disturbed,stage)
        assert not failed['same_motor_trajectory_scope_pass']
        assert failed['same_motor_acceptance']['20']['violated_tasks']['per_task_raw_RMSE_harm_at_most_5']==[f'{stage}:1']
        results[stage]=dict(factor_effects=effect,expected_positive_full_panel=True,unpaired_rejected=True,one_task_degradation_retained=True)
    assert out.resolve().parent==REPORTS.resolve()
    write_new(out,dict(schema='B_G4_FACTORIAL_SYNTHETIC_METRICS_REGRESSION_V1',utc=utc(),results=results,
        synthetic_test_only=True,real_models_run=0,real_V_or_S_tasks_run=0,G4_pass=False))
    print('G4_FACTORIAL_REDUCER_SOFTWARE_TEST_PASS',out,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--software-test',type=Path,required=True);a=p.parse_args()
    software_regression(a.software_test)
