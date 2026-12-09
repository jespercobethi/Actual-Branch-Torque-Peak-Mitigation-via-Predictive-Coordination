from common import *
source=ROOT/'tools/inventory_experiment_storage_latest_only_20261112.py'
code=source.read_text(encoding='utf-8').replace('latest_only_20261112','after_G1_20261112').replace('实验磁盘占用盘点_仅保留最新方向_20261112.json','实验磁盘占用盘点_G1通过后_20261112.json')
exec(compile(code,str(source),'exec'),globals())
