from common import *
source=(ROOT/'src/run_merged_backend96.m').read_text(encoding='utf-8');assert '/outputs_fast96' in source
source=source.replace('function run_merged_backend96(run_id)','function run_merged_backend96_v2(run_id)',1).replace('/outputs_fast96','/merged')
target=ROOT/'src/run_merged_backend96_v2.m';assert not target.exists();target.write_text(source,encoding='utf-8')
paths=[target,ROOT/'src/read_b10_output.m']
for i in [1,2]:
 p=ROOT/'tools'/f'matlab_merged_v2_{i}_entry.m';p.write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));run_merged_backend96_v2('matlab_merged_v2_"+str(i)+"');\n",encoding='utf-8');paths.append(p)
write(ROOT/'evidence/merged_MATLAB_v2_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_both_v2_sessions=True))
write(ROOT/'reports/merged_MATLAB_v1_failure.json',dict(status='RETAINED_V1_REFERENCE_FOLDER_LOGICAL_FAILURE',actual_exit_code=read(ROOT/'evidence/matlab_merged1_process.json')['actual_exit_code'],reason='Frontend generator left the old reference-folder suffix outputs_fast96 in the new workspace; Cproduction itself completed, reference reader correctly rejected missing file',fixed_by='Separate v2 function and fresh run directories pointing to validated merged176 data',old_source_manifest_preserved=True))
print('MATLAB_B10_REFERENCE_V2_FIXED')
