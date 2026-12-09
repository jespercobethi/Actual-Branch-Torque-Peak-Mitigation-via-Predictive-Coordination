$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent;$project=Split-Path $base -Parent
$oldRun=Join-Path $base 'runs/numerical_session_v10_20261107'
$run=Join-Path $base 'runs/long_session_exit_v11_20261107'
$code=Join-Path $base 'work';$prefs='E:/G0_Long_Session_Exit_Preferences_20261107'
$matlab='E:/matlab/bin/matlab.exe';$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$analysisPython=Join-Path $base 'diagnostics_20261107/.venv/Scripts/python.exe'
$protocol=Join-Path $base 'docs/G0长会话退出验收协议_20261107.md'
if((Test-Path -LiteralPath $run) -or (Test-Path -LiteralPath $prefs)){throw 'Preserve an existing exit-gate run; do not silently restart'}
function MPath($s){$s.Replace('\','/').Replace("'","''")}
function Json($path,$value){$tmp=$path+'.partial';$value|ConvertTo-Json -Depth 35|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $path -Force}
function Files($root){
 $items=@();foreach($dir in @('matlab','config','vendor','dependency')){foreach($f in Get-ChildItem -LiteralPath (Join-Path $root $dir) -File -Recurse){$items+=@{path=$f.FullName.Substring($root.Length+1).Replace('\','/');sha256=(Get-FileHash -LiteralPath $f.FullName).Hash.ToLowerInvariant();bytes=$f.Length}}}
 $f=Get-Item -LiteralPath (Join-Path $root 'build_week4_summary.py');$items+=@{path='build_week4_summary.py';sha256=(Get-FileHash -LiteralPath $f.FullName).Hash.ToLowerInvariant();bytes=$f.Length};return @($items|Sort-Object {$_.path})
}
New-Item -ItemType Directory -Path $run|Out-Null;New-Item -ItemType Directory -Path $prefs|Out-Null
foreach($dir in @('matlab','config','vendor','dependency')){Copy-Item -LiteralPath (Join-Path $code $dir) -Destination (Join-Path $run $dir) -Recurse}
Copy-Item -LiteralPath (Join-Path $code 'build_week4_summary.py') -Destination $run
foreach($dir in @('evidence','logs','results','runner_scripts')){New-Item -ItemType Directory -Path (Join-Path $run $dir)|Out-Null}
. (Join-Path $base 'tools/runtime_identity.ps1')
$identity=Get-G0RuntimeIdentity -MatlabExe $matlab -PythonExe $python
$verificationPaths=@('tools/run_long_session_exit_gate.ps1','tools/runtime_identity.ps1','tests/verify_long_session_signals.m','diagnostics_20261107/audit_long_session_exit.py','diagnostics_20261107/verify_long_session_exit_outputs.py','tools/verify_derived_outputs.py','diagnostics_20261107/requirements_frozen.txt')
$verification=@($verificationPaths|ForEach-Object{@{path=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $base $_)).Hash.ToLowerInvariant()}})
$source=Files $code
$payload=(($source|ForEach-Object{$_.path+'|'+$_.sha256})-join "`n")+"`nRUN=$run`nENTRY=single_long_batch_natural_exit`nJVM=true`nPREF=$prefs`nPROTOCOL=$((Get-FileHash -LiteralPath $protocol).Hash)"
$hasher=[Security.Cryptography.SHA256]::Create();try{$id=([BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($payload)))).Replace('-','').ToLowerInvariant()}finally{$hasher.Dispose()}
$manifest=@{schema='g0_long_session_exit_gate_v1';manifest_id=$id;run_root=$run;code_root=$code;project_root=$project;source_files=$source;runtime_identity=$identity;entry_mode='single_long_batch_natural_exit';java_vm_enabled=$true;preference_isolation_root=$prefs;automatic_exit_after_independent_audit=$true;protocol_sha256=(Get-FileHash -LiteralPath $protocol).Hash.ToLowerInvariant();verification_sources=$verification;eligible_for_overall_G0_pass_only_after_all_exit_checks=$true;full_G0_pass=$false;old_trajectory_files_reused=$false}
$oldManifest=Get-Content -LiteralPath (Join-Path $oldRun 'evidence/run_manifest.json') -Raw|ConvertFrom-Json
$session=[IO.File]::ReadAllText((Join-Path $oldRun 'runner_scripts/persistent_numerical_session.m'))
$session=$session.Replace((MPath $oldRun),(MPath $run)).Replace('E:/G0_Persistent_Numerical_Preferences_20261107',(MPath $prefs)).Replace($oldManifest.manifest_id,$id)
$session=$session.Replace("assert(~batchStartupOptionUsed && usejava('jvm'));","assert(batchStartupOptionUsed && usejava('jvm'));")
$session=$session.Replace("fprintf('NUMERICAL_PRODUCER_FINISHED: MATLAB intentionally remains open; overall G0 has NOT passed.\n');",@"
while ~isfile('$(MPath $run)/evidence/exit_authorized_after_audit.json')
 if isfile('$(MPath $run)/evidence/session_parent_failure.json'),error('g0:auditFailure','Independent audit failed');end
 pause(.25);
end
g0.write_json('$(MPath $run)/evidence/NATURAL_EXIT_INTENT.json',struct('manifest_id','$id','after_full_numerical_audit',true));
fprintf('LONG_SESSION_RETURNING_FOR_NATURAL_BATCH_EXIT\n');
"@)
$session=$session.Replace("'automatic_exit',false","'automatic_exit',true")
$needle="g0.write_json('$(MPath $run)/evidence/NUMERICAL_SESSION_FAILED.json',struct('status','FAILED','identifier',g0_session_error.identifier,'report',getReport(g0_session_error,'extended','hyperlinks','off'),'full_G0_pass',false));"
if(-not $session.Contains($needle)){throw 'Expected copied session catch block is missing'}
$session=$session.Replace($needle,$needle+"`n rethrow(g0_session_error);")
$scriptPath=Join-Path $run 'runner_scripts/long_session_exit_workload.m'
[IO.File]::WriteAllText($scriptPath,$session,[Text.UTF8Encoding]::new($false))
$manifest.session_script_sha256=(Get-FileHash -LiteralPath $scriptPath).Hash.ToLowerInvariant()
Json (Join-Path $run 'evidence/exit_gate_plan.json') $manifest
$statusPath=Join-Path $base 'evidence/long_session_exit_gate_status.json'
$records=@();$phase='PREPARING';$mainProcess=$null
function Status($state,$detail){Json $statusPath @{status=$state;phase=$script:phase;owner_pid=$PID;run_root=$run;updated_utc=[DateTime]::UtcNow.ToString('o');detail=$detail;full_G0_pass=$false}}
function Check-Sources {
 foreach($item in $verification){if((Get-FileHash -LiteralPath (Join-Path $base $item.path)).Hash.ToLowerInvariant() -ne $item.sha256){throw "Exit validation source changed: $($item.path)"}}
 foreach($item in $source){if((Get-FileHash -LiteralPath (Join-Path $code $item.path)).Hash.ToLowerInvariant() -ne $item.sha256){throw "Producer source/config changed: $($item.path)"}}
}
function Exit-Session($name,$command,$expected,$minutes){
 $private=Join-Path $prefs $name;New-Item -ItemType Directory -Path $private|Out-Null
 $batch="g0_settings=settings;assert(batchStartupOptionUsed&&usejava('jvm'));assert(strcmpi(strrep(matlabroot,'\','/'),'E:/matlab'));assert(strcmpi(strrep(prefdir,'\','/'),'$(MPath $private)'));$command;"
 [IO.File]::WriteAllText((Join-Path $run ('runner_scripts/'+$name+'.m')),$batch,[Text.UTF8Encoding]::new($false))
 $log=Join-Path $run ('logs/'+$name+'.log');$started=[DateTime]::UtcNow.ToString('o')
 $proc=Start-Process -FilePath $matlab -ArgumentList @('-wait','-batch',('"'+$batch+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$private} -WorkingDirectory $run -WindowStyle Hidden -PassThru
 Status 'RUNNING' "$name started, PID=$($proc.Id)"
 $limit=(Get-Date).AddMinutes($minutes);$timeout=$false
 while(-not $proc.HasExited){if((Get-Date) -gt $limit){$timeout=$true;break};Start-Sleep -Seconds 2}
 if($timeout){$script:records+=@{name=$name;pid=$proc.Id;expected_exit_code=$expected;timeout=$true;exit_code=$null;log=$log};Json (Join-Path $run 'evidence/exit_process_receipts.json') $script:records;throw "$name exceeded its budget; no success is recorded"}
 $proc.WaitForExit();$script:records+=@{name=$name;pid=$proc.Id;expected_exit_code=$expected;exit_code=$proc.ExitCode;timeout=$false;log=$log;started_utc=$started;finished_utc=[DateTime]::UtcNow.ToString('o')}
 Json (Join-Path $run 'evidence/exit_process_receipts.json') $script:records
 if($proc.ExitCode -ne $expected){throw "$name actual exit=$($proc.ExitCode), expected=$expected"}
 if($expected -eq 1 -and (Get-Content -LiteralPath $log -Raw) -notmatch 'G0_EXIT_GATE_EXPECTED_ERROR'){throw 'The nonzero error session did not contain the expected logical error'}
}
try {
 $phase='FULL_NUMERICAL_PRODUCTION';Status 'RUNNING' 'Fresh complete long batch session; wait for independent numerical audit before natural exit'
 $log=Join-Path $run 'logs/long_producer.log';$started=[DateTime]::UtcNow.ToString('o')
 $command="run('$(MPath $scriptPath)');"
 $mainProcess=Start-Process -FilePath $matlab -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $run -WindowStyle Hidden -PassThru
 $sealed=$false;$summarized=$false;$exitRequested=$false;$deadline=(Get-Date).AddHours(6)
 while($true){
  if($mainProcess.HasExited){
   $mainProcess.WaitForExit();$records+=@{name='full_numerical_producer';pid=$mainProcess.Id;expected_exit_code=0;exit_code=$mainProcess.ExitCode;timeout=$false;log=$log;started_utc=$started;finished_utc=[DateTime]::UtcNow.ToString('o')}
   Json (Join-Path $run 'evidence/exit_process_receipts.json') $records
   if(-not $exitRequested -or $mainProcess.ExitCode -ne 0){throw "Complete producer exited prematurely or abnormally: $($mainProcess.ExitCode)"};break
  }
  if(Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_SESSION_FAILED.json')){throw 'Producer reported an error; no exit success is accepted'}
  if((Get-Date) -gt $deadline){throw 'Full-session budget reached; process is not killed or declared successful'}
  if(-not $sealed -and (Test-Path -LiteralPath (Join-Path $run 'evidence/session_prepared.json'))){
   $actual=Get-Content -LiteralPath (Join-Path $run 'evidence/session_prepared.json') -Raw|ConvertFrom-Json
   if(-not $actual.jvm_enabled -or -not $actual.batch_startup_option_used -or $actual.actual_root.TrimEnd('\','/') -ine 'E:\matlab'){throw 'Actual long-session runtime mismatches the declared protocol'}
   $manifest.run_files=Files $run;Json (Join-Path $run 'evidence/run_manifest.json') $manifest
   Json (Join-Path $run 'evidence/session_snapshot_committed.json') @{manifest_id=$id;source_and_config_sealed=$true}
   $sealed=$true
  }
  if(-not $summarized -and (Test-Path -LiteralPath (Join-Path $run 'evidence/session_summary_requested.json'))){
   $phase='DERIVED_SUMMARY';Status 'RUNNING' 'Building complete derived summary while MATLAB remains in the declared session'
   & $python (Join-Path $run 'build_week4_summary.py');if($LASTEXITCODE -ne 0){throw 'Derived summary failed'}
   Json (Join-Path $run 'evidence/session_summary_done.json') @{summary_exit_code=0};$summarized=$true
  }
  if(-not $exitRequested -and (Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_PRODUCER_DONE.json'))){
   $phase='INDEPENDENT_NUMERICAL_AUDIT';Status 'RUNNING' 'Reading all new/frozen arrays and metrics before allowing process exit'
   Check-Sources
   & $analysisPython (Join-Path $base 'diagnostics_20261107/audit_long_session_exit.py');if($LASTEXITCODE -ne 0){throw 'Independent exact signal audit failed'}
   & $analysisPython (Join-Path $base 'diagnostics_20261107/verify_long_session_exit_outputs.py');if($LASTEXITCODE -ne 0){throw 'Independent metrics/derived audit failed'}
   Check-Sources;$phase='CAPTURING_PRODUCER_EXIT';$exitRequested=$true
   Json (Join-Path $run 'evidence/exit_authorized_after_audit.json') @{manifest_id=$id;numerical_audit_passed=$true;expected_exit_code=0}
   $deadline=(Get-Date).AddMinutes(3);Status 'RUNNING' 'Numerical audit passed; capturing actual natural-batch exit code'
  }
  Start-Sleep -Seconds 3
 }
 Check-Sources
 foreach($i in 1,2){
  $phase='FULL_READBACK_'+$i
  $out=Join-Path $run ('evidence/exit_gate_readback_'+$i);New-Item -ItemType Directory -Path $out|Out-Null
  Exit-Session ('readback_'+$i) "addpath('$(MPath (Join-Path $base 'tests'))');verify_long_session_signals('$(MPath $run)','$(MPath $out)');" 0 40
  $q=Get-Content -LiteralPath (Join-Path $out 'part_01.json') -Raw|ConvertFrom-Json
  if(-not $q.all_exact -or $q.trajectories -ne 176 -or $q.diagnostic_mismatches -ne 0 -or $q.new_false_feasible -ne 0){throw "Readback $i signal/diagnostic proof incomplete"}
  Check-Sources
 }
 $phase='EXPECTED_ERROR_EXIT'
 Exit-Session 'expected_error' "error('g0:expected','G0_EXIT_GATE_EXPECTED_ERROR');" 1 3
 Check-Sources
 if($records.Count -ne 4 -or (@($records|ForEach-Object {$_.exit_code}) -join ',') -ne '0,0,0,1'){throw 'Required process exit sequence was not observed'}
 Json (Join-Path $run 'evidence/LONG_SESSION_EXIT_GATE_DONE.json') @{status='DECLARED_LONG_SESSION_NUMERICAL_AND_EXIT_GATE_PASS';manifest_id=$id;full_G0_pass=$false;required_exit_codes=@(0,0,0,1);actual_exit_codes=@($records|ForEach-Object {$_.exit_code});protocol_sha256=$manifest.protocol_sha256;verification_source_hashes_match=$true;producer_and_config_hashes_match=$true;native_vendor_root_cause_resolved=$false;legacy_short_process_route_supported=$false;processes=$records;completed_utc=[DateTime]::UtcNow.ToString('o')}
 $phase='EXIT_GATE_COMPLETE';Status 'EXIT_GATE_PASSED_PENDING_FINAL_G0_SEAL' 'All declared exits captured; final G0 decision still requires every numerical/code/environment condition'
} catch {
 Json (Join-Path $run 'evidence/session_parent_failure.json') @{status='FAILED';error=($_|Out-String);full_G0_pass=$false}
 Status 'FAILED' ($_|Out-String)
 throw
}
