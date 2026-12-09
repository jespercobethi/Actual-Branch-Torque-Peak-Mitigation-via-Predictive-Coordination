from common import *
reader=(PARENT/'src/read_csim_output.m').read_text(encoding='utf-8').replace('function a=read_csim_output(path)','function a=read_b10_output(path)').replace('B4OUT001','B10OUT01').replace("'held_current_check'};","'held_current_check','calibrated_lower','calibrated_upper','domain_code'};").replace('[nw 1]};','[nw 1],[no 15],[no 15],[no 10]};')
assert "'calibrated_lower'" in reader and '[no 10]' in reader
(ROOT/'src/read_b10_output.m').write_text(reader,encoding='utf-8')
source=(PARENT/'src/run_c_backend96.m').read_text(encoding='utf-8').replace('function run_c_backend96(run_id)','function run_merged_backend96(run_id)').replace('E:/B_five_optimization_20261110_v6','E:/B_commonmode_energy_model_20261110_v10').replace('config/fast_monitor_protocol.json','config/merged_backend.json').replace('reports/fast_monitor96_equivalence.json','reports/merged_backend_acceptance.json').replace("startsWith(check.status,'PASS96_')","startsWith(check.status,'PASS176_')").replace("'outputs_fast96'","'merged'").replace('CSIM_FULL_CLOSED_LOOP_DONE','B10_FULL_CLOSED_LOOP_DONE').replace('csimpost.read_output','read_b10_output').replace("'held_current_check'};","'held_current_check','calibrated_lower','calibrated_upper','domain_code'};").replace('MATLAB_C_API','MATLAB_B10_API')
# Do not add any old source folder: the reader is shipped with this stage.
source=source.replace("old=fullfile(fileparts(root),'B_剩余边界优化_20261109_v4');addpath(fullfile(old,'src'));",'')
(ROOT/'src/run_merged_backend96.m').write_text(source,encoding='utf-8')
for i in [1,2]:
 entry="b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));run_merged_backend96('matlab_merged_"+str(i)+"');\n"
 (ROOT/'tools'/f'matlab_merged{i}_entry.m').write_text(entry,encoding='utf-8')
paths=[ROOT/'src/read_b10_output.m',ROOT/'src/run_merged_backend96.m',ROOT/'tools/matlab_merged1_entry.m',ROOT/'tools/matlab_merged2_entry.m',ROOT/'config/merged_backend.json']
write(ROOT/'evidence/merged_MATLAB_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_both_sessions=True))
print('B10_MATLAB_FRONTEND_FROZEN')
