from common import *
from storage_no_C import *
cfg=storage_config();destination=output_path(Path(cfg['work_root'])/'post_migration_main_smoke');destination.mkdir(exist_ok=False)
text=(ROOT/'src/test_stable_main_after_cleanup.m').read_text(encoding='utf-8').replace('function test_stable_main_after_cleanup()','function test_stable_main_after_relocation()').replace('stable_main_after_cleanup.json','stable_main_after_relocation.json')
anchor="cases=plan.stable_smoke_cases;rows={};";assert anchor in text;text=text.replace(anchor,"plan.output='"+str(destination).replace('\\','/')+"';\ncases=plan.stable_smoke_cases;rows={};").replace("fullfile(plan.output,'main_smoke',[caseid '.bin'])","fullfile(plan.output,[caseid '.bin'])").replace('STABLE_MAIN_AFTER_CLEANUP_PASS','STABLE_MAIN_AFTER_RELOCATION_PASS')
(ROOT/'src/test_stable_main_after_relocation.m').write_text(text,encoding='utf-8');(ROOT/'tools/stable_main_after_relocation_entry.m').write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));test_stable_main_after_relocation();\n",encoding='utf-8')
write(ROOT/'config/post_migration_check_protocol.json',dict(utc=utc(),stable_main_source_unchanged=True,stable_smoke_output=str(destination),mapping=cfg['path_mappings'],historical_frozen_records_not_rewritten=True,new_output_drives=['D','E']))
# An active archive index redirects both source archives and restoration targets.
index=read(ROOT/'evidence/cleaned_raw_lookup_20261111.json');current=[]
for row in index['entries']:
 q=dict(row);q['archive']=str(relocated(row['archive']));q['restore_destination']=str(output_path(row['original']));current.append(q)
write(ROOT/'evidence/cleaned_raw_lookup_no_C_20261111.json',dict(utc=utc(),entries=current,raw_files=len(current),historical_original_path_is_provenance_only=True))
print('POST_MIGRATION_CHECKS_AND_NO_C_INDEX_PREPARED',flush=True)
