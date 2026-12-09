$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$run=Join-Path $base 'runs/full_regression_v9_original_guarded_jvm_20261107'
$matlab='E:/matlab/bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$prefs='E:/G0_MATLAB_Preferences_Full_v9_20261107'
$phase='PREFLIGHT';$lease=$null
$statusPath=Join-Path $base 'evidence/original_guarded_continuation_status.json'
function Status($state,$detail){
 $value=@{status=$state;phase=$script:phase;updated_utc=[DateTime]::UtcNow.ToString('o');owner_pid=$PID;run_root=$run;matlab_executable=$matlab;workers=1;max_tasks_per_process=1;entry_mode='guarded_r';jvm_enabled=$true;preference_isolation_mode='fresh_per_process';preference_isolation_root=$prefs;detail=$detail;full_G0_pass=($state -eq 'DONE')}
 $tmp=$statusPath+'.partial';$value|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $statusPath -Force
}
$paths=@('tools/run_repair_pipeline.ps1','tools/runtime_identity.ps1','tools/accept_g0.ps1','tools/build_g0_report.py','tools/verify_execution_provenance.py','tools/verify_derived_outputs.py','tools/package_g0.py','tools/validate_runtime.ps1','tests/verify_g0_regression.m','tests/merge_regression_parts.py','tests/compare_g0_metrics.py','tests/test_g0_core.m')
$sources=@($paths|ForEach-Object {@{path=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $base $_)).Hash}})
function Check-Sources {foreach($s in $sources){if((Get-FileHash -LiteralPath (Join-Path $base $s.path)).Hash -ne $s.sha256){throw "Guarded continuation source changed: $($s.path)"}}}
try {
 $lease=[IO.File]::Open((Join-Path $base 'evidence/original_guarded_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 $probe=Get-Content -LiteralPath (Join-Path $base 'tests/guarded_interactive_exit_20261107/evidence/guarded_exit_result.json') -Raw|ConvertFrom-Json
 if($probe.status -ne 'GUARDED_INTERACTIVE_8_TASK_PROBE_PASS_FULL_G0_PENDING' -or $probe.native_failed_processes -ne 0){throw 'Guarded eight-task probe is required'}
 $pointer=Get-Content -LiteralPath (Join-Path $base 'official_update/current_runtime_validation.json') -Raw|ConvertFrom-Json
 $validation=Get-Content -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json') -Raw|ConvertFrom-Json
 if($validation.status -ne 'RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING' -or $validation.entry_mode -ne 'guarded_r' -or -not $validation.jvm_enabled -or $validation.actual_root.TrimEnd('\','/') -ine 'E:\matlab'){throw 'Declared guarded-r/JVM runtime validation is required'}
 if((Get-FileHash -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json')).Hash -ne $pointer.runtime_validation_sha256){throw 'Runtime validation receipt changed'}
 $exceptions=Get-Content -LiteralPath (Join-Path $base 'tests/task_exception_propagation_20261107/task_exception_checks.json') -Raw|ConvertFrom-Json
 if($exceptions.passed -ne 2 -or -not $exceptions.after_error_propagated){throw 'Task exception propagation verification is required'}
 $manifest=Get-Content -LiteralPath (Join-Path $run 'evidence/run_manifest.json') -Raw|ConvertFrom-Json
 if($manifest.schema -ne 'g0_run_manifest_v7' -or $manifest.entry_mode -ne 'guarded_r' -or -not $manifest.java_vm_enabled -or $manifest.max_tasks_per_process -ne 1 -or $manifest.workers_concurrent -ne 1){throw 'Preflight manifest does not match the guarded-r/JVM serial protocol'}
 @{created_utc=[DateTime]::UtcNow.ToString('o');sources=$sources;runtime_validation=$pointer;run_root=$run;entry_mode='guarded_r';jvm_enabled=$true;preference_isolation_mode='fresh_per_process';preference_isolation_root=$prefs;workers=1;max_tasks_per_process=1;old_failed_or_probe_trajectories_reused=$false;original_numerical_acceptance_gate_unchanged=$true}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/original_guarded_continuation_plan.json') -Encoding UTF8
 $phase='FULL_176_REGRESSION';Status 'RUNNING' 'Existing MATLAB, verified JVM enabled, guarded-r explicit error exit, fresh preference directory and one task per process'
 & (Join-Path $PSScriptRoot 'run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -CodeRoot (Join-Path $base 'work') -ReferenceRoot (Join-Path (Split-Path $base -Parent) 'week3_20261026_v2') -RunRoot $run -MatlabExe $matlab -PythonExe $python -Stage all -Workers 1 -MaxTasksPerProcess 1 -PreferenceIsolationRoot $prefs -EntryMode guarded_r -UseJvm -Resume
 Check-Sources
 $phase='INDEPENDENT_ACCEPTANCE';Status 'RUNNING' 'All 176 comparisons use the same actual startup/JVM/preference policy and the original exact numerical gate'
 & (Join-Path $PSScriptRoot 'accept_g0.ps1') -RunRoot $run -MatlabExe $matlab -PythonExe $python
 Check-Sources
 $receipt=Get-Content -LiteralPath (Join-Path $base 'G0_ACCEPTANCE_DONE.json') -Raw|ConvertFrom-Json
 if($receipt.status -ne 'G0_PASS' -or [IO.Path]::GetFullPath($receipt.run_root) -ne [IO.Path]::GetFullPath($run)){throw 'Acceptance receipt does not certify the current guarded-r run'}
 $phase='PACKAGE';Status 'RUNNING' 'Building the source and evidence delivery after independent acceptance'
 & $python (Join-Path $PSScriptRoot 'package_g0.py')
 if($LASTEXITCODE -ne 0){throw 'Delivery archive build failed'}
 $phase='COMPLETE';Status 'DONE' 'Only the declared numerical workflow accepted; native vendor root cause and remaining engineering gates stay separate'
} catch {
 Status 'FAILED' ($_|Out-String)
 throw
} finally {if($lease){$lease.Dispose()}}
