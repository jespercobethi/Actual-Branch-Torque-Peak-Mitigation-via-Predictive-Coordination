"""Repeat the established allocation scan after the authorized old-data removal."""
from common import *
source=ROOT/'tools/inventory_experiment_storage_20261112.py'
code=source.read_text(encoding='utf-8')
replacements={
    'storage_inventory_progress_20261112.json':'storage_inventory_progress_latest_only_20261112.json',
    'storage_inventory_partial_20261112.json':'storage_inventory_partial_latest_only_20261112.json',
    '实验磁盘占用盘点_20261112.json':'实验磁盘占用盘点_仅保留最新方向_20261112.json',
}
for old,new in replacements.items():
    assert code.count(old)==1
    code=code.replace(old,new)
marker="for p in sorted(Path('E:/').iterdir()):"
assert code.count(marker)==1
code=code.replace(marker,"extra=Path('D:/三电机设计与实际支路峰值约束')\nif extra.is_dir():scan(extra,'scheme_B','方案B第一周保留代码与资料')\n"+marker)
write(ROOT/'evidence/storage_inventory_latest_only_source_20261112.json',
      dict(utc=utc(),source=str(source),sha256=sha(source),output_substitutions=replacements,
           extra_scope='D:/三电机设计与实际支路峰值约束 if present',operation='READ_ONLY_ALLOCATION_SCAN'))
exec(compile(code,str(source),'exec'),globals())
