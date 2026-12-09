"""Disclosed pre-calibration producer correction; no controller/data retuning."""
from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
target='evidence/algorithm_frozen_producerfix01.json'
assert not (ROOT/target).exists()
assert not (ROOT/'results/calibration').exists()
assert not (ROOT/'results/validation').exists()
assert read('evidence/calibration_process.json')['actual_exit_code']!=0
old=read('evidence/algorithm_frozen.json')
allowed={'src/+g1final/run_cases.m','src/+g1final/run_windows.m','src/+g1final/run_refinement.m'}
changed=[]
for item in old['files']:
    now=sha(ROOT/item['path'])
    if now!=item['sha256']:
        assert item['path'] in allowed,item['path']
        changed.append(dict(path=item['path'],old_sha256=item['sha256'],new_sha256=now))
        item['sha256']=now
assert {r['path'] for r in changed}==allowed
receipt=dict(status='PRODUCER_ONLY_FIX_BEFORE_FIRST_CALIBRATION_TRAJECTORY',
    utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    reason='Heterogeneous registry rows decode as a MATLAB cell array; first entry failed before simulation. Subsequent native XML/add-on shutdown AV retained as failed process.',
    controller_and_model_hashes_unchanged=True,parameters_and_gates_unchanged=True,
    first_calibration_task_started=False,unseen_validation_accessed=False,
    original_manifest='evidence/algorithm_frozen.json',original_manifest_sha256=sha(ROOT/'evidence/algorithm_frozen.json'),
    preserved_attempt='evidence/precalibration_launch_attempt01',changes=changed)
(ROOT/'evidence/producer_fix01.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
old.update(status='ALGORITHM_UNCHANGED_PRODUCER_FIX01_BEFORE_FRESH_K24_AND_UNSEEN_V80',
    producer_amendment='evidence/producer_fix01.json',producer_amendment_sha256=sha(ROOT/'evidence/producer_fix01.json'),
    producer_amended_utc=receipt['utc'])
(ROOT/target).write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding='utf-8')
for stage in ['calibration','validation','stress']:
    rel=f'config/{stage}_stage.json';c=read(rel);c['algorithm_manifest']=target
    (ROOT/rel).write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=True,indent=2))
