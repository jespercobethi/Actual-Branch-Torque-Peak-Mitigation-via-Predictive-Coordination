from common import *
text=(ROOT/'tools/archive_rejected_raw_losslessly.py').read_text(encoding='utf-8').replace("target.open('rb')","target.open('r+b')").replace('archived_rejected_v22','archived_rejected_v22_v2').replace('rejected_raw_archive_manifest.json','rejected_raw_archive_manifest_v2.json').replace('rejected_raw_storage_migration.json','rejected_raw_storage_migration_v2.json')
(ROOT/'tools/archive_rejected_raw_losslessly_v2.py').write_text(text,encoding='utf-8')
write(ROOT/'reports/archive_flush_interface_fix.json',dict(utc=utc(),original_attempt='Windowsfsync rejected readonlyhandle; failure preserved, no source files unlinked',repair='Open ownednewZIP r+b forfsync; newoutputdirectory andmanifest; same byte-for-byteverification before duplicate removal'))
