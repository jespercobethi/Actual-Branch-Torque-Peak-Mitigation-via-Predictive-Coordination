from common import *
assert read(ROOT/'reports/extended_lead_extension_decisions.json')['selected'] is None and read(ROOT/'reports/early_credit_extension_decisions.json')['selected'] is None
text=(ROOT/'tools/archive_rejected_raw_losslessly_v2.py').read_text(encoding='utf-8').replace('archived_rejected_v22_v2','archived_rejected_v25').replace('rejected_raw_archive_manifest_v2.json','rejected_raw_archive_manifest_v25.json').replace('rejected_raw_storage_migration_v2.json','rejected_raw_storage_migration_v25.json')
text=text.replace("['holding_extension','force_extension']","['extended_lead_extension','early_credit_extension']").replace("(576 if group=='holding_extension' else 288)","(960 if group=='extended_lead_extension' else 768)").replace('raw_files=864','raw_files=1728')
(ROOT/'tools/archive_additional_rejected_raw.py').write_text(text,encoding='utf-8')
