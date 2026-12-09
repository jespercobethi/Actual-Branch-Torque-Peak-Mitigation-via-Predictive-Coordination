"""Freeze the executed controller/configuration before validation; standard library only."""
from pathlib import Path
import json, hashlib, shutil, datetime

root = Path(__file__).resolve().parent
out = root / 'evidence' / 'prevalidation_source_snapshot'
assert not out.exists(), 'Do not overwrite the prevalidation snapshot'
assert (root / 'config/calibrated_margin.json').is_file()
files = []
for folder in ('matlab', 'config', 'dependency', 'vendor'):
    files += [p for p in (root / folder).rglob('*') if p.is_file()]
entries = []
for p in sorted(files):
    rel = p.relative_to(root)
    dest = out / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, dest)
    entries.append({'path': rel.as_posix(), 'bytes': p.stat().st_size,
                    'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
evidence = {'frozen_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'status': 'FROZEN_BEFORE_MAIN_VALIDATION', 'files': entries,
            'calibration_sources': []}
protocol = json.loads((root/'config/protocol.json').read_text('utf-8'))
calibration_root = Path(protocol['v1_root'])
for p in sorted((calibration_root / 'results/calibration').glob('*__*.mat')):
    evidence['calibration_sources'].append({'path': str(p),
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
(root / 'evidence/prevalidation_source_manifest.json').write_text(
    json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
print('FROZEN', len(entries), 'files;', len(evidence['calibration_sources']), 'calibration trajectories')
