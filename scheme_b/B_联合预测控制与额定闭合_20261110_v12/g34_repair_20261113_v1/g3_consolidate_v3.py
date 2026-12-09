from g34_common import *
import numpy as np
from scipy.io import savemat,loadmat

assert guard()
cap=read(D34/'G3_AH_conditional_envelope_v2.json')
angle=read(R34/'g3_balanced_hold_angle_v2.json')
audit=read(R34/'g3_independent_audit_v1.json')
assert angle['all_pass'] and audit['all_independent_numeric_checks_pass'] and not audit['failed_checks']
rows=[]
for row in cap['ratings']:
    if row['mode']=='unknown_angle_hold':
        rows.append(dict(row,mode='generic_independent_phase_peak_bound',
                         scope='All3 phase currents may independently attain peak; conservative supersource not a balanced operating state'))
    else:rows.append(row)
for row in angle['rows']:
    rows.append(dict(cooling=row['cooling'],mode='balanced_arbitrary_fixed_angle_hold',
                     current_dq_limit_A=row['balanced_unknown_fixed_angle_continuous_Iq_A'],
                     thermal_source_upper_at80_C=row['cold_start_80A_worst_angle_source_upper_C'],
                     reserve_C=1.,scope='Balanced three-wire currents at any fixed electrical angle'))
cap.update(utc=utc(),schema_version=3,ratings=rows,
           consumed_unknown_angle_mode='balanced_arbitrary_fixed_angle_hold',
           independent_thermal_audit=str(R34/'g3_independent_audit_v1.json'),
           independent_thermal_audit_sha256=sha(R34/'g3_independent_audit_v1.json'),
           independent_thermal_checks_count=len(audit['checks']),
           physical_loss_envelope_guaranteed=False,
           source_envelope_scope='Specified conditional source function built from finite20/120C,200rpm,80A native samples;1.05 padding is not a physical guarantee',
           temperature_domain_no_extrapolation_C=[20,120],
           G4_thermal_release=False)
cap['sources'].extend([dict(path=str(R34/'g3_independent_audit_v1.json'),sha256=sha(R34/'g3_independent_audit_v1.json'))])
target=D34/'G3_AH_conditional_envelope_v3.json';mat=D34/'G3_AH_conditional_envelope_v3.mat'
assert not target.exists() and not mat.exists()
write(target,cap)
savemat(str(mat),dict(design_id=cap['design_id'],G3_numerical_pass=np.uint8(1),G3_real_thermal_rating_pass=np.uint8(0),G4_release=np.uint8(0),
                hold_balanced_any_fixed_angle_Iq_A=cap['zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A'],
                continuous_rotate_Iq_A=80.,continuous_rotate_rpm=200.,
                cycle_on_s=6.,cycle_rest_s=54.,hot_start_C=100.,
                model_json_utf8=np.frombuffer(json.dumps(cap,ensure_ascii=False).encode('utf-8'),dtype=np.uint8)),do_compression=True)
assert loadmat(mat)['G3_real_thermal_rating_pass'].item()==0
certificate=dict(utc=utc(),status='PASS_FINITE_CONDITIONAL_G3_NUMERICAL_WITH_INDEPENDENT_AUDIT',
                  G3_numerical_pass=True,G3_real_thermal_rating_pass=False,G4_thermal_release=False,
                  model=str(target),model_sha256=sha(target),mat=str(mat),mat_sha256=sha(mat),
                  preserved_previous_versions=[str(D34/'G3_AH_conditional_envelope_v1.json'),str(D34/'G3_AH_conditional_envelope_v2.json')],
                  independent_checks=len(audit['checks']),same_geometry_AH_only=True,
                  hold_arbitrary_fixed_angle_Iq_A=cap['zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A'],
                  zero_speed80A_continuous_all_cooling_pass=False,
                  remaining_for_G4=['500rpm/82A map and losses','Distinct same-resource M_new electromagnetic map','M_new thermal source rerun','Four-combination unseen-task acceptance'],
                  real_measurement_evidence='Unavailable by user statement; real rating remains OPEN',G1_G2_unchanged=guard())
cert=R34/'G3_条件热模型阶段验收_20261113_v3.json';assert not cert.exists();write(cert,certificate)
pointer=ROOT/'config/active_G3_conditional_current.json';assert not pointer.exists()
write(pointer,dict(utc=utc(),G3_conditional_numerical_pass=True,G3_real_thermal_rating_pass=False,G4_release=False,
                   certificate=str(cert),certificate_sha256=sha(cert),model=str(target),model_sha256=sha(target),mat=str(mat),mat_sha256=sha(mat)))
event('g3','CONSOLIDATED_CONDITIONAL_G3_V3_PASS',certificate=str(cert),independent_checks=len(audit['checks']))
