"""Check that restoration explains the authorized archive removal, without writes."""
from common import *
import os
import subprocess
index = read(ROOT/'evidence/cleaned_raw_lookup_no_C_20261111.json')
item = next(q for q in index['entries'] if not Path(q['restore_destination']).exists() and not Path(q['archive']).exists())
target = Path(item['restore_destination'])
parent_existed = target.parent.exists()
result = subprocess.run([sys.executable, '-B', '-X', 'utf8',
                         str(ROOT/'tools/restore_research_raw_noC.py'), '--original', item['original']],
                        capture_output=True, text=True, encoding='utf-8', env=os.environ.copy(), timeout=30)
assert result.returncode == 1 and 'RAW_ARCHIVE_REMOVED_BY_USER' in result.stderr
assert not target.exists() and target.parent.exists() == parent_existed
write(ROOT/'evidence/archive_cleanup_restore_guard_20261112.json',
      dict(utc=utc(), status='PASS_EXPLICIT_USER_REMOVAL_MESSAGE_NO_RESTORE_WRITE',
           actual_exit_code=result.returncode, expected_exit_code=1, target=str(target),
           stderr=result.stderr.strip(), target_created=False, C_project_writes=False))
print('RESTORE_GUARD_PASS_NO_DATA_CREATED')
