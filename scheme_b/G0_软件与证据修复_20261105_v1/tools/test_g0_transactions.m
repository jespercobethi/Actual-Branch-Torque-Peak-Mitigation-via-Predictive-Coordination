function test_g0_transactions()
base=fileparts(mfilename('fullpath'));code=fullfile(fileparts(base),'work');addpath(fullfile(code,'matlab'));
root=fullfile(base,'test_runs/transactions');assert(~isfolder(root),'g0:testExists','Use new test folder');mkdir(root);mkdir(fullfile(root,'evidence'));
g0.write_json(fullfile(root,'evidence/run_manifest.json'),struct('manifest_id','fixture_v1'));
rows={};
folder=fullfile(root,'trajectory');mkdir(folder);label='synthetic';
r=struct('t',(0:.1:.2)','x',zeros(3,14));row=struct('case_id','SYN001','wall_seconds',.1,'numeric_failure_steps',0,'candidate_numeric_failures',0,'legacy_software_failure',0,'value',pi,'missing_value',NaN);regression=struct('applicable',false);
save(fullfile(folder,[label '.mat']),'r','row','regression','-v7');before=g0.sha256(fullfile(folder,[label '.mat']));
rows{end+1}=ck('recover_after_MAT_before_CSV_DONE',g0.task_ready(root,folder,label,'trajectory'));
a=g0.artifacts(folder,label,'trajectory');rows{end+1}=ck('recovery_does_not_resimulate_or_rewrite_MAT',strcmp(before,g0.sha256(a.mat)));
dh=g0.sha256(a.done);ch=g0.sha256(a.csv);rows{end+1}=ck('duplicate_resume_skips_committed_artifacts',g0.task_ready(root,folder,label,'trajectory')&&strcmp(dh,g0.sha256(a.done))&&strcmp(ch,g0.sha256(a.csv)));
% A missing committed CSV is reported, not silently counted as a completed task.
movefile(a.csv,[a.csv '.held']);rows{end+1}=err('missing_committed_CSV_fails_closed',@()g0.task_ready(root,folder,label,'trajectory'),'g0:committedMissing');movefile([a.csv '.held'],a.csv);
fid=fopen(a.csv,'a');fprintf(fid,'CORRUPTION');fclose(fid);rows{end+1}=err('corrupt_committed_CSV_fails_closed',@()g0.task_ready(root,folder,label,'trajectory'),'g0:committedCorrupt');
folder=fullfile(root,'window');mkdir(folder);label='window_fixture';T=table([0;.1],[.001;.005],[1;2],[NaN;pi],'VariableNames',{'start_s','node_s','context','error'});C=table(true(2,1),'VariableNames',{'passed'});windows=struct('fixture',true);src='synthetic_no_user_data';
save(fullfile(folder,[label '.mat']),'T','C','windows','src','-v7');
fid=fopen(fullfile(folder,[label '_errors.csv']),'w');fprintf(fid,'TORN_PARTIAL_CSV');fclose(fid);
rows{end+1}=ck('window_save_then_torn_CSV_recovers',g0.task_ready(root,folder,label,'window'));
a=g0.artifacts(folder,label,'window');z=jsondecode(fileread(a.done));z.manifest_id='wrong_fixture';g0.write_json(a.done,z);
rows{end+1}=err('task_manifest_mismatch_rejected',@()g0.task_ready(root,folder,label,'window'),'g0:manifestMismatch');
folder=fullfile(root,'failed');mkdir(folder);g0.write_json(fullfile(folder,'failed_fixture_FAILED.json'),struct('status','FAILED'));
rows{end+1}=err('FAILED_receipt_is_not_silently_retried',@()g0.task_ready(root,folder,'failed_fixture','window'),'g0:failedTask');
folder=fullfile(root,'partial');mkdir(folder);save(fullfile(folder,'partial_fixture.partial.mat'),'T');
rows{end+1}=ck('partial_MAT_never_counts_as_DONE',~g0.task_ready(root,folder,'partial_fixture','window'));
folder=fullfile(root,'invalid');mkdir(folder);fid=fopen(fullfile(folder,'invalid.mat'),'w');fprintf(fid,'BROKEN');fclose(fid);
rows{end+1}=err('uncommitted_corrupt_MAT_preserved_for_review',@()g0.task_ready(root,folder,'invalid','window'),'g0:uncommittedCorrupt');
folder=fullfile(root,'orphan');mkdir(folder);writetable(T,fullfile(folder,'orphan_errors.csv'));
rows{end+1}=err('CSV_without_MAT_is_not_accepted',@()g0.task_ready(root,folder,'orphan','window'),'g0:orphanCSV');
checks=struct2table([rows{:}]);writetable(checks,fullfile(root,'transaction_checks.csv'));
report=struct('checks',height(checks),'passed',sum(checks.passed),'all_passed',all(checks.passed),'scope','Synthetic fault injection, no user simulation outputs copied');g0.write_json(fullfile(root,'transaction_checks.json'),report);disp(report);assert(report.all_passed);
end
function r=ck(name,passed),r=struct('name',name,'passed',logical(passed),'detail','');end
function r=err(name,fn,id)
actual='NO_ERROR';try,fn();catch ME,actual=ME.identifier;end
r=struct('name',name,'passed',strcmp(actual,id),'detail',actual);
end
