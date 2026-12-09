g0_settings=settings;
try
 assert(batchStartupOptionUsed && usejava('jvm'));
 assert(strcmpi(strrep(matlabroot,'\','/'),'E:/matlab'));
 assert(strcmpi(strrep(prefdir,'\','/'),'E:/G0_Long_Session_Exit_Preferences_20261107'));
 addpath('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/matlab');bweek4.setup();
 prepare_g0_run('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调','D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107','D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/week3_20261026_v2');
 g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_prepared.json',struct('actual_root',matlabroot,'actual_version',version,'jvm_enabled',usejava('jvm'),'actual_prefdir',prefdir,'batch_startup_option_used',batchStartupOptionUsed));
 while ~isfile('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_snapshot_committed.json'),pause(.25);end
 g0_z=load('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/config/prepared_jobs.mat');
 g0_stages={'observed_baselines','ablations','development','calibration','context_development','validation'};
 for g0_si=1:numel(g0_stages)
  g0_stage=g0_stages{g0_si};g0_count=numel(g0_z.stages.(g0_stage));
  for g0_task=1:g0_count
   g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_progress.json',struct('status','RUNNING','phase',g0_stage,'task',g0_task,'tasks_in_phase',g0_count,'process_exit_assessed',false));
   run_week4_batch(g0_stage,g0_task,g0_count);
  end
  g0.validate_stage('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107',g0_stage);
  if strcmp(g0_stage,'observed_baselines'),check_week4;end
 end
 for g0_target={'calibration','validation'}
  g0_stage=g0_target{1};g0_count=numel(g0_z.stages.(g0_stage));
  for g0_task=1:g0_count
   g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_progress.json',struct('status','RUNNING','phase',[g0_stage '_windows'],'task',g0_task,'tasks_in_phase',g0_count,'process_exit_assessed',false));
   run_week4_window_audit(g0_stage,g0_task,g0_count);
  end
 end
 extract_week4_events;audit_week4_validation;
 g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_summary_requested.json',struct('ready',true));
 while ~isfile('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_summary_done.json')
  if isfile('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_parent_failure.json'),error('g0:parent','Parent summary/integrity step failed');end
  pause(.25);
 end
 g0.validate_all('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107');
 g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/NUMERICAL_PRODUCER_DONE.json',struct('status','NUMERICAL_PRODUCTION_COMPLETED_EXIT_STABILITY_NOT_ASSESSED','manifest_id','2bc07a057374aa0a135a8e136907822dbc4e880a81ae5987160987e12a62f9a4','trajectories',176,'window_audits',104,'controller_checks',214,'actual_root',matlabroot,'actual_version',version,'jvm_enabled',usejava('jvm'),'automatic_exit',true,'full_G0_pass',false));
 while ~isfile('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/exit_authorized_after_audit.json')
 if isfile('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/session_parent_failure.json'),error('g0:auditFailure','Independent audit failed');end
 pause(.25);
end
g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/NATURAL_EXIT_INTENT.json',struct('manifest_id','2bc07a057374aa0a135a8e136907822dbc4e880a81ae5987160987e12a62f9a4','after_full_numerical_audit',true));
fprintf('LONG_SESSION_RETURNING_FOR_NATURAL_BATCH_EXIT\n');
catch g0_session_error
 disp(getReport(g0_session_error,'extended','hyperlinks','off'));
 g0.write_json('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/runs/long_session_exit_v11_20261107/evidence/NUMERICAL_SESSION_FAILED.json',struct('status','FAILED','identifier',g0_session_error.identifier,'report',getReport(g0_session_error,'extended','hyperlinks','off'),'full_G0_pass',false));
 rethrow(g0_session_error);
end