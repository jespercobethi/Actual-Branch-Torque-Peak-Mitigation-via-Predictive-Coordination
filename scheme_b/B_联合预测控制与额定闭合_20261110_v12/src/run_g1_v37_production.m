function report=run_g1_v37_production(run_id,case_ids)
% Current G1-accepted native production and complete MATLAB readback.
% Optional case_ids reproduces a declared subset; default is all frozen 96.
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));
assert(ischar(run_id)&&~isempty(regexp(run_id,'^[A-Za-z0-9_-]{1,100}$','once')));
certificate=jsondecode(fileread(fullfile(root,'reports/g1_reverse_repair_20261112_v36/G1验收证书_20261112_v37.json')));
assert(certificate.G1_all_gates_pass);
plan=jsondecode(fileread(fullfile(root,'config/g1_v37_validation_protocol.json')));
pipeline=jsondecode(fileread(fullfile(plan.evidence,'pipeline_frozen.json')));
gold=jsondecode(fileread(fullfile(plan.reports,'pipeline_equivalence.json')));assert(gold.all_physics_actions_and_new_diagnostics_pass);
assert(strcmpi(g1v37.sha256_file(pipeline.exe),pipeline.sha256));
ids=[arrayfun(@(i)sprintf('V%03d',i),1:80,'UniformOutput',false),arrayfun(@(i)sprintf('S%03d',i),1:16,'UniformOutput',false)];
if nargin>=2,assert(iscell(case_ids)&&all(ismember(case_ids,ids))&&numel(unique(case_ids))==numel(case_ids)&&~isempty(case_ids));ids=case_ids;end
storage=jsondecode(fileread(fullfile(root,'config/active_storage_no_C_20261111.json')));
assert(strcmpi(storage.future_work_root(1:2),'E:'));
folder=fullfile(storage.future_work_root,['B_G1_v37_production_' run_id]);assert(~isfolder(folder));mkdir(folder);rows=cell(1,numel(ids));
for k=1:numel(ids)
 caseid=ids{k};source=fullfile(plan.work,'acceptance',[caseid '_calibrated_input.bin']);target=fullfile(folder,[caseid '.bin']);assert(~isfile(target));
 reference=fullfile(plan.work,'pipeline',[caseid '.bin']);artifact=gold.rows(strcmp({gold.rows.case},caseid));assert(numel(artifact)==1);
 assert(strcmpi(g1v37.sha256_file(reference),artifact.sha256));
 [status,out]=system(sprintf('"%s" "%s" "%s"',pipeline.exe,source,target));assert(status==0&&contains(out,'G1_V37_PIPELINE_DONE'));
 a=g1v37.read_pipeline_output(target);b=g1v37.read_pipeline_output(reference);
 fields={'x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','monitor','correction','outer_lower','outer_upper','held_tau','held_current_check','calibrated_lower','calibrated_upper','domain_code'};
 for field=fields,assert(isequaln(a.(field{1}),b.(field{1})),['Production mismatch: ' caseid ':' field{1}]);end
 keep=true(1,80);keep(75)=false;assert(isequaln(a.packet(:,keep),b.packet(:,keep)));
 rows{k}=struct('case_id',caseid,'C_actual_exit_code',status,'all_fields_exact',true,'output',target,'sha256',g1v37.sha256_file(target));
 fprintf('G1_V37_PRODUCTION %s %d/%d\n',caseid,k,numel(ids));clear a b;
end
report=struct('status','PASS_G1_ACCEPTED_PRODUCTION_AND_FULL_READBACK','policy',certificate.policy,'cases',numel(ids),'rows',{rows},'folder',folder,'new_statistical_units',0,'C_project_output_bytes',0);
fid=fopen(fullfile(folder,'run_receipt.json'),'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));fwrite(fid,jsonencode(report),'char');
end
