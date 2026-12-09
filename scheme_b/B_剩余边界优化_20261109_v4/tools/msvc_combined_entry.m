b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));assert(batchStartupOptionUsed);addpath(fullfile(root,'src'));setup_g1();
gmonmsvc.run_fresh();
bweek2.write_json(fullfile(root,'evidence/msvc_numerical_done.json'),struct('tasks',56,'windows_complete',true,'new_statistical_units',0));
gboundsmsvc.run_fresh();
bweek2.write_json(fullfile(root,'evidence/outer_interval_msvc_numerical_done.json'),struct('tasks',40,'windows_complete',true,'new_independent_outer_interval_units',40));
bweek2.write_json(fullfile(root,'evidence/msvc_combined_numerical_done.json'),struct('tasks',96,'software_known',56,'new_interval_tasks',40));
while ~isfile(fullfile(root,'evidence/msvc_combined_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/msvc_combined_parent_failure.json')),error('gmonmsvc:audit','Independent audit failed');end
 pause(.25);
end
fprintf('MSVC96_RETURNING_FOR_NATURAL_BATCH_EXIT_AFTER_BOTH_AUDITS\n');
