"""Verify the final signed G2 graph and frozen bytes, then close this completed round."""
from g2_common import *

report_path = P2 / 'G2_最终交付检查_20261113.json'
assert not report_path.exists()
config_path = ROOT / 'config/active_G2_design_current.json'
config = read(config_path)
certificate_path = Path(config['certificate'])
certificate = read(certificate_path)
assert config['G2_pass'] is certificate['G2_pass'] is True
assert sha(certificate_path) == config['certificate_sha256']
for key, hash_key in [('model_json', 'model_sha256'), ('model_mat', 'mat_sha256'), ('loader', 'loader_sha256')]:
    assert sha(certificate[key]) == certificate[hash_key], key
manifest_path = Path(certificate['source_manifest'])
assert sha(manifest_path) == certificate['source_manifest_sha256']
manifest = read(manifest_path)
for index, member in enumerate(manifest['members']):
    path = Path(member['path'])
    assert path.is_file() and path.stat().st_size == member['bytes']
    assert sha(path) == member['sha256'], str(path)
    if index % 2000 == 0:
        print(json.dumps(dict(stage='FINAL_FROZEN_BYTE_VERIFICATION', verified=index, total=len(manifest['members']))), flush=True)
model = read(certificate['model_json'])
assert model['G2_final_pass'] is True and model['G1_backfill_permitted'] is False
assert model['G3_real_thermal_rating_pass'] is model['G4_joint_control_design_pass'] is False
for member in model['source_inputs']:
    assert sha(member['path']) == member['sha256']
receipts = []
for tag in ['g2_transient_agent_v4', 'g2_native_final_audit_root_v4',
            'g2_finalize_export_root_v4', 'g2_root_finalize_20261113']:
    path = ROOT / 'evidence' / (tag + '_process.json')
    receipt = read(path)
    assert receipt['actual_exit_code'] == 0, tag
    assert sha(receipt['entry']) == receipt['entry_sha256'], tag
    receipts.append(dict(path=str(path), sha256=sha(path), actual_exit_code=0))
storage_config = read(ROOT / 'config/active_storage_no_C_20261111.json')
assert all(not Path(row['old']).exists() for row in storage_config['path_mappings'])
assert guard_G1()
pause_path = ROOT / 'config/experiment_pause_20261111.json'
pause = read(pause_path)
assert pause['status'] == 'ACTIVE_BY_USER_G2_REPAIR'
pause.update(status='ROUND_COMPLETE', reason='G2 finite numerical electromagnetic repair and final delivery verification complete',
             completed_round='g2_em_repair_20261113_v1', completed_utc=utc(),
             last_completed_segment='g2_root_finalize_20261113', last_segment_exit_code=0,
             round_execution_complete=True, G2_numerical_gates_pass=True,
             G2_final_certificate=str(certificate_path),
             G3_numerical_revalidated_for_AH=False, G3_real_thermal_rating_pass=False,
             G4_joint_control_design_pass=False, new_round_requires_later_user_instruction=True)
write(pause_path, pause)
status = ('# G2数值电磁修复已完成\n\n'
          '状态：PASS_G2_VERIFIED_FINITE_NUMERICAL_ELECTROMAGNETIC_MODEL。\n\n'
          '验收基准为80A相峰值／200r/min／200V母线。新设计采用N38AH、DW465、36槽6极、310mm外径、180mm叠长。'
          '它是明确假设的有限工况数值参考设计，不是师兄原机复现或实机认证。\n\n'
          '55个静态点、26项独立几何核算、10个旋转点、20/120℃两级时间步长和三网格、原生重开、完整时间轴、'
          '独立CSV重算及120℃保存快照H充分界全部通过原门槛。详细结果、证书与范围说明在下列文件。\n\n'
          f'- 最终证书：`{certificate_path}`\n'
          f'- 范围说明：`{P2 / "G2_修复完成与适用边界_20261113.md"}`\n'
          f'- 独立G2入口：`{config_path}`\n'
          f'- 已验收MAT参数：`{certificate["model_mat"]}`\n'
          f'- MATLAB只读加载器：`{certificate["loader"]}`\n'
          f'- 原生工程/曲线/波形：`{W2}`\n'
          f'- 冻结SHA256清单：`{manifest_path}`\n\n'
          'G1六项保护文件及原M_f未改变，不把本次M_d直接回填控制器。旧UH热态风险、默认残差损耗不收敛和全部接口失败留存。\n\n'
          '尚未完成：新AH设计的G3条件热模型重新闭合、真实热额定、G4联合控制设计验收；'
          '峰值/脉动收敛、完整速度转矩图、PWM、真实批次/冷却和制造验证不在此次通过范围。\n\n'
          '本轮完成，不自动开启G3。若用户续做，先读最终证书和active_G2_design_current.json，'
          '用新AH损耗、热态铜阻及端部铜耗重建G3输入；不要复用旧UH条件证书来宣告新设计热额定通过。\n')
(ROOT / 'CURRENT_G2_STATUS_20261113.md').write_text(status, encoding='utf-8')
report = dict(utc=utc(), status='PASS_FINAL_G2_DELIVERY_AND_FROZEN_BYTES', all_pass=True,
              certificate=str(certificate_path), certificate_sha256=sha(certificate_path),
              config=str(config_path), config_sha256=sha(config_path),
              frozen_files_verified=len(manifest['members']), all_manifest_SHA256_verified=True,
              original_C_experiment_directories_absent=True, G1_six_protected_files_unchanged=guard_G1(),
              process_receipts=receipts, completed_round_status='ROUND_COMPLETE',
              G3_pass=False, G4_pass=False, verification_script=str(Path(__file__)),
              verification_script_sha256=sha(Path(__file__)))
write(report_path, report)
print(json.dumps(report, ensure_ascii=False), flush=True)
