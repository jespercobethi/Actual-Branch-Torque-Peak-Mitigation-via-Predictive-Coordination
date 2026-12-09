"""Bind the actual stress inputs to the new model location, independent of Maxwell."""
from collections import Counter
import hashlib
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE.parent/'mechanical_gear_v1'),str(HERE.parent/'g4_cpp')]
from g34_common import guard,read,utc
from gear_closed_loop_campaign_v1 import base_sources,bind
from h22_fullsuite_new_location_v1 import NEW,PLAN,TASKS,AUTH,shared_placement
from g4_native_queue_runner_v3 import source,check_sources,write_new


def digest(array):
    a=np.asarray(array,dtype='<f8',order='C')
    return dict(shape=list(a.shape),sha256=hashlib.sha256(a.tobytes(order='C')).hexdigest())


def run():
    guard()
    native=read(PLAN)
    assert not native['G4_pass'] and native['actual_geometric_placement']==shared_placement()
    check_sources(native['source_manifest'])
    config=read(TASKS)
    check_sources([dict(path=config['seed_audit'],sha256=config['seed_audit_sha256'])])
    p=base_sources()
    old=[x for k,x in sorted(p.items()) if x['group']=='stress']
    assert [r['case'] for r in old]==[f'S{k:03}' for k in range(1,17)]
    results=[]
    for r in old:
        b,cfg,scenario,sub=bind(r)
        assert b['n']==60001 and b['no']==6000 and b['dt']==.0001
        assert b['t'][0]==0. and b['t'][-1]==6.
        assert np.array_equal(b['t'],np.arange(60001)*.0001)
        assert b['noise'].shape==(60001,14) and b['capacity_true'].shape==(60001,3)
        assert b['capacity_reported'].shape==(60001,3) and b['initial'].shape==(14,)
        assert np.max(b['load'])==180000 and np.min(b['capacity_true'])>=0
        # Hash each allowed field separately. Do not transfer old per-motor
        # magnetic, thermal/electrical resources or nominal controller data.
        fields={k:digest(b[k]) for k in ('t','ref','speed','noise','load','capacity_true','capacity_reported','initial')}
        row=dict(case_id=r['case'],case_class=r['cls'],observed_old_case=True,
                 stage='development' if r['case'] in ('S004','S011') else 'paired_regression',
                 plant_seed=int(cfg['sample']['seed']),noise_seed=int(cfg['measurement']['seed']),
                 legacy_source={'path':str(r['input']),'sha256':r['input_sha']},
                 legacy_meta={'path':str(r['meta']),'sha256':r['meta_sha']},
                 dt_s=b['dt'],outer_dt_s=.001,inner_RK4_substeps=sub,
                 measured_load_peak_Nm=float(np.max(b['load'])),
                 source_report_limit_peak_A=float(np.max(b['capacity_reported'])),
                 source_true_maximum_capacity_A=float(np.max(b['capacity_true'])),
                 reference_amplitude_deg=float(np.degrees(np.max(b['ref'])-np.min(b['ref']))),
                 exogenous_fields=fields,actual_plant_parameter_transfer_authorized_by_this_file=False)
        results.append(row)
    assert Counter(r['case_class'] for r in results)=={1:4,2:4,3:4,4:4}
    assert len({r['plant_seed'] for r in results})==len({r['noise_seed'] for r in results})==16
    separate={}
    known={'plant_seed':{r['plant_seed'] for r in results},'noise_seed':{r['noise_seed'] for r in results}}
    for stage,expected in (('validation',80),('stress',16)):
        slot,=[r for r in config['random_seeds'] if r['stage']==stage]
        cases=slot['cases']
        assert len(cases)==slot['count']==expected
        assert sum(r['original_predeclared_heavy'] for r in cases)==expected//4
        for k, seen in known.items():
            take={int(r[k]) for r in cases}
            assert len(take)==expected and take.isdisjoint(seen)
            seen.update(take)
        separate[stage]=dict(count=expected,not_previously_evaluated_by_this_preflight=True,
                             predetermined_heavy_count=expected//4,preregistered_seed_base=slot['base'],
                             new_trajectories_generated=0)
    assert str(AUTH).endswith('h22_qualified_plant_and_run_binding.json') and not AUTH.is_file()
    missing=['H22 signed dynamic field/loss model covering task current/speed and both temperature scenarios',
             'time and mesh independent validation for the selected H22 model',
             'actual nominal controller/predictor cache that matches H22 and applies the latest contact/gear parameters',
             'explicit treatment of original capacity reports and matched resources for the two controllers',
             'development/independent calibration freeze before formal V80 and S16']
    out=NEW/'S_release/h22_S_input_and_release_preflight.json'
    write_new(out,dict(schema='B_H22_NEW_LOCATION_S_VALIDATED_INPUT_REGISTRY_V1',utc=utc(),
        source_native_manifest=source(PLAN),source_G4_protocol=source(TASKS),implemented_preflight=source(Path(__file__)),
        work_model_root=native['new_model_root'],registered_physical_drive_positions=shared_placement(),
        observed_paired_cases_with_actual_raw_readback=results,
        new_blind_inputs_not_generated=separate,
        read_only_input_hashes_verified_without_reusing_prior_actual_plant_parameters=True,
        development_first=['S004','S011'],actuator_interface_public_unchanged=['raw14','reference2','received_capacity3'],
        explicit_G4_gate_authority_required=str(AUTH),required_unmet_model_gates=missing,
        same_H22_plant_two_controller_rule_requires_equal_resources=True,
        comparing_200V80A_to_400V150A_is_not_an_isolated_controller_or_motor_effect=True,
        S_native_or_closed_loop_ran_here=False,G4_pass=False))
    guard()
    print('H22_NEW_LOCATION_S_OBSERVED16_READY; FORMAL_INPUTS_NOT_GENERATED',out,flush=True)


if __name__=='__main__':
    run()
