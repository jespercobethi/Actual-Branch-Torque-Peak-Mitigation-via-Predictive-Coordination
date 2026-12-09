"""Plan the user-authorized archive removal without deleting or extracting."""
from common import *
from storage_no_C import *
import collections
import os
import zipfile

audit = read(ROOT / 'reports/ZIP归档保留与清理分类_20261112.json')
scan = read(ROOT / 'reports/实验磁盘占用盘点_20261112.json')
roots = [Path(q['path']).resolve() for q in scan['roots'] if q['scope'] == 'scheme_B']
selected, excluded, profiles = [], [], []
for row in audit['archives']:
    p = Path(row['path'])
    if '.venv' in p.parts or 'site-packages' in p.parts:
        excluded.append(dict(path=str(p), bytes=row['bytes'], reason='Installed-library test fixture, not a research archive'))
        continue
    resolved = p.resolve(strict=True)
    assert resolved.drive.upper() in ('D:', 'E:')
    assert str(resolved).casefold() == str(p).casefold()
    assert any(resolved.is_relative_to(base) and resolved != base for base in roots)
    assert resolved.is_file() and resolved.stat().st_size == row['bytes']
    for parent in [resolved, *resolved.parents]:
        assert not parent.is_symlink() and not parent.is_junction()
    assert resolved.suffix.lower() == '.zip'
    selected.append(row)
    if row['classification'] in ('UNIQUE_REJECTED_DEVELOPMENT_RAW', 'VERIFIED_COMPLETE_UNPACKED_COPY'):
        continue
    with zipfile.ZipFile(resolved) as z:
        members = [q for q in z.infolist() if not q.is_dir()]
        extensions = collections.defaultdict(lambda: dict(files=0, bytes=0))
        prefixes = collections.defaultdict(lambda: dict(files=0, bytes=0))
        biggest = []
        for member in members:
            rel = Path(member.filename.replace('\\', '/'))
            assert not rel.is_absolute() and '..' not in rel.parts and ':' not in member.filename
            k = rel.suffix.lower()
            extensions[k]['files'] += 1
            extensions[k]['bytes'] += member.file_size
            k = rel.parts[0]
            prefixes[k]['files'] += 1
            prefixes[k]['bytes'] += member.file_size
            biggest.append(dict(member=member.filename, bytes=member.file_size))
        profiles.append(dict(path=str(resolved), compressed_bytes=row['bytes'], files=len(members),
                             unpacked_bytes=sum(q.file_size for q in members),
                             extensions=dict(extensions),
                             prefixes=dict(sorted(prefixes.items(), key=lambda x:x[1]['bytes'], reverse=True)[:12]),
                             largest=sorted(biggest, key=lambda q:q['bytes'], reverse=True)[:12]))
plan = dict(utc=utc(), authorization='User: 全部请了把; interpreted as deleting all research archives in the immediately preceding audit',
            allowed_roots=[str(p) for p in roots], archive_count=len(selected),
            archive_bytes=sum(q['bytes'] for q in selected), archives=selected,
            excluded_dependency_fixtures=excluded, profiles=profiles,
            preservation_root='E:/B_archive_cleanup_preserved_20261112_v1',
            status='PLAN_ONLY_NO_DELETION')
write(ROOT / 'evidence/archive_cleanup_plan_20261112.json', plan)
print('PLAN', json.dumps(dict(archives=plan['archive_count'], GiB=plan['archive_bytes']/2**30,
                            excluded_files=len(excluded), excluded_bytes=sum(q['bytes'] for q in excluded))))
for p in profiles:
    print(json.dumps(p, ensure_ascii=False))
