"""Sign only the finite G2 numerical reference after every retained gate/audit passes."""
from g2_common import *
import json
import os
import shutil
import numpy as np
from scipy.io import loadmat, savemat

DESIGN = 'H36P6_N38AH_DW465_310x180_G2_20261113_V2'
CERT = P2 / 'G2_数值电磁模型最终验收证书_20261113.json'
NOTE = P2 / 'G2_修复完成与适用边界_20261113.md'
MANIFEST = E2 / 'G2_final_source_manifest_20261113.json'
CONFIG = ROOT / 'config/active_G2_design_current.json'
MODEL = D2 / 'G2_N38AH_verified_model.json'
MAT = D2 / 'G2_N38AH_verified_model.mat'
LOADER = D2 / 'load_G2_N38AH_verified.m'
for destination in [CERT, NOTE, MANIFEST, CONFIG, MODEL, MAT, LOADER]:
    assert not destination.exists(), 'Never overwrite signed G2 artifacts'
assert Path(os.environ['TEMP']).is_relative_to(W2)
assert guard_G1()

def yes(document, key):
    assert document.get(key) is True, key

def put(path, payload):
    assert not path.exists()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')

pointer = read(P2 / 'current_transient_result.json')
assert sha(pointer['path']) == pointer['sha256']
study = read(pointer['path'])
yes(study, 'all_original_numerical_gates_pass')
yes(study, 'G1_unchanged')
assert study['status'] == 'ROTATING_STUDY_COMPLETE'
assert study['protocol']['design_id'] == DESIGN
assert len(study['temperature_studies']) == 2 and len(study['points']) >= 10
for temperature in study['temperature_studies']:
    yes(temperature, 'all_checks_pass')
    assert all(value is True for value in temperature['checks'].values())
    assert temperature['accepted_spatial_level'] >= 3
audits = {key: read(pointer[key]) for key in
          ['native_reopen_audit', 'dynamic_H_screen', 'independent_csv_audit', 'numerical_gate_audit']}
for key in ['native_reopen_audit', 'dynamic_H_screen', 'numerical_gate_audit']:
    yes(audits[key], 'all_pass')
    yes(audits[key], 'G1_unchanged')
yes(audits['independent_csv_audit'], 'all_independent_csv_checks_pass')
gate = audits['numerical_gate_audit']
assert gate['transient_sha256'] == pointer['sha256']
for key, hash_key in [('native_reopen_report', 'native_reopen_sha256'),
                       ('dynamic_H_report', 'dynamic_H_sha256'),
                       ('independent_csv_report', 'independent_csv_sha256')]:
    assert sha(gate[key]) == gate[hash_key]
assert len(audits['native_reopen_audit']['checks']) == len(study['points'])
for row in study['projects']:
    assert Path(row['project']).is_relative_to(W2)
    assert not Path(row['project'] + '.lock').exists()
    assert sha(row['project']) == row['sha256']
geometry = read(P2 / 'root_AH_geometry_crosscheck_v2.json')
yes(geometry, 'all_pass')
assert geometry['design_id'] == DESIGN and len(geometry['checks']) == 26

export_manifest = read(P2 / 'G2_N38AH_V2_export_manifest.json')
assert export_manifest['design_id'] == DESIGN
for item in export_manifest['exports']:
    assert Path(item['path']).is_file() and sha(item['path']) == item['sha256']
model = read(D2 / 'G2_N38AH_V2_model.json')
assert model['design_id'] == DESIGN and model['G2_final_pass'] is False
yes(model, 'G2_numerical_input_gates_pass')
assert model['G1_backfill_permitted'] is False
assert 'resolved_material_sources' in model
for item in model['source_inputs']:
    assert sha(item['path']) == item['sha256'], item['path']
arrays = loadmat(D2 / 'G2_N38AH_V2_model.mat')
assert ''.join(arrays['design_id'].ravel().tolist()).strip() == DESIGN
assert int(arrays['G2_final_pass'].item()) == 0
assert np.allclose(arrays['Rs_phase_20C_ohm'].item(), model['Rs_phase_20C_ohm'], atol=1e-14, rtol=0)
assert arrays['static_dq_points'].shape[0] == len(model['static_dq_points'])
assert arrays['rotating_sampled_points'].shape == (4, 14)
for key in ['incremental_L_H', 'rotating_sampled_points', 'static_dq_points']:
    assert np.isfinite(arrays[key]).all(), key

# The signed reference changes status metadata only; all numerical arrays stay identical.
model.update(utc=utc(), status='PASS_VERIFIED_FINITE_G2_NUMERICAL_REFERENCE', G2_final_pass=True,
             G3_numerical_revalidated_for_this_AH_design=False,
             G3_real_thermal_rating_pass=False, G4_joint_control_design_pass=False,
             final_root_certificate=str(CERT), final_root_manifest=str(MANIFEST),
             original_input_bundle_manifest=str(P2 / 'G2_N38AH_V2_export_manifest.json'))
model['limits'] = [line for line in model['limits'] if 'Root final review' not in line]
put(MODEL, model)
clean_arrays = {key: value for key, value in arrays.items() if not key.startswith('__')}
clean_arrays['G2_final_pass'] = np.uint8(1)
clean_arrays['model_json_utf8'] = np.frombuffer(json.dumps(model, ensure_ascii=False, allow_nan=False).encode('utf-8'), dtype=np.uint8)
savemat(str(MAT), clean_arrays, appendmat=False, do_compression=True)
reloaded = loadmat(MAT)
for key in arrays:
    if key.startswith('__') or key in ['G2_final_pass', 'model_json_utf8']:
        continue
    assert np.array_equal(arrays[key], reloaded[key], equal_nan=True) if arrays[key].dtype.kind in 'fc' else np.array_equal(arrays[key], reloaded[key]), key
assert int(reloaded['G2_final_pass'].item()) == 1
assert json.loads(bytes(reloaded['model_json_utf8'].ravel()).decode('utf-8'))['G2_final_pass'] is True
LOADER.write_text("function model = load_G2_N38AH_verified()\n"
                  "% Read-only finite numerical reference. Does not assign Mf or modify G1.\n"
                  "model = load(fullfile(fileparts(mfilename('fullpath')), 'G2_N38AH_verified_model.mat'));\n"
                  f"assert(strcmp(strtrim(model.design_id), '{DESIGN}'), 'G2 design mismatch');\n"
                  "assert(logical(model.G2_final_pass), 'G2 numerical reference has not passed');\n"
                  "assert(~logical(model.G3_pass) && ~logical(model.G4_pass), 'Inspect separate G3/G4 evidence');\n"
                  "end\n", encoding='utf-8')

# Freeze data in place; no duplicate native projects or archives. Exclude live temp/progress.
paths = set()
for folder in [D2, P2, E2]:
    paths.update(path for path in folder.rglob('*') if path.is_file() and not path.name.startswith('progress'))
paths.update(path for path in W2.rglob('*') if path.is_file() and not path.is_relative_to(W2 / '_temp'))
paths.update((ROOT / 'tools').glob('g2*.py'))
paths.update((ROOT / 'tools').glob('*g2*.ps1'))
paths.update(path for path in (ROOT / 'logs').glob('g2*') if not path.name.startswith('g2_root_finalize_20261113'))
members = []
for index, path in enumerate(sorted(paths, key=lambda p: str(p).lower())):
    assert path.drive.upper() in ['D:', 'E:']
    before = path.stat()
    digest = sha(path)
    after = path.stat()
    assert before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns, 'Source changed during freeze'
    members.append(dict(path=str(path), bytes=after.st_size, sha256=digest))
    if index % 1000 == 0:
        print(json.dumps(dict(stage='ROOT_SOURCE_FREEZE', files=index, total=len(paths))), flush=True)
assert guard_G1()
for item in model['source_inputs']:
    assert sha(item['path']) == item['sha256']
storage = dict(workspace=str(W2), workspace_bytes=sum(path.stat().st_size for path in W2.rglob('*') if path.is_file()),
               temporary_bytes=sum(path.stat().st_size for path in (W2/'_temp').rglob('*') if path.is_file()),
               recorded_source_bytes=sum(item['bytes'] for item in members),
               D_free_GiB=shutil.disk_usage('D:/').free/2**30, E_free_GiB=shutil.disk_usage('E:/').free/2**30,
               new_project_outputs_on_C=False, new_ZIP_archives=False,
               scope='Logical file sizes; originals retained in place, no archive or project duplication')
put(MANIFEST, dict(utc=utc(), design_id=DESIGN, status='FROZEN_SOURCE_AND_NATIVE_RESULTS',
                   members=members, storage=storage, G1_unchanged=True))
summary = []
for group in audits['independent_csv_audit']['temperature_summaries']:
    summary.append(dict(temperature_C=group['temperature_C'], accepted_dt_s=group['accepted_dt_s'],
                        accepted_spatial_level=group['accepted_spatial_level'],
                        rated=group['rated']['independently_recomputed'],
                        temporal_changes=group['temporal_changes'], spatial_changes=group['spatial_changes']))
certificate = dict(utc=utc(), design_id=DESIGN, status='PASS_G2_VERIFIED_FINITE_NUMERICAL_ELECTROMAGNETIC_MODEL',
                   G2_pass=True, acceptance_scope='Conditional finite numerical reference; 80A phase peak/200rpm/200V bus',
                   native_software='Ansys Maxwell2D 2024R2 through PyAEDT1.9.0',
                   static_points=55, independent_geometry_checks=26, rotating_points=len(study['points']),
                   rotating_temperature_summaries=summary,
                   dynamic_H_minimum_sufficient_margin_A_m=audits['dynamic_H_screen']['minimum_sufficient_margin_A_m'],
                   dynamic_H_scope=audits['dynamic_H_screen']['physical_scope'],
                   native_reopen_all_original_axes=True, independent_CSV_recalculation=True,
                   independent_stress_max_relative_error=read(P2/'independent_stress.json')['maximum_relative_error'],
                   G1_unchanged=guard_G1(), G1_Mf_replacement=False,
                   G3_numerical_revalidated_for_this_AH_design=False, G3_real_thermal_rating_pass=False,
                   G4_joint_control_design_pass=False, real_material_batch_identified=False,
                   limits=model['limits'], model_json=str(MODEL), model_mat=str(MAT), loader=str(LOADER),
                   model_sha256=sha(MODEL), mat_sha256=sha(MAT), loader_sha256=sha(LOADER),
                   source_manifest=str(MANIFEST), source_manifest_sha256=sha(MANIFEST), storage=storage,
                   current_transient_result=pointer, native_final_audit=str(pointer['numerical_gate_audit']))
put(CERT, certificate)
put(CONFIG, dict(utc=utc(), role='M_d finite verified numerical design; independent of frozen G1 M_f',
                 design_id=DESIGN, G2_pass=True, certificate=str(CERT), certificate_sha256=sha(CERT),
                 model_json=str(MODEL), model_mat=str(MAT), loader=str(LOADER),
                 model_sha256=sha(MODEL), mat_sha256=sha(MAT), G1_Mf_backfill=False,
                 static_temperature_C=[20,80,120], rotating_temperature_C=[20,120],
                 rotating_rpm=[200], rotating_Id_A=[0], rotating_Iq_A=[0,80],
                 extrapolation_validated=False, G3_pass=False, G4_pass=False))
lines = ['# G2修复完成与适用边界', '', 'G2已通过本次有限工况数值电磁验收，配置入口为`config/active_G2_design_current.json`。',
         '', '采用N38AH、36槽6极、310mm外径、180mm叠长假设参考设计；验收基准为80A相峰值、200r/min、200V母线。',
         '修复几何参数映射、材料温度/牌号成组数据、真实绕组绑定、场查询与时间轴检查、非线性残差及接口兼容问题。',
         '原1e-7残差下250/125us和三网格均通过原门槛。未覆盖峰值/脉动收敛、完整速度转矩图、PWM、实物批次及制造验证。',
         '', '|温度/℃|平均转矩/N·m|铁耗/W|PM涡流/W|总铜耗/W|电压矢量峰值/V|',
         '|---:|---:|---:|---:|---:|---:|']
for row in summary:
    a = row['rated']
    lines.append(f"|{row['temperature_C']}|{a['torque_average_Nm']:.6f}|{a['core_auxiliary_W']:.6f}|{a['PM_resolved_eddy_W']:.6f}|{a['copper_total_geometric_W']:.6f}|{a['full_terminal_voltage_vector_peak_V']:.6f}|")
lines += ['', '55个静态点、10个旋转点、26项独立几何核算、原生重开、各原生量完整时间轴及CSV独立复算均通过。',
          '动态H筛查仅覆盖保存快照和离散场极值；不等于连续时间不可逆退磁或真实材料批次认证。',
          '旧N38UH热态风险、默认残差损耗不收敛及接口预检失败记录均保留，未覆盖或删除。',
          '', '新参数只作为独立M_d参考；G1控制器、原M_f及其验收保持冻结。',
          'G3须用本次AH新损耗重新闭合条件热模型，真实热额定仍缺实测；G4联合设计控制验收尚未完成。',
          '', f"本轮E盘工作区约{storage['workspace_bytes']/2**30:.3f} GiB，不新建C盘项目数据或ZIP。",
          '', f'最终证书：{CERT}', f'原生与原始数据：{W2}', f'完整SHA256清单：{MANIFEST}', '']
NOTE.write_text('\n'.join(lines), encoding='utf-8')
print(json.dumps(dict(status=certificate['status'], certificate=str(CERT), config=str(CONFIG),
                       report=str(NOTE), storage=storage), ensure_ascii=False), flush=True)
