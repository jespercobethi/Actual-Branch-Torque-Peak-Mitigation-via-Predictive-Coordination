function run_development_round2()
root=setup_repair();protocol=jsondecode(fileread(fullfile(root,'config/control_protocol_round2.json')));
registry=jsondecode(fileread(fullfile(root,'config/split_registry.json')));
out=fullfile(root,'results/development_round2');assert(~isfolder(out),'repair:overwrite','Fresh output required');mkdir(out);
o=struct('limit_Nm',protocol.limit_Nm,'margin_Nm',zeros(3,numel(protocol.nodes_s)),...
 'audit_margin_Nm',zeros(3,numel(protocol.nodes_s)),'guard',struct('raw_error_deg',.05,'reverse_speed_deg_s',.05,'load_utilization_max',.85),...
 'diagnostics',struct('output_tolerance_Nm',.02,'vector_tolerance_Nm',.02,'total_tolerance_Nm',.02),...
 'secondary_headroom_Nm',protocol.minimax.secondary_headroom_Nm,'activation_peak_fraction',protocol.activation_peak_fraction,'same_state_current_guard',protocol.same_state_current_guard);
addpath(fullfile(root,'tests'));test_control_regression(root,o,protocol.nodes_s);
base=coord.case_config('C02');rows={};counter=0;
for index=protocol.first_batch_cases(:)'
 reg=registry.rows(find(strcmp({registry.rows.split},'development')&[registry.rows.index]==index,1));
 cfg=bweek3.sample('validation',index,base.controller,reg.base);cfg.b_case_id=reg.case_id;
 cfg.scenario.name=reg.case_id;cfg.sample.split='development';cfg.w3_split='development';
 assert(cfg.sample.seed==reg.plant_seed&&cfg.measurement.seed==reg.noise_seed);
 for item=protocol.first_round_variants(:)'
  variant=item{1};label=[cfg.b_case_id '__' variant];
  bweek2.write_json(fullfile(root,'evidence/control_progress_round2.json'),struct('status','RUNNING','current',label,'completed',counter));
  fprintf('BEGIN %s\n',label);clock=tic;
  r=simulate_repair(cfg,variant,protocol.nodes_s,o);
  row=bweek4.evaluate(r,variant,o);row.wall_seconds=toc(clock);
  row.same_state_total_residual_Nm=max([r.motion.repair_total_residual_Nm]);
  row.online_minimax_numeric_failures=sum([r.motion.repair_numeric_failure]);
  temp=fullfile(out,[label '.tmp.mat']);final=fullfile(out,[label '.mat']);
  save(temp,'r','row','-v7');check=load(temp,'row');assert(strcmp(check.row.case_id,cfg.b_case_id));
  movefile(temp,final);rows{end+1}=row;counter=counter+1;
  writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('status','COMMITTED','sha256',bweek4.sha256_file(final),'wall_seconds',row.wall_seconds));
  fprintf('DONE %s peak=%.6f RMSE=%.9f vector=%d numeric=%d seconds=%.2f\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.vector_intervened_updates,row.online_minimax_numeric_failures,row.wall_seconds);
 end
end
bweek2.write_json(fullfile(root,'evidence/control_progress_round2.json'),struct('status','NUMERICAL_COMPLETE_EXIT_PENDING','completed',counter));
end
