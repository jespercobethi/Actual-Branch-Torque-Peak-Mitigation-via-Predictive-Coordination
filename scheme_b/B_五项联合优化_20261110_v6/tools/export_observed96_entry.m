b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));old=fullfile(fileparts(root),'B_剩余边界优化_20261109_v4');g1root=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
addpath(fullfile(old,'src'));setup_g1();addpath(fullfile(root,'src'));
for stage={'stress','validation'}
 folder=stage{1};n=16;prefix='S';if strcmp(folder,'validation'),n=80;prefix='V';end
 for k=1:n
  id=sprintf('%s%03d',prefix,k);q=load(fullfile(g1root,'results',folder,[id '__blade_handoff.mat']),'r');cfg=q.r.cfg;
  job=struct('case_id',id,'role','OBSERVED_CONTROL_DEVELOPMENT_EXTENSION','outer_interval',false);
  export_cfg_input_v2(cfg,job,'E:/B_five_optimization_20261110_v6/inputs_observed96',false);fprintf('EXPORTED_OBSERVED %s\n',id);clear q cfg;
 end
end
