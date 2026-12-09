$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$run=Join-Path $base 'runs/full_regression_v7_original_isolated'
$matlab='E:/matlab/bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$prefs='E:/G0_MATLAB_Preferences_Full_v7_20261106'
$phase='PREFLIGHT';$lease=$null
$statusFile=Join-Path $base 'evidence/original_isolated_continuation_status.json'
function Status($state,$detail){
 $value=@{status=$state;phase=$script:phase;updated_utc=[DateTime]::UtcNow.ToString('o');owner_pid=$PID;run_root=$run;matlab_executable=$matlab;workers=1;max_tasks_per_process=1;preference_isolation_mode='fresh_per_process';preference_isolation_root=$prefs;detail=$detail;full_G0_pass=($state -eq 'DONE')}
 $tmp=$statusFile+'.partial';$value|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $statusFile -Force
}
$paths=@('tools/run_repair_pipeline.ps1','tools/runtime_identity.ps1','tools/accept_g0.ps1','tools/build_g0_report.py','tools/verify_derived_outputs.py','tools/package_g0.py','tools/validate_runtime.ps1','tests/verify_g0_regression.m','tests/merge_regression_parts.py','tests/compare_g0_metrics.py','tests/test_g0_core.m')
$sources=@($paths|ForEach-Object {@{path=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $base $_)).Hash}})
function Check-Sources {foreach($s in $sources){if((Get-FileHash -LiteralPath (Join-Path $base $s.path)).Hash -ne $s.sha256){throw "Isolated continuation source changed: $($s.path)"}}}
try {
 $lease=[IO.File]::Open((Join-Path $base 'evidence/original_isolated_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 $probe=Get-Content -LiteralPath (Join-Path $base 'tests/isolated_preferences_probe_20261106/evidence/preference_probe_result.json') -Raw|ConvertFrom-Json
 if($probe.status -ne 'ISOLATED_PREFERENCES_8_TASK_PROBE_PASS_FULL_G0_PENDING' -or -not $probe.user_preferences_snapshot_unchanged){throw 'Eight-task isolated probe and user-preference integrity are required'}
 $pointer=Get-Content -LiteralPath (Join-Path $base 'official_update/current_runtime_validation.json') -Raw|ConvertFrom-Json
 $validation=Get-Content -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json') -Raw|ConvertFrom-Json
 if($validation.status -ne 'RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING' -or $validation.actual_root.TrimEnd('\','/') -ine 'E:\matlab' -or $validation.preference_isolation_mode -ne 'fresh_per_process'){throw 'Existing MATLAB isolated runtime validation is required'}
 if((Get-FileHash -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json')).Hash -ne $pointer.runtime_validation_sha256){throw 'Runtime validation receipt changed'}
 $manifest=Get-Content -LiteralPath (Join-Path $run 'evidence/run_manifest.json') -Raw|ConvertFrom-Json
 if($manifest.schema -ne 'g0_run_manifest_v6' -or $manifest.preference_isolation_mode -ne 'fresh_per_process' -or $manifest.workers_concurrent -ne 1 -or $manifest.max_tasks_per_process -ne 1){throw 'The committed isolated preflight manifest does not match the declared serial protocol'}
 @{created_utc=[DateTime]::UtcNow.ToString('o');sources=$sources;runtime_validation=$pointer;run_root=$run;workers=1;max_tasks_per_process=1;comparison_tasks_per_process=1;preference_isolation_mode='fresh_per_process';preference_isolation_root=$prefs;original_numerical_acceptance_gate_unchanged=$true;historical_failed_trajectories_reused=$false;probe_trajectories_reused=$false}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/original_isolated_continuation_plan.json') -Encoding UTF8
 $phase='FULL_176_REGRESSION';Status 'RUNNING' 'Existing MATLAB; one task and one concurrent process, with a new ASCII preference directory for every process'
 & (Join-Path $PSScriptRoot 'run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -CodeRoot (Join-Path $base 'work') -ReferenceRoot (Join-Path (Split-Path $base -Parent) 'week3_20261026_v2') -RunRoot $run -MatlabExe $matlab -PythonExe $python -Stage all -Workers 1 -MaxTasksPerProcess 1 -PreferenceIsolationRoot $prefs -Resume
 Check-Sources
 $phase='INDEPENDENT_ACCEPTANCE';Status 'RUNNING' 'All comparisons use the same isolated serial policy; the original exact-array, metric and diagnostic gates are unchanged'
 & (Join-Path $PSScriptRoot 'accept_g0.ps1') -RunRoot $run -MatlabExe $matlab -PythonExe $python
 Check-Sources
 $receipt=Get-Content -LiteralPath (Join-Path $base 'G0_ACCEPTANCE_DONE.json') -Raw|ConvertFrom-Json
 if($receipt.status -ne 'G0_PASS' -or [IO.Path]::GetFullPath($receipt.run_root) -ne [IO.Path]::GetFullPath($run)){throw 'Acceptance receipt does not certify this isolated run'}
 $phase='PACKAGE';Status 'RUNNING' 'Packaging the accepted source and evidence'
 & $python (Join-Path $PSScriptRoot 'package_g0.py')
 if($LASTEXITCODE -ne 0){throw 'Source/evidence delivery package failed'}
 $phase='COMPLETE';Status 'DONE' 'Limited existing-MATLAB isolated workflow accepted; vendor root cause and motor/thermal/performance work remain separate'
} catch {
 Status 'FAILED' ($_|Out-String)
 throw
} finally {if($lease){$lease.Dispose()}}
