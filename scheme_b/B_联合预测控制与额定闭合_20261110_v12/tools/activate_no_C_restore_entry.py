from common import *
from storage_no_C import *
storage_config();old=ROOT/'tools/restore_verified_research_raw.py';archive=ROOT/'tools/historical/restore_verified_research_raw_before_C_migration.py';archive.parent.mkdir(exist_ok=True);assert not archive.exists();archive.write_text(old.read_text(encoding='utf-8'),encoding='utf-8')
old.write_text("# Activecompatibilityentry: historicalCpathsarerestoredonlytoE.\nfrom pathlib import Path\nimport runpy\nrunpy.run_path(str(Path(__file__).with_name('restore_research_raw_noC.py')),run_name='__main__')\n",encoding='utf-8')
write(ROOT/'evidence/no_C_restore_entry_activation.json',dict(utc=utc(),active=str(old),implementation=str(ROOT/'tools/restore_research_raw_noC.py'),historical_implementation=str(archive),old_frozen_data_manifests_unchanged=True,C_restore_destination_prohibited=True));print('RESTORE_ENTRY_NO_LONGER_WRITES_C')
