from g34_common import *
import numpy as np
from scipy.io import savemat,loadmat

assert guard()
OUT=R34/'G3_条件热模型阶段验收_20261113_v1.json'
assert not OUT.exists()
steady=read(R34/'g3_thermal_v1.json');envelope=read(R34/'g3_envelopes_v1.json')
assert steady['all_numerical_checks_pass'] and envelope['numerical_checks_pass']
assert steady['rotating80_all_cases_below_assumed_limit'] and not steady['holding80_all_cases_below_assumed_limit']
assert envelope['all_named_6on54off_duties_below120_from_cold_and100C']
source_paths=[D34/'g3_thermal.py',D34/'g3_thermal_model_v2.py',D34/'g3_envelopes.py',
              D34/'g3_thermal_protocol_v1.json',D34/'g3_envelope_protocol_v1.json',
              R34/'g3_thermal_v1.json',R34/'g3_envelopes_v1.json',G2/'G2_N38AH_verified_model.json']
sources=[dict(path=str(path),sha256=sha(path)) for path in source_paths]
for source in steady['native_loss_sources']:
    assert sha(source['source'])==source['sha256']
    sources.append(dict(path=source['source'],sha256=source['sha256']))
ratings=envelope['ratings']
worst_hold=min(r['current_dq_limit_A'] for r in ratings if r['mode']=='unknown_angle_hold')
canonical=min(r['current_dq_limit_A'] for r in ratings if r['mode']=='canonical_hold')
worst_rotate=max(r['thermal_source_upper_at80_C'] for r in ratings if r['mode']=='rotate200rpm')
worst_duty=max(r['uniform100C_start_all_cycles_upper_C'] for r in envelope['rows'])
cap=dict(schema_version=1,utc=utc(),design_id=steady.get('design_id',read(G2/'motor_definition_v2_AH.json')['design_id']),
         evidence='CONDITIONAL_AH_THERMAL_NUMERICAL_MODEL_NOT_MEASURED_RATING',
         G3_numerical_finite_domain_pass=True,G3_real_thermal_rating_pass=False,G4_joint_validation_pass=False,
         ambient_C=40.,assumed_temperature_limit_C=120.,current_phase_peak_limit_A=80.,
         continuous_rotation_rpm=200.,continuous_rotation_Iq_A=80.,continuous_rotation_cold_upper_C=worst_rotate,
         zero_speed_canonical_pose_continuous_Iq_A=canonical,
         zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A=worst_hold,
         zero_speed80A_continuous_all_cooling_pass=False,
         named_cycle=dict(on_s=6.,rest_s=54.,current_phase_abs_peak_A=80.,hot_start_C=100.,
                          worst_hot_start_upper_C=worst_duty,
                          admissible_uniform_start_C_with1C_margin=100+120-1-worst_duty),
         sources=sources,ratings=ratings,G1_G2_unchanged=guard(),
         open_evidence=['Actual material batch/insulation limits','Actual interface and cooling calibration','Measured thermal holdout',
                        'M_new thermal losses and500rpm loss domain required before G4 release'],
         required_measured_inputs=dict(trace_fields=['time_s','phase_currents_A','speed_rpm','ambient_C','coolant_C',
                         'winding_sensor_C','housing_sensor_C','rotor_or_PM_C_if_available','duty_and_cooling_state'],
                    independent_validation='Separate calibration and held-out operating runs',
                    error_gate='max(5C,10percent measured rise), with sensor uncertainty separately recorded'),
         limits=['Finite80A/200rpm rotation and named6on54off/zero-speed designs only',
                 '40C ambient,100C uniform hot start,120C maximum are named assumptions',
                 'Actual duty cycle and physical thermal limits remain unmeasured',
                 'All-three-phases80A heat is a conservative source envelope, not a physical balanced-current operating point',
                 '1C reserve retained in continuous current limits','No extrapolation to500rpm,other designs or actual hardware'])
cap_path=D34/'G3_AH_conditional_envelope_v1.json';mat_path=D34/'G3_AH_conditional_envelope_v1.mat'
assert not cap_path.exists() and not mat_path.exists()
write(cap_path,cap)
savemat(str(mat_path),dict(design_id=cap['design_id'],G3_numerical_pass=np.uint8(1),G3_real_thermal_rating_pass=np.uint8(0),
               continuous_rotation_rpm=200.,continuous_rotation_Iq_A=80.,zero_speed_Iq_canonical_A=canonical,
               zero_speed_Iq_unknown_angle_conservative_A=worst_hold,cycle_on_s=6.,cycle_rest_s=54.,hot_start_C=100.,
               temperature_limit_C=120.,model_json_utf8=np.frombuffer(json.dumps(cap,ensure_ascii=False).encode('utf-8'),dtype=np.uint8)),do_compression=True)
back=loadmat(mat_path);assert int(back['G3_numerical_pass'].item())==1 and int(back['G3_real_thermal_rating_pass'].item())==0
certificate=dict(utc=utc(),status='PASS_FINITE_CONDITIONAL_G3_THERMAL_NUMERICAL_STAGE',
                 G3_numerical_pass=True,G3_real_thermal_rating_pass=False,G4_pass=False,
                 model=str(cap_path),model_sha256=sha(cap_path),mat=str(mat_path),mat_sha256=sha(mat_path),
                 maximum_steady_mesh_delta_C=max(r['delta_C'] for r in steady['refinements']),
                 maximum_independent_rise_relative_error=max(r['maximum_rise_relative_difference'] for r in steady['independent_checks']),
                 maximum_duty_mesh_delta_C=max(r['space_delta_C'] for r in envelope['refinement']),
                 maximum_duty_step_delta_C=max(r['step_delta_C'] for r in envelope['refinement']),
                 maximum_BE_vs_exact_delta_C=max(r['BE_vs_exact_C'] for r in envelope['refinement']),
                 canonical_hold_Iq_A=canonical,arbitrary_angle_hold_conservative_Iq_A=worst_hold,
                 source_records=sources,G1_G2_unchanged=guard(),source_scope=cap['limits'])
write(OUT,certificate)
lines=['## Material Passport','','- material_type: conditional numerical thermal evidence',
       '- permitted_use: finite-domain AH thermal simulation; measured rating remains open',
       '- status: numerical checks passed; not measured engineering certification','',
       'G3已完成本次AH参考设计的三相分辨热模型、独立Robin解析对照、空间/时间细化、零速持载与冷/热起动工作制包络。',
       '',f'最弱冷却下：80A/200rpm连续旋转冷起动上界{worst_rotate:.3f}℃；80A零速连续持载未过120℃门槛。',
       f'保留1℃数值余量后，指定持载电角位置允许{canonical:.3f}A；未知电角位置采用三相均可达峰值的更保守界{worst_hold:.3f}A。',
       f'“6秒运行＋54秒休息”的命名工作制，100℃均匀热起动保守上界{worst_duty:.3f}℃。',
       '', '这些限流是声明热参数和冷却条件下的数值结果，不能写成实际电机许用电流或真实热额定。',
       '已有80A持载超温点、所有失败与物理输入缺项保留。500rpm及M_new损耗未到位前，不给G4热释放。',
       '',f'阶段证书：{OUT}',f'成组参数：{cap_path}',f'MAT参数：{mat_path}','']
(R34/'G3_条件热修复说明_20261113_v1.md').write_text('\n'.join(lines),encoding='utf-8')
event('g3','CONDITIONAL_THERMAL_STAGE_CERTIFIED',certificate=str(OUT),unknown_angle_Iq_A=worst_hold,canonical_Iq_A=canonical,G3_real_pass=False)
