function prepare_week4_jobs()
root=bweek4.setup();protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));stages=struct();meta={};
stages.observed_baselines={};stages.ablations={};stages.development={};stages.calibration={};stages.context_development={};stages.validation={};
for cid=protocol.observed_cases(:)'
 label=cid{1};prefix='development';if startsWith(label,'W'),prefix='validation_fresh';end
 src=fullfile(protocol.week3_root,'results/main',[prefix '_' label '__govern_empirical.mat']);z=load(src,'r');cfg=z.r.cfg;P=cfg.controller;
 cfg.w3_split='observed';cfg.w4_old_prefix=prefix;
 for v={'window_cost','govern_full'},stages.observed_baselines{end+1}=job(cfg,v{1});end
 for v={'shadow','authority_base','reference_replay','request_replay'},stages.ablations{end+1}=job(cfg,v{1});end
end
for split={'development','calibration','validation'}
 name=split{1};if strcmp(name,'development'),n=protocol.new_development_n;else,n=protocol.([name '_n']);end
 for i=1:n
  cfg=bweek3.sample('validation',i,P,protocol.seed_bases.(name));prefix='D';if strcmp(name,'calibration'),prefix='K';elseif strcmp(name,'validation'),prefix='F';end
  cfg.b_case_id=sprintf('%s%03d',prefix,i);cfg.scenario.name=cfg.b_case_id;cfg.w3_split=name;cfg.sample.split=name;
  meta{end+1}=struct('case_id',cfg.b_case_id,'split',name,'class',cfg.sample.class,'plant_seed',cfg.sample.seed,'noise_seed',cfg.measurement.seed);
  if strcmp(name,'development')
   for v=protocol.stage1_variants(:)',stages.development{end+1}=job(cfg,v{1});end
   for v=protocol.stage2_variants(:)',stages.context_development{end+1}=job(cfg,v{1});end
  elseif strcmp(name,'calibration'),stages.calibration{end+1}=job(cfg,'window_cost');
  else,for v=protocol.validation_variants(:)',stages.validation{end+1}=job(cfg,v{1});end
  end
 end
end
T=struct2table([meta{:}]);assert(numel(unique(T.plant_seed))==height(T)&&numel(unique(T.noise_seed))==height(T));
writetable(T,fullfile(root,'config/sample_manifest.csv'));save(fullfile(root,'config/prepared_jobs.mat'),'stages','protocol','-v7');
counts=struct();total=0;for field=fieldnames(stages)',counts.(field{1})=numel(stages.(field{1}));total=total+counts.(field{1});end
assert(total==176);counts.total=total;bweek2.write_json(fullfile(root,'config/job_counts.json'),counts);disp(counts);
end
function q=job(cfg,v)
q=struct('cfg',cfg,'variant',v,'label',[cfg.w3_split '_' cfg.b_case_id '__' v]);
end
