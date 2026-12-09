$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$run=Join-Path $base 'runs/full_regression_v6_original_serial'
$matlab='E:/matlab/bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$lease=$null;$phase='PREFLIGHT'
$statusFile=Join-Path $base 'evidence/original_serial_continuation_status.json'
function Status($state,$detail){
 $value=@{status=$state;phase=$script:phase;updated_utc=[DateTime]::UtcNow.ToString('o');owner_pid=$PID;run_root=$run;matlab_executable=$matlab;workers=1;max_tasks_per_process=1;detail=$detail;full_G0_pass=($state -eq 'DONE')}
 $tmp=$statusFile+'.partial';$value|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $statusFile -Force
}
$paths=@('tools/run_repair_pipeline.ps1','tools/runtime_identity.ps1','tools/accept_g0.ps1','tools/build_g0_report.py','tools/verify_derived_outputs.py','tools/package_g0.py','tests/verify_g0_regression.m','tests/merge_regression_parts.py','tests/compare_g0_metrics.py','tests/test_g0_core.m')
$sources=@($paths|ForEach-Object {@{path=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $base $_)).Hash}})
function Check-Sources {foreach($s in $sources){if((Get-FileHash -LiteralPath (Join-Path $base $s.path)).Hash -ne $s.sha256){throw "Serial continuation source changed: $($s.path)"}}}
try {
 $lease=[IO.File]::Open((Join-Path $base 'evidence/original_serial_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 if(Test-Path -LiteralPath $run){throw 'Preserve an existing serial run; do not overwrite or silently restart'}
 $pointer=Get-Content -LiteralPath (Join-Path $base 'official_update/current_runtime_validation.json') -Raw|ConvertFrom-Json
 $validation=Get-Content -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json') -Raw|ConvertFrom-Json
 if($validation.status -ne 'RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING' -or $validation.actual_root.TrimEnd('\','/') -ine 'E:\matlab'){throw 'Original-runtime licensed smoke validation is required'}
 if((Get-FileHash -LiteralPath (Join-Path $pointer.directory 'runtime_validation.json')).Hash -ne $pointer.runtime_validation_sha256){throw 'Runtime validation receipt changed'}
 @{created_utc=[DateTime]::UtcNow.ToString('o');sources=$sources;runtime_validation=$pointer;run_root=$run;workers=1;max_tasks_per_process=1;comparison_tasks_per_process=1;original_numerical_acceptance_gate_unchanged=$true}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/original_serial_continuation_plan.json') -Encoding UTF8
 $phase='FULL_176_REGRESSION';Status 'RUNNING' 'Using the existing licensed MATLAB; one task per process and one concurrent process, with all historical failures preserved'
 & (Join-Path $PSScriptRoot 'run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -CodeRoot (Join-Path $base 'work') -ReferenceRoot (Join-Path (Split-Path $base -Parent) 'week3_20261026_v2') -RunRoot $run -MatlabExe $matlab -PythonExe $python -Stage all -Workers 1 -MaxTasksPerProcess 1
 Check-Sources
 $phase='INDEPENDENT_ACCEPTANCE';Status 'RUNNING' 'All 176 independent comparison processes are serial; the 2992/2816 exact-array and diagnostic gates remain unchanged'
 & (Join-Path $PSScriptRoot 'accept_g0.ps1') -RunRoot $run -MatlabExe $matlab -PythonExe $python
 Check-Sources
 $receipt=Get-Content -LiteralPath (Join-Path $base 'G0_ACCEPTANCE_DONE.json') -Raw|ConvertFrom-Json
 if($receipt.status -ne 'G0_PASS' -or [IO.Path]::GetFullPath($receipt.run_root) -ne [IO.Path]::GetFullPath($run)){throw 'G0 receipt does not certify this serial run'}
 $phase='PACKAGE';Status 'RUNNING' 'Packaging only after the unchanged numerical acceptance gate passes'
 & $python (Join-Path $PSScriptRoot 'package_g0.py')
 if($LASTEXITCODE -ne 0){throw 'Source/evidence delivery package failed'}
 $phase='COMPLETE';Status 'DONE' 'Existing MATLAB serial workflow accepted; motor, thermal and performance gates remain separate'
} catch {
 Status 'FAILED' ($_|Out-String)
 throw
} finally {if($lease){$lease.Dispose()}}
