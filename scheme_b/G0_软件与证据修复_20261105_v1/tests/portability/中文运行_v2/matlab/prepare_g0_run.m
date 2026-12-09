function prepare_g0_run(projectroot,runroot,referenceroot)
% Called AFTER source/config copy, BEFORE any new simulation.
assert(isfolder(projectroot)&&isfolder(runroot)&&isfolder(referenceroot),'g0:paths','Required roots missing');
old='D:\三电机设计与实际支路峰值约束';changed={};
for f={'prepared_jobs.mat','protocol.json'}
 path=fullfile(runroot,'config',f{1});assert(isfile(path),'g0:dependency','Missing %s',path);
 if endsWith(f{1},'.mat'),a=load(path);else,a=jsondecode(fileread(path));end
 b=rebase(a,old,projectroot);
 if endsWith(f{1},'.mat')
  expected=b;expected.protocol.week3_root=referenceroot;b.protocol.week3_root=referenceroot;
  assert(isequaln(b,expected));save(path,'-struct','b','-v7');assert(isequaln(load(path),b));
 else,b.week3_root=referenceroot;g0.write_json(path,b);end
 changed{end+1}=f{1};
end
z=load(fullfile(runroot,'config/prepared_jobs.mat'));dependencies={};
for k=1:numel(z.stages.observed_baselines)
 q=z.stages.observed_baselines{k};mapped='window_cost';if strcmp(q.variant,'govern_full'),mapped='govern_empirical';end
 ref=referenceroot;if startsWith(q.cfg.b_case_id,'R')&&strcmp(mapped,'window_cost'),ref=strrep(ref,'week3_20261026_v2','week3_20261026_v1');end
 path=fullfile(ref,'results/main',[q.cfg.w4_old_prefix '_' q.cfg.b_case_id '__' mapped '.mat']);
 assert(isfile(path),'g0:dependency','Missing historical regression MAT before simulation: %s',path);
 d=dir(path);dependencies{end+1}=struct('path',path,'bytes',d.bytes,'sha256',g0.sha256(path));
end
for f={'week3_margin.json','context_calibration.json','job_counts.json','protocol.json','prepared_jobs.mat'}
 assert(isfile(fullfile(runroot,'config',f{1})),'g0:dependency','Missing required configuration');
end
assert(numel(z.stages.validation)==96&&numel(z.stages.calibration)==8,'g0:counts','Unexpected job counts');
p=jsondecode(fileread(fullfile(runroot,'config/protocol.json')));
calibration_signature=bweek4.validate_calibration_contract(runroot,p);
g0.write_json(fullfile(runroot,'evidence/dependency_manifest.json'),struct('dependencies',{dependencies},'count',numel(dependencies),'all_exist',true));
g0.write_json(fullfile(runroot,'evidence/path_rebase_receipt.json'),struct('old_prefix',old,'project_root',projectroot,'reference_root',referenceroot,'changed_files',{changed},'numeric_and_nonmatching_values_preserved',true,'calibration_signature',calibration_signature));
fprintf('PREFLIGHT_PASS dependencies=%d\n',numel(dependencies));
end
function out=rebase(in,old,new)
out=in;
if isstruct(in)
 f=fieldnames(in);for k=1:numel(in),for j=1:numel(f),out(k).(f{j})=rebase(in(k).(f{j}),old,new);end;end
elseif iscell(in),for k=1:numel(in),out{k}=rebase(in{k},old,new);end
elseif ischar(in),out=strrep(strrep(in,old,new),strrep(old,'\','/'),strrep(new,'\','/'));
elseif isstring(in),out=replace(replace(in,string(old),string(new)),string(strrep(old,'\','/')),string(strrep(new,'\','/')));
end
if isnumeric(in)||islogical(in),assert(isequaln(in,out),'g0:rebase','Numeric configuration changed');end
end
