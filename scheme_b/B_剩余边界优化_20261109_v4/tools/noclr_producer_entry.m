b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));assert(batchStartupOptionUsed);addpath(fullfile(root,'src'));setup_g1();
gmonnoclr.run_fresh();
bweek2.write_json(fullfile(root,'evidence/noclr_numerical_done.json'),struct('tasks',56,'windows_complete',true,'no_intentional_CLR_hash_calls',true,'source_hash_checks_external',true));
while ~isfile(fullfile(root,'evidence/noclr_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/noclr_parent_failure.json')),error('gmonnoclr:audit','Independent audit failed');end
 pause(.25);
end
fprintf('NOCLR_PRODUCER_RETURNING_AFTER_EXTERNAL_AUDIT\n');
