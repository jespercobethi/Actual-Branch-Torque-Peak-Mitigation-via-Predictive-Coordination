$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$project=Split-Path $base -Parent
$code=Join-Path $base 'work'
$run=Join-Path $base 'runs/numerical_session_v10_20261107'
$prefs='E:/G0_Persistent_Numerical_Preferences_20261107'
$matlab='E:/matlab/bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
if((Test-Path -LiteralPath $run) -or (Test-Path -LiteralPath $prefs)){throw 'Preserve an existing persistent numerical run; do not silently restart'}
New-Item -ItemType Directory -Path $run|Out-Null
New-Item -ItemType Directory -Path $prefs|Out-Null
foreach($dir in @('matlab','config','vendor','dependency')){Copy-Item -LiteralPath (Join-Path $code $dir) -Destination (Join-Path $run $dir) -Recurse}
Copy-Item -LiteralPath (Join-Path $code 'build_week4_summary.py') -Destination $run
foreach($dir in @('evidence','logs','results','runner_scripts')){New-Item -ItemType Directory -Path (Join-Path $run $dir)|Out-Null}
function MPath($s){$s.Replace('\','/').Replace("'","''")}
function Files($folder){
 $items=@()
 foreach($dir in @('matlab','config','vendor','dependency')){foreach($f in Get-ChildItem -LiteralPath (Join-Path $folder $dir) -File -Recurse){$items+=@{path=$f.FullName.Substring($folder.Length+1).Replace('\','/');bytes=$f.Length;sha256=(Get-FileHash -LiteralPath $f.FullName).Hash.ToLowerInvariant()}}}
 $file=Join-Path $folder 'build_week4_summary.py';$items+=@{path='build_week4_summary.py';bytes=(Get-Item -LiteralPath $file).Length;sha256=(Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant()}
 return @($items|Sort-Object {$_.path})
}
function Json($path,$value){$tmp=$path+'.partial';$value|ConvertTo-Json -Depth 30|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $path -Force}
. (Join-Path $base 'tools/runtime_identity.ps1')
$identity=Get-G0RuntimeIdentity -MatlabExe $matlab -PythonExe $python
$source=Files $code
$signatureText=($source|ForEach-Object{$_.path+'|'+$_.sha256})-join "`n"
$signatureText+="`nRUN=$run`nMODE=persistent_guarded_r`nJVM=true`nPREF=$prefs"
$hasher=[Security.Cryptography.SHA256]::Create();try{$id=([BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($signatureText)))).Replace('-','').ToLowerInvariant()}finally{$hasher.Dispose()}
$manifest=@{schema='g0_persistent_numerical_manifest_v1';manifest_id=$id;run_root=$run;code_root=$code;project_root=$project;reference_root=(Join-Path $project 'week3_20261026_v2');source_files=$source;runtime_identity=$identity;entry_mode='persistent_guarded_r';java_vm_enabled=$true;preference_isolation_mode='single_owned_session_private_directory';preference_isolation_root=$prefs;automatic_process_exit=$false;process_exit_stability_assessed=$false;eligible_for_overall_G0_pass=$false;old_trajectory_files_reused=$false;purpose='Produce the complete numerical evidence without repeatedly exercising the known unstable vendor shutdown path'}
$rootM=MPath $run;$projectM=MPath $project;$referenceM=MPath $manifest.reference_root;$prefM=MPath $prefs
$template=@'
g0_settings=settings;
try
 assert(~batchStartupOptionUsed && usejava('jvm'));
 assert(strcmpi(strrep(matlabroot,'\','/'),'E:/matlab'));
 assert(strcmpi(strrep(prefdir,'\','/'),'__PREF__'));
 addpath('__RUN__/matlab');bweek4.setup();
 prepare_g0_run('__PROJECT__','__RUN__','__REFERENCE__');
 g0.write_json('__RUN__/evidence/session_prepared.json',struct('actual_root',matlabroot,'actual_version',version,'jvm_enabled',usejava('jvm'),'actual_prefdir',prefdir,'batch_startup_option_used',batchStartupOptionUsed));
 while ~isfile('__RUN__/evidence/session_snapshot_committed.json'),pause(.25);end
 g0_z=load('__RUN__/config/prepared_jobs.mat');
 g0_stages={'observed_baselines','ablations','development','calibration','context_development','validation'};
 for g0_si=1:numel(g0_stages)
  g0_stage=g0_stages{g0_si};g0_count=numel(g0_z.stages.(g0_stage));
  for g0_task=1:g0_count
   g0.write_json('__RUN__/evidence/session_progress.json',struct('status','RUNNING','phase',g0_stage,'task',g0_task,'tasks_in_phase',g0_count,'process_exit_assessed',false));
   run_week4_batch(g0_stage,g0_task,g0_count);
  end
  g0.validate_stage('__RUN__',g0_stage);
  if strcmp(g0_stage,'observed_baselines'),check_week4;end
 end
 for g0_target={'calibration','validation'}
  g0_stage=g0_target{1};g0_count=numel(g0_z.stages.(g0_stage));
  for g0_task=1:g0_count
   g0.write_json('__RUN__/evidence/session_progress.json',struct('status','RUNNING','phase',[g0_stage '_windows'],'task',g0_task,'tasks_in_phase',g0_count,'process_exit_assessed',false));
   run_week4_window_audit(g0_stage,g0_task,g0_count);
  end
 end
 extract_week4_events;audit_week4_validation;
 g0.write_json('__RUN__/evidence/session_summary_requested.json',struct('ready',true));
 while ~isfile('__RUN__/evidence/session_summary_done.json')
  if isfile('__RUN__/evidence/session_parent_failure.json'),error('g0:parent','Parent summary/integrity step failed');end
  pause(.25);
 end
 g0.validate_all('__RUN__');
 g0.write_json('__RUN__/evidence/NUMERICAL_PRODUCER_DONE.json',struct('status','NUMERICAL_PRODUCTION_COMPLETED_EXIT_STABILITY_NOT_ASSESSED','manifest_id','__ID__','trajectories',176,'window_audits',104,'controller_checks',214,'actual_root',matlabroot,'actual_version',version,'jvm_enabled',usejava('jvm'),'automatic_exit',false,'full_G0_pass',false));
 fprintf('NUMERICAL_PRODUCER_FINISHED: MATLAB intentionally remains open; overall G0 has NOT passed.\n');
catch g0_session_error
 disp(getReport(g0_session_error,'extended','hyperlinks','off'));
 g0.write_json('__RUN__/evidence/NUMERICAL_SESSION_FAILED.json',struct('status','FAILED','identifier',g0_session_error.identifier,'report',getReport(g0_session_error,'extended','hyperlinks','off'),'full_G0_pass',false));
end
'@
$sessionCode=$template.Replace('__RUN__',$rootM).Replace('__PROJECT__',$projectM).Replace('__REFERENCE__',$referenceM).Replace('__PREF__',$prefM).Replace('__ID__',$id)
$scriptPath=Join-Path $run 'runner_scripts/persistent_numerical_session.m'
[IO.File]::WriteAllText($scriptPath,$sessionCode,[Text.UTF8Encoding]::new($false))
$manifest.session_script_sha256=(Get-FileHash -LiteralPath $scriptPath).Hash.ToLowerInvariant()
Json (Join-Path $run 'evidence/session_plan.json') $manifest
$log=Join-Path $run 'logs/persistent_session.log'
$command="run('$(MPath $scriptPath)');"
$process=Start-Process -FilePath $matlab -ArgumentList @('-wait','-nodesktop','-nosplash','-r',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $run -WindowStyle Normal -PassThru
$statusPath=Join-Path $base 'evidence/persistent_numerical_status.json'
function Status($state,$phase,$detail){Json $statusPath @{status=$state;phase=$phase;owner_pid=$PID;matlab_launcher_pid=$process.Id;run_root=$run;updated_utc=[DateTime]::UtcNow.ToString('o');detail=$detail;full_G0_pass=$false;process_exit_stability_assessed=$false}}
Status 'RUNNING' 'PREPARING_SESSION' 'One persistent MATLAB session, no automatic exit; numerical evidence only'
$deadline=(Get-Date).AddHours(6);$sealed=$false;$summarized=$false
try {
 while($true){
  if($process.HasExited){$process.WaitForExit();throw "Persistent MATLAB exited before numerical completion, exit=$($process.ExitCode)"}
  if(Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_SESSION_FAILED.json')){throw 'Persistent MATLAB reported a scientific/runtime error; preserve the open session and records'}
  if((Get-Date) -gt $deadline){throw 'Six-hour numerical budget reached; session and evidence retained, no success marker created'}
  if(-not $sealed -and (Test-Path -LiteralPath (Join-Path $run 'evidence/session_prepared.json'))){
   $actual=Get-Content -LiteralPath (Join-Path $run 'evidence/session_prepared.json') -Raw|ConvertFrom-Json
   if(-not $actual.jvm_enabled -or $actual.batch_startup_option_used -or $actual.actual_root.TrimEnd('\','/') -ine 'E:\matlab'){throw 'Persistent actor runtime does not match the declared old MATLAB/JVM mode'}
   $manifest.run_files=Files $run
   Json (Join-Path $run 'evidence/run_manifest.json') $manifest
   Json (Join-Path $run 'evidence/session_snapshot_committed.json') @{manifest_id=$id;source_and_config_sealed=$true}
   $sealed=$true;Status 'RUNNING' 'NUMERICAL_PRODUCTION' 'Session prepared and source/config snapshot sealed; no trajectories transplanted'
  }
  if(-not $summarized -and (Test-Path -LiteralPath (Join-Path $run 'evidence/session_summary_requested.json'))){
   Status 'RUNNING' 'PYTHON_SUMMARY' 'All integrations and window audits returned; independently building derived summary'
   & $python (Join-Path $run 'build_week4_summary.py')
   if($LASTEXITCODE -ne 0){throw 'Persistent numerical summary failed'}
   Json (Join-Path $run 'evidence/session_summary_done.json') @{summary_exit_code=0}
   $summarized=$true
  }
  if(Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_PRODUCER_DONE.json')){
   Status 'NUMERICAL_PRODUCER_COMPLETED' 'AWAITING_INDEPENDENT_ARRAY_AUDIT' 'Mathematical production returned; MATLAB remains open. This is not G0 overall acceptance.'
   Write-Output "NUMERICAL_PRODUCER_COMPLETED $run launcher=$($process.Id)";break
  }
  Start-Sleep -Seconds 3
 }
} catch {
 Json (Join-Path $run 'evidence/session_parent_failure.json') @{status='FAILED';error=($_|Out-String);full_G0_pass=$false}
 Status 'FAILED' 'NUMERICAL_SESSION' ($_|Out-String)
 throw
}
