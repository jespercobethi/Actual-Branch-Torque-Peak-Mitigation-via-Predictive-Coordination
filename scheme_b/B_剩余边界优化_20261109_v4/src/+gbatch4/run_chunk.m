function run_chunk(root,index,runid)
assert(index>=1&&index<=24&&index==round(index));assert(~isempty(regexp(runid,'^bounded_msvc4_[a-zA-Z0-9_]+$','once')));
addpath(fullfile(root,'native/bin/msvc3'));spec=jsondecode(fileread(fullfile(root,'config/bounded_msvc4_protocol.json')));jobs=spec.jobs;
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);o.monitor_weight=1;coeff=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');base=coord.case_config('C02');
out=fullfile(root,'results',runid);raw=fullfile(out,'trajectories');win=fullfile(out,'windows');chunks=fullfile(out,'chunks');for d={raw,win,chunks},if ~isfolder(d{1}),mkdir(d{1});end,end
rows={};labels={};
for number=(index-1)*4+(1:4)
 job=jobs(number);id=job.case_id;target=fullfile(raw,[id '__blade_handoff.mat']);assert(~isfile(target),'Bounded output already exists');
 cfg=bweek3.sample('validation',job.sample_index,base.controller,job.seed_base);cfg.b_case_id=id;cfg.scenario.name=id;cfg.sample.split=job.sample_split;cfg.w3_split=job.sample_split;
 if strcmp(job.cohort,'stress'),cfg=g1final.stress_case(cfg,job.sample_index,root);end
 assert(cfg.sample.seed==job.seed_base+job.sample_index&&cfg.measurement.seed==job.seed_base*1000+job.sample_index);
 fprintf('BOUNDED_CHUNK %d BEGIN %s\n',index,id);clock=tic;r=gmonmsvc.simulate(cfg,'blade_handoff',p.nodes_s,o);
 if job.outer_interval
  for mi=1:numel(r.motion)
   [lo,hi]=gbounds.forecast_intervals(r.motion(mi).b_node_predictions,r.motion(mi).g4_monitor_predictions,r.motion(mi).w4_context,coeff.c);
   r.motion(mi).g4_outer_lower_Nm=lo;r.motion(mi).g4_outer_upper_Nm=hi;
  end
 end
 row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(clock);row.monitor_cohort=job.cohort;save(target,'r','row','-v7');
 gbatch4.commit_windows(root,r,win,[id '__blade_handoff']);rows{end+1}=row;labels{end+1}=id;
 fprintf('BOUNDED_CHUNK %d DONE %s\n',index,id);clear r row cfg;
end
writetable(struct2table([rows{:}]),fullfile(chunks,sprintf('%03d_summary.csv',index)));
bweek2.write_json(fullfile(chunks,sprintf('%03d_NUMERICAL_DONE.json',index)),struct('chunk',index,'tasks',4,'cases',{labels},'all_windows_complete',true,'hashing_external_after_exit',true,'actual_version',version,'actual_root',matlabroot,'jvm_enabled',usejava('jvm')));
end
