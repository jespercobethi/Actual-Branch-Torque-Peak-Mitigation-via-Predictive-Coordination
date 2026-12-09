b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));old=fullfile(fileparts(root),'B_剩余边界优化_20261109_v4');
addpath(fullfile(old,'src'));setup_g1();addpath(fullfile(root,'src'));
spec=jsondecode(fileread(fullfile(root,'config/v6_protocol.json')));assert(isfile(fullfile(root,'config/calibrated_interval.json')));base=coord.case_config('C02');
for cohort={'random','stress'}
 name=cohort{1};n=spec.intervals.independent_random_tasks;seed=spec.intervals.random_seed_base;prefix='H';
 if strcmp(name,'stress'),n=spec.intervals.independent_stress_tasks;seed=spec.intervals.stress_seed_base;prefix='Z';end
 for index=1:n
  cfg=bweek3.sample('validation',index,base.controller,seed);id=sprintf('%s%03d',prefix,index);cfg.b_case_id=id;cfg.scenario.name=id;cfg.sample.split='v6_independent_interval';cfg.w3_split='v6_independent_interval';
  if strcmp(name,'stress'),cfg=g1final.stress_case(cfg,index,old);end
  assert(cfg.sample.seed==seed+index&&cfg.measurement.seed==seed*1000+index);
  job=struct('case_id',id,'cohort',name,'role','NEW_INDEPENDENT_INTERVAL_VALIDATION','outer_interval',true);
  export_cfg_input_v2(cfg,job,'E:/B_five_optimization_20261110_v6/inputs_interval_v2',true);fprintf('EXPORTED_INTERVAL %s\n',id);clear cfg;
 end
end
