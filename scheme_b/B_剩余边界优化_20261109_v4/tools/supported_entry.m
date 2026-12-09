b4_settings=settings;
root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B_剩余边界优化_20261109_v4';assert(batchStartupOptionUsed&&usejava('jvm'));addpath([root '/src']);setup_g1();
gmonsupported.run_fresh();
bweek2.write_json(fullfile(root,'evidence/supported_numerical_done.json'),struct('status','NUMERICAL_COMPLETE_WAITING_INDEPENDENT_AUDIT','tasks',56,'settings_initialized_before_workload',true));
while ~isfile(fullfile(root,'evidence/supported_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/supported_parent_failure.json')),error('gmonsupported:audit','Independent parent audit failed');end
 pause(.25);
end
fprintf('SUPPORTED_BATCH_RETURNING_AFTER_INDEPENDENT_AUDIT\n');
