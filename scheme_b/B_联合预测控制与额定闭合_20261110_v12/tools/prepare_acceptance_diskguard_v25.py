from common import *
text=(ROOT/'tools/run_new_control_v25.py').read_text(encoding='utf-8').replace('import argparse,subprocess,csv,numpy as np,struct','import argparse,subprocess,csv,numpy as np,struct,shutil,time')
anchor='  source=original';assert text.count(anchor)==1
guard='''  while stage=='acceptance' and shutil.disk_usage(str(folder.anchor)).free<2.25*2**30:
   write(ROOT/'evidence/new_v25_acceptance_disk_wait.json',dict(utc=utc(),case=case,free_bytes=shutil.disk_usage(str(folder.anchor)).free,status='WAITING_FOR_VERIFIED_LOSSLESS_ARCHIVE_TO_FREE_SPACE',no_controller_or_metric_change=True))
   time.sleep(3)
''';text=text.replace(anchor,guard+anchor);(ROOT/'tools/run_new_control_v25_acceptance_diskguard.py').write_text(text,encoding='utf-8')
write(ROOT/'config/acceptance_disk_scheduling_v25.json',dict(utc=utc(),before_any_second_acceptance_outcome=True,minimum_space_before_nextpairedcase_GiB=2.25,entry_sha256=sha(ROOT/'tools/run_new_control_v25_acceptance_diskguard.py'),policy_or_exogenousdata_or_evaluator_changed=False))
