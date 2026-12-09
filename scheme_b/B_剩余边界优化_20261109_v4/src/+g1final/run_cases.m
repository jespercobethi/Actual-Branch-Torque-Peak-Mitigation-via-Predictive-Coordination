function run_cases(stage,stagefile)
root=setup_g1();addpath(fullfile(root,'native/bin'));
original_folder=pwd;restore_folder=onCleanup(@()cd(original_folder));cd(root); %#ok<NASGU>
c=jsondecode(fileread(fullfile(root,'config',stagefile)));
assert(strcmp(c.split,stage)&&ismember(stage,{'calibration','validation','stress'}));
g1final.verify_manifest(root,c.algorithm_manifest);
if ~strcmp(stage,'calibration')
 assert(isfield(c,'acceptance_manifest'),'g1final:locked','Unseen validation requires final acceptance freeze');
 g1final.verify_manifest(root,c.acceptance_manifest);
end
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);
registry=jsondecode(fileread(fullfile(root,'config/split_registry.json')));
assert(isequal(c.variants(:),{'window_cost';p.selected_variant}));
expected=24;if strcmp(stage,'validation'),expected=80;elseif strcmp(stage,'stress'),expected=16;end
assert(c.case_count==expected&&isequal(c.indices(:),(1:expected)'));
out=fullfile(root,'results',stage);assert(~isfolder(out),'g1final:overwrite','Fresh output directory required');mkdir(out);
base=coord.case_config('C02');rows={};counter=0;
environment=struct('matlabroot',matlabroot,'version',version,'jvm',usejava('jvm'),'platform',computer,...
 'controller',which('g1switch.step_frame'),'current_PI',which('g1_handoff_current_mex'),'outer_native',which('g1_handoff_controller_mex'),...
 'plant_rhs',which('pitch.plant_rhs'),'sampler',which('bweek3.sample'),'working_directory',pwd);
assert(startsWith(environment.outer_native,fullfile(root,'native/bin'))&&startsWith(environment.controller,fullfile(root,'src')));
assert(startsWith(environment.plant_rhs,fullfile(root,'source_g0/vendor/source'))&&startsWith(environment.sampler,fullfile(root,'source_g0/dependency/week3_matlab')),'g1final:shadowing','Unexpected model/sampler path');
bweek2.write_json(fullfile(root,'evidence',[stage '_runtime.json']),environment);
for index=c.indices(:)'
 % jsondecode returns cells when development rows carry extra provenance fields.
 if iscell(registry.rows)
  match=cellfun(@(q)strcmp(q.split,stage)&&q.index==index,registry.rows);
  assert(nnz(match)==1,'g1final:registry','Exactly one registered task required');
  reg=registry.rows{find(match,1)};
 else
  match=strcmp({registry.rows.split},stage)&[registry.rows.index]==index;
  assert(nnz(match)==1,'g1final:registry','Exactly one registered task required');
  reg=registry.rows(find(match,1));
 end
 cfg=bweek3.sample('validation',index,base.controller,reg.base);cfg.b_case_id=reg.case_id;
 cfg.scenario.name=reg.case_id;cfg.sample.split=stage;cfg.w3_split=stage;
 assert(cfg.sample.seed==reg.plant_seed&&cfg.measurement.seed==reg.noise_seed);
 if strcmp(stage,'stress'),cfg=g1final.stress_case(cfg,index,root);end
 for value=c.variants(:)'
  variant=value{1};label=[cfg.b_case_id '__' variant];
  bweek2.write_json(fullfile(root,'evidence',[stage '_progress.json']),struct('status','RUNNING','current',label,'completed',counter,'source_freeze',c.algorithm_manifest));
  fprintf('BEGIN %s %s\n',stage,label);timer=tic;
  r=g1switch.simulate(cfg,variant,p.nodes_s,o);row=bweek4.evaluate(r,variant,o);row.wall_seconds=toc(timer);
  row.fast_activation_updates=sum([r.motion.g1_activation]>.001);row.controller_variant=variant;row.source_protocol=p.version;
  partial=fullfile(out,[label '.partial.mat']);final=fullfile(out,[label '.mat']);
  save(partial,'r','row','-v7');z=load(partial,'row');assert(strcmp(z.row.case_id,cfg.b_case_id));movefile(partial,final);
  rows{end+1}=row;counter=counter+1;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('status','COMMITTED','sha256',bweek4.sha256_file(final),'algorithm_manifest',c.algorithm_manifest,'stage_config',stagefile));
  fprintf('DONE %s peak=%.6f RMSE=%.9f current=%.6f completion=%d failure=%d seconds=%.2f\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.current_peak_A,row.tail_settled_observed,row.failure,row.wall_seconds);
 end
end
assert(counter==2*expected);g1final.verify_manifest(root,c.algorithm_manifest);
if ~strcmp(stage,'calibration'),g1final.verify_manifest(root,c.acceptance_manifest);end
bweek2.write_json(fullfile(root,'evidence',[stage '_progress.json']),struct('status','NUMERICAL_COMPLETE_NATURAL_EXIT_PENDING','completed',counter,'source_freeze_verified',true));
end
