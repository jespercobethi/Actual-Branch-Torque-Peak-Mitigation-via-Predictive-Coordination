from common import *
failed=read(ROOT/'reports/jointrecovery_extension_decisions.json');assert failed['selected'] is None
write(ROOT/'config/jointrecovery_u650_followup_protocol.json',dict(utc=utc(),before_outputs=True,reason='Predeclaredu625old96passed5.48percent and all butreverse-speed gate0.06636>0.05. Preserve failure. Test alreadyfrozenlateractivationu650, no actor mutation.',variant='jointrecovery_u650',maximum_old_observed_executions=96,new_independent_tasks=0,next_independent_seed_bases_still_unused=[3397100,3397200,3397300]))
text=(ROOT/'tools/run_recovery_extension.py').read_text(encoding='utf-8').replace('recovery','jointrecovery');text=text.replace('jointrecovery_extension','jointrecovery_u650_extension')
anchor=';assert builds';assert anchor in text;text=text.replace(anchor,";builds=[b for b in builds if b['name']=='jointrecovery_u650'];assert len(builds)==1")
(ROOT/'tools/run_jointrecovery_u650_extension.py').write_text(text,encoding='utf-8')
