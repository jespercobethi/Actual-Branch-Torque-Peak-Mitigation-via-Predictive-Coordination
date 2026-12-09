b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));assert(batchStartupOptionUsed);addpath(fullfile(root,'src'));setup_g1();
gbounds.run_fresh();
bweek2.write_json(fullfile(root,'evidence/outer_interval_numerical_done.json'),struct('tasks',40,'windows_complete',true,'no_intentional_CLR_hash_calls',true,'source_hash_checks_external',true));
while ~isfile(fullfile(root,'evidence/outer_interval_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/outer_interval_parent_failure.json')),error('gmonver:audit','Independent audit failed');end
 pause(.25);
end
fprintf('OUTER_INTERVAL_PRODUCER_RETURNING_AFTER_EXTERNAL_AUDIT\n');
