"""Run the established read-only allocation scan into a new dated output set."""
from common import *
source = ROOT/'tools/inventory_experiment_storage_20261112.py'
code = source.read_text(encoding='utf-8')
replacements = {
    'storage_inventory_progress_20261112.json': 'storage_inventory_progress_after_archive_cleanup_20261112.json',
    'storage_inventory_partial_20261112.json': 'storage_inventory_partial_after_archive_cleanup_20261112.json',
    '实验磁盘占用盘点_20261112.json': '实验磁盘占用盘点_清除ZIP后_20261112.json',
}
for old, new in replacements.items():
    assert code.count(old) == 1
    code = code.replace(old, new)
write(ROOT/'evidence/storage_inventory_after_archive_cleanup_source_20261112.json',
      dict(utc=utc(), original_script=str(source), original_sha256=sha(source), substitutions=replacements))
exec(compile(code, str(source), 'exec'), globals())
