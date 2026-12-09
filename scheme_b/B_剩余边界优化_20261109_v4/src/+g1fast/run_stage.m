function run_stage(stage,protocolfile)
root=setup_g1();addpath(fullfile(root,'native/bin'));assert(startsWith(which('qp_box3_mex'),fullfile(root,'native/bin')));p=jsondecode(fileread(fullfile(root,'config',protocolfile)));
registry=jsondecode(fileread(fullfile(root,'config/split_registry.json')));o=g1e.options(p);
out=fullfile(root,'results',stage);assert(~isfolder(out),'g1:overwrite','Fresh run directory required');mkdir(out);
if startsWith(stage,'pilot_round1'),test_g1_regression(root,o,p.nodes_s);indices=p.pilot_cases;variants=p.pilot_variants;split='development';
else,indices=p.stage.indices;variants=p.stage.variants;split=p.stage.split;end
assert(strcmp(split,'development')||strcmp(p.validation_status,'UNLOCKED_AFTER_SOURCE_AND_CALIBRATION_FREEZE'),'g1:locked','Calibration/validation are locked');
if strcmp(stage,'blade_support_pilot'),test_g1e_regression(root,o,p.nodes_s);end
base=coord.case_config('C02');rows={};counter=0;
for i=indices(:)'
 reg=registry.rows(find(strcmp({registry.rows.split},split)&[registry.rows.index]==i,1));
 cfg=bweek3.sample('validation',i,base.controller,reg.base);cfg.b_case_id=reg.case_id;
 cfg.scenario.name=reg.case_id;cfg.sample.split=split;cfg.w3_split=split;
 assert(cfg.sample.seed==reg.plant_seed&&cfg.measurement.seed==reg.noise_seed);
 for item=variants(:)'
  variant=item{1};label=[cfg.b_case_id '__' variant];
  bweek2.write_json(fullfile(root,'evidence',[stage '_progress.json']),struct('status','RUNNING','current',label,'completed',counter));
  fprintf('BEGIN %s\n',label);timer=tic;r=g1fast.simulate(cfg,variant,p.nodes_s,o);
  row=bweek4.evaluate(r,variant,o);row.wall_seconds=toc(timer);
  row.fast_activation_updates=sum([r.motion.g1_activation]>.001);
  row.fast_activation_max=max([r.motion.g1_activation]);row.budget_min_Nms=min([r.motion.g1_credit_Nms]);row.budget_max_Nms=max([r.motion.g1_credit_Nms]);
  row.controller_variant=variant;row.source_protocol=p.version;
  temp=fullfile(out,[label '.tmp.mat']);final=fullfile(out,[label '.mat']);
  save(temp,'r','row','-v7');z=load(temp,'row');assert(strcmp(z.row.case_id,cfg.b_case_id));movefile(temp,final);
  rows{end+1}=row;counter=counter+1;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('status','COMMITTED','sha256',bweek4.sha256_file(final),'protocol',protocolfile));
  fprintf('DONE %s peak=%.3f RMSE=%.9f current=%.6f reverse=%.4f active=%d seconds=%.2f\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.current_peak_A,row.reverse_duration_s,row.fast_activation_updates,row.wall_seconds);
 end
end
bweek2.write_json(fullfile(root,'evidence',[stage '_progress.json']),struct('status','NUMERICAL_COMPLETE_NATURAL_EXIT_PENDING','completed',counter));
end
