root=fileparts(fileparts(mfilename('fullpath')));old=fullfile(fileparts(root),'B_剩余边界优化_20261109_v4');g1root=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
addpath(fullfile(old,'src'));setup_g1();addpath(fullfile(root,'src'));
spec=jsondecode(fileread(fullfile(root,'config/v6_protocol.json')));
for k=1:numel(spec.control.pilot_cases)
 id=spec.control.pilot_cases{k};folder='validation';if id(1)=='S',folder='stress';end
 q=load(fullfile(g1root,'results',folder,[id '__blade_handoff.mat']),'r');cfg=q.r.cfg;job=struct('case_id',id,'role','OBSERVED_CONTROL_DEVELOPMENT','outer_interval',false);
 export_cfg_input(cfg,job,'E:/B_five_optimization_20261110_v6/inputs_development',false);fprintf('EXPORTED_DEV %s\n',id);clear q cfg;
end
