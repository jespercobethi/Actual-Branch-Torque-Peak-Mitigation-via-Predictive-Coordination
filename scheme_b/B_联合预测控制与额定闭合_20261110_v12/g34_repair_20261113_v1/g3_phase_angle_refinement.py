"""Exact balanced-current electrical-angle envelope in the frozen-R linear comparison model."""
from g34_common import *
import g3_thermal_model_v2 as engine
import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import splu
from scipy.io import savemat,loadmat

assert guard()
OUT=R34/'g3_balanced_hold_angle_v2.json';assert not OUT.exists()
protocol=dict(utc=utc(),before_outcomes=True,current_Ipk_A=80.,frozen_copper_C=120.,reserve_C=1.,
              equation='i_j^2=Ipk^2/2*(1+cos(2theta+2delta_j)); theta_T=theta0+theta_cos*cos2theta+theta_sin*sin2theta',
              exact_maximum='max_theta theta_T_cell = theta0 + hypot(theta_cos,theta_sin)',
              domain='Balanced three-wire sinusoidal-current vector at fixed zero-speed electrical angle; each phase current<=80A',
              old_all_three_phase_peaks='Retain as generic independent-phase source bound, not the tight balanced-current bound',
              temperature_limit_C=120.,ambient_C=40.,real_thermal_rating_pass=False)
write(D34/'g3_balanced_hold_angle_protocol_v2.json',protocol)
rows=[]
for cooling in [.5,1.,2.]:
    net=engine.Network(.00015,cooling)
    q0=net.copper(np.full(3,80/np.sqrt(2)))*(1+.00393*100)
    qc=np.zeros(net.N);qs=np.zeros(net.N)
    for p,delta in enumerate([0.,-2*np.pi/3,2*np.pi/3]):
        for sl in net.slices[2*p:2*p+2]:qc[sl]=q0[sl]*np.cos(2*delta);qs[sl]=-q0[sl]*np.sin(2*delta)
    matrix=net.K
    off=matrix-diags(matrix.diagonal());assert np.max(off.data)<=1e-10
    assert np.min(np.asarray(matrix.sum(axis=1)).ravel())>=-1e-9 and net.C.min()>0
    lu=splu(matrix);response=lu.solve(np.column_stack([q0,qc,qs]));dc,cos,sin=response.T
    angle_upper=dc+np.hypot(cos,sin)
    assert np.max(np.hypot(cos[-3:],sin[-3:]))<1e-8
    limit=min(80.,80*np.sqrt(79/angle_upper.max()))
    sampled=[]
    for angle in np.linspace(0,2*np.pi,721):
        temperature=dc+cos*np.cos(2*angle)+sin*np.sin(2*angle)
        assert np.max(temperature-angle_upper)<1e-8
        sampled.append(float(temperature.max()))
    assert abs(max(sampled)-angle_upper.max())<1e-5
    residual=float(np.max(abs(matrix@response-np.column_stack([q0,qc,qs]))));assert residual<1e-6
    rows.append(dict(cooling=cooling,balanced_unknown_fixed_angle_continuous_Iq_A=limit,
                     cold_start_80A_worst_angle_source_upper_C=float(40+angle_upper.max()),
                     electrical_angle_samples=721,angle_upper_vs_sample_C=float(angle_upper.max()-max(sampled)),
                     residual_W=residual,metzler_and_substochastic_generator_conditions_pass=True,
                     global_copper_constant_over_angle_W=float(q0.sum()),all_source_heating_balanced=True))
old=read(D34/'G3_AH_conditional_envelope_v1.json')
cap=dict(old)
cap.update(utc=utc(),schema_version=2,
           zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A=min(r['balanced_unknown_fixed_angle_continuous_Iq_A'] for r in rows),
           generic_unbalanced_three_independent_phase_peak_bound_A=old['zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A'],
           balanced_hold_angle_proof=str(OUT),old_more_conservative_bound_preserved=True,
           zero_speed_pose_domain='Fixed arbitrary angle and physically balanced three-wire currents; current command sign may change but dq amplitude bounded')
cap['sources']=old['sources']+[dict(path=str(D34/'g3_balanced_hold_angle_protocol_v2.json'),sha256=sha(D34/'g3_balanced_hold_angle_protocol_v2.json'))]
write(OUT,dict(utc=utc(),status='PASS_EXACT_BALANCED_FIXED_ANGLE_HOLD_ENVELOPE',all_pass=True,rows=rows,G1_G2_unchanged=guard(),real_thermal_rating_pass=False))
cap['sources'].append(dict(path=str(OUT),sha256=sha(OUT)))
target=D34/'G3_AH_conditional_envelope_v2.json';assert not target.exists();write(target,cap)
mat=D34/'G3_AH_conditional_envelope_v2.mat';assert not mat.exists()
savemat(str(mat),dict(design_id=cap['design_id'],G3_numerical_pass=np.uint8(1),G3_real_thermal_rating_pass=np.uint8(0),
              zero_speed_Iq_balanced_any_fixed_angle_A=cap['zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A'],
              continuous_rotation_Iq_A=80.,continuous_rotation_rpm=200.,cycle_on_s=6.,cycle_rest_s=54.,
              model_json_utf8=np.frombuffer(json.dumps(cap,ensure_ascii=False).encode('utf-8'),dtype=np.uint8)),do_compression=True)
assert loadmat(mat)['G3_numerical_pass'].item()==1
event('g3','BALANCED_HOLD_ANGLE_REFINEMENT_PASS',conditional_hold_Iq_A=cap['zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A'],report=str(OUT))
