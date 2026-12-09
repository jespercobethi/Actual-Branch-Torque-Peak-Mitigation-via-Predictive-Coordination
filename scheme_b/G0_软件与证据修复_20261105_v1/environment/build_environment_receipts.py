from pathlib import Path
import json,hashlib
base=Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
def inventory(folder):
    return {p.relative_to(folder).as_posix():{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in folder.rglob('*') if p.is_file() and not p.name.endswith('.lock')}
records=[]
for i in range(1,4):
    create=load(base/f'ansys_case{i}_create.json');reopen=load(base/f'ansys_case{i}_reopen.json')
    records.append({'case':i,'create':create,'reopen':reopen,'project_hash_unchanged':create['project_sha256']==reopen['project_sha256']})
original=inventory(Path('E:/B_g0_env_20261105_v1/ansys/case_3'))
archive=inventory(base/'中文归档_第三次空工程')
restored=inventory(Path('E:/B_g0_env_20261105_v1/ansys/restored_case3'))
rep=load(base/'ansys_archive_restore_reopen.json')
archive_result={'original_inventory':original,'archive_inventory':archive,'restored_inventory_after_readback':restored,
 'archive_all_bytes_equal':original==archive,'restored_all_bytes_equal_after_readback':archive==restored,
 'readback':rep}
status={'status':'G0_PATH_WORKFLOW_PASS','scope':'ASCII work path and Unicode archive/restore; empty Maxwell2D only',
 'independent_create_save_reopen_cycles':3,'all_cycles_pass':all(x['create']['status']=='PASS' and x['reopen']['status']=='PASS' and x['project_hash_unchanged'] for x in records),
 'archive_restore_reopen_pass':rep['status']=='PASS','archive_all_bytes_equal':original==archive,
 'restore_all_bytes_equal_after_readback':archive==restored,'motor_model_completed':False,'solver_license_verified':False,'field_solve_executed':False,
 'work_root':'E:/B_g0_env_20261105_v1/ansys','archive_root':str(base/'中文归档_第三次空工程')}
assert status['all_cycles_pass'] and status['archive_restore_reopen_pass'] and status['archive_all_bytes_equal']
(base/'save_reopen_receipts.json').write_text(json.dumps({'cycles':records,'archive_restore':archive_result},ensure_ascii=False,indent=2),encoding='utf-8')
(base/'ansys_runtime.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(status,ensure_ascii=False))
