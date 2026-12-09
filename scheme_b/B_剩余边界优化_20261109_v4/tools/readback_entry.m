b4_settings=settings;
root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B_剩余边界优化_20261109_v4';addpath([root '/src']);setup_g1();
files=dir(fullfile(root,'results/fresh_monitor/*.mat'));assert(numel(files)==56);checks=0;
fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
for k=1:56
 a=load(fullfile(files(k).folder,files(k).name),'r');b=load(fullfile(root,'results/fresh_monitor_supported',files(k).name),'r');
 for j=1:numel(fields),assert(isequaln(a.r.(fields{j}),b.r.(fields{j})));checks=checks+1;end
 assert(isequaln(cat(3,a.r.motion.g4_monitor_predictions),cat(3,b.r.motion.g4_monitor_predictions)));checks=checks+1;
 bweek2.write_json(fullfile(root,'evidence/readback_matlab_progress.json'),struct('completed',k,'total',56,'exact_array_checks',checks));fprintf('READBACK %d/56\n',k);
end
bweek2.write_json(fullfile(root,'evidence/readback_matlab_done.json'),struct('tasks',56,'exact_array_checks',checks,'native_MEX_loaded_or_executed',false,'large_CLR_hash_calls',false,'producer_exit_gate_reclassified',false));
while ~isfile(fullfile(root,'evidence/readback_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/readback_parent_failure.json')),error('b4:readback','Independent Python readback failed');end
 pause(.25);
end
fprintf('INDEPENDENT_READBACK_RETURNING_NATURALLY\n');
