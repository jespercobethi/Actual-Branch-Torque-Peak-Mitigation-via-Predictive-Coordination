"""Training-only scalar coenergy selection on the frozen staggered grid."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import guard,read,utc
from g4_certify_coenergy_cells_v3 import certify
from g4_fit_native_coenergy_v3 import (PROTOCOL, canonical_hash, fit_plane,
    make_model, measured_features, metrics, TEMPERATURES, TORQUE_FACTOR)
from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources
from g4_staggered_holdout_freeze_v4 import key
import numpy as np

MOTORS=(20,21)


def coordinates_exact(rows, plan):
    expected = {key(0, row) for row in plan['training_coordinates_each_temperature_and_motor']}
    assert len(rows)==len(expected)==396 and {key(0,row) for row in rows}==expected


def candidates_from_training(planes, layout, protocol):
    assert set(planes)=={(tilt,T) for tilt in MOTORS for T in TEMPERATURES}
    weights=np.array([protocol['flux_RMS_scale_Wb']]*2+[protocol['torque_RMS_scale_Nm']])
    rank_records=[]; model_pool=[]
    for family in layout['family_terms']:
        terms=[tuple(row) for row in family['terms']]; assert len(terms)<256
        cv=[]; coefficients={}
        for (tilt,temp),rows in sorted(planes.items()):
            coordinates_exact(rows, layout)
            feature, target=measured_features(rows,terms,protocol)
            q=np.array([row['iq_A'] for row in rows])
            for excluded in protocol['cross_validation_current_folds_A']:
                held=np.isin(q,excluded)
                assert int(held.sum())==108
                alpha, cond=fit_plane(feature[~held],target[~held],weights)
                residue=(feature[held]@alpha-target[held])/weights
                cv.append(dict(tilt_deg=tilt,temperature_C=temp,current_A=excluded,condition=cond,
                    sum_sq=float(np.sum(residue**2)),n_scored=residue.size))
            alpha,cond=fit_plane(feature,target,weights)
            gauge=-sum(float(a) for (d,q,T,trig),a in zip(terms,alpha,strict=True) if d==q==0 and trig=='cos')
            coefficients[(tilt,temp)]=dict(coefficients=[gauge,*alpha.tolist()],training_condition=cond)
        rms=float(np.sqrt(sum(row['sum_sq'] for row in cv)/sum(row['n_scored'] for row in cv)))
        rank_records.append(dict(name=family['name'],count=len(terms)+1,folds=cv,pooled_RMS=rms))
        model_pool.append(dict(basis=family['name'],terms=[(0,0,0,'cos'),*terms],per_plane=coefficients,
                               training_cv_pooled_RMS=rms, term_count=len(terms)+1))
    ranked=[]
    while model_pool:
        best=min(o['training_cv_pooled_RMS'] for o in model_pool)
        limit=best*1.01+1e-10
        ranked+=sorted([o for o in model_pool if o['training_cv_pooled_RMS']<=limit],
                 key=lambda o:(o['term_count'],o['training_cv_pooled_RMS'],o['basis']))
        model_pool=[o for o in model_pool if o['training_cv_pooled_RMS']>limit]
    return ranked,rank_records


def select(planes, plan, protocol, material, source_ref):
    options,log=candidates_from_training(planes,plan,protocol); attempts=[]
    for option in options:
        model={tilt:make_model(option,tilt,protocol,material[tilt],source_ref) for tilt in MOTORS}
        cert={tilt:certify(m) for tilt,m in model.items()}
        attempts.append(dict(basis=option['basis'],domain=cert,terms=option['term_count']))
        if all(c['passed'] for c in cert.values()):
            return model,dict(chosen=option['basis'],trials=log,attempts=attempts)
    raise RuntimeError('No staggered candidate passed the same whole-domain gates')


def software_regression(layout_path, holds_path, out):
    guard();plan,holds,protocol=map(read,(layout_path,holds_path,PROTOCOL))
    assert holds['prior_coordinate_rank_proposal']==source(layout_path)
    check_sources([plan['source_manifest'], plan['source'],plan['fit_method_reference'],holds['generator']])

    def truth(tilt,temp,row):
        d,q=row['id_A'],row['iq_A']; theta=np.deg2rad(3*row['angle_deg'])
        pm=.38-.00042*(temp-20)+.003*(tilt-20); ld0,lq0,cross=.0015,.0036,-.00042
        a48=.004+q*1e-5; a36=.002+d*1e-4
        ld=pm+ld0*d+cross*q+1e-4*np.cos(36*theta)
        lq=lq0*q+cross*d+1e-5*np.sin(48*theta)-2e-9*q**3
        f_theta=48*a48*np.cos(48*theta)-36*a36*np.sin(36*theta)
        torque=TORQUE_FACTOR*(q*ld-d*lq+f_theta)
        return dict(row,tilt_deg=tilt,temperature_C=temp,lambda_dq_Wb=[float(ld),float(lq)],Te_Nm=float(torque))

    planes={(tilt,temp):[truth(tilt,temp,row) for row in plan['training_coordinates_each_temperature_and_motor']]
            for tilt in MOTORS for temp in TEMPERATURES}
    material={tilt:dict(design_id=f'STAGGERED_ANALYTIC_V{tilt}_ONLY',Rs_phase_20C_ohm=.033) for tilt in MOTORS}
    models,log=select(planes,plan,protocol,material,'ANALYTIC_SOFTWARE_REGRESSION_ONLY')
    sealed={str(tilt):canonical_hash(m) for tilt,m in models.items()}
    # Holdout targets are generated only after coefficient selection has finished.
    all_holdouts=[]
    for tilt,model in models.items():
        peak=max(abs(row['Te_Nm']) for t in TEMPERATURES for row in planes[(tilt,t)])
        angle=[truth(tilt,row['temperature_C'],row) for row in holds['fresh_angle_holdouts_each_motor']]
        warm=[truth(tilt,80,row) for row in holds['fresh_T80_holdouts_each_motor']]
        for group, data in [('angle',angle),('T80',warm)]:
            check=metrics(model,data,protocol,peak)
            assert check['maximum_torque_absolute_Nm']<1e-7
            assert check['maximum_flux_vector_relative']<1e-8
            # The synthetic ground truth contains real h36/h48; they must survive fit/selection.
            assert {36,48}.issubset({row[2] for row in model['terms']})
            all_holdouts.append(dict(tilt_deg=tilt,group=group,metrics=check))
    assert sealed=={str(tilt):canonical_hash(m) for tilt,m in models.items()}
    write_new(out,dict(schema='B_G4_STAGGERED_HIGH_HARMONIC_SOFTWARE_REGRESSION_V1',utc=utc(),
        script=source(__file__),fit_protocol=source(PROTOCOL),training_coordinates=source(layout_path),
        holdout_coordinates=source(holds_path),model_full_hashes_before_and_after_holdout=sealed,
        selection=log,synthetic_holdout_checks=all_holdouts,analytic_case_only=True,native_fit_done=False,
        validation_tasks_generated=0,G4_pass=False,real_thermal_rating_pass=False))
    print('STAGGERED_H36_H48_SOFTWARE_CHECK',log['chosen'],max(r['metrics']['maximum_torque_absolute_Nm'] for r in all_holdouts),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for item in ('layout','holdouts','software-test'):
        p.add_argument('--'+item,required=True,type=Path)
    a=p.parse_args();assert a.software_test.resolve().is_relative_to(WORK.resolve())
    software_regression(a.layout,a.holdouts,a.software_test);guard()
