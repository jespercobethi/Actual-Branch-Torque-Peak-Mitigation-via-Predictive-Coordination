param([string]$ValidationOutputName='u7_runtime_validation',[string]$RunName='full_regression_v5_u7')
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$statusPath=Join-Path $PSScriptRoot 'g0_u7_continuation_status.json'
$run=Join-Path $base ('runs/'+$RunName)
$matlab='E:/MATLAB_R2021b_U7_G0/bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$phase='STARTING'
$lease=$null
function Status($state,$detail){
 $value=[ordered]@{status=$state;phase=$script:phase;updated_utc=[DateTime]::UtcNow.ToString('o');owner_pid=$PID;run_root=$run;detail=$detail;full_G0_pass=($state -eq 'DONE')}
 $tmp=$statusPath+'.partial';$value|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $statusPath -Force
}
$sourcePaths=@('tools/run_repair_pipeline.ps1','tools/runtime_identity.ps1','tools/accept_g0.ps1','tools/build_g0_report.py','tools/verify_derived_outputs.py','tools/package_g0.py','tests/verify_g0_regression.m','tests/merge_regression_parts.py','tests/compare_g0_metrics.py','tests/test_g0_core.m','official_update/validate_u7_runtime.ps1')
$sources=@($sourcePaths|ForEach-Object {@{path=$_;sha256=(Get-FileHash -LiteralPath (Join-Path $base $_) -Algorithm SHA256).Hash}})
function Check-Sources {
 foreach($entry in $sources){if((Get-FileHash -LiteralPath (Join-Path $base $entry.path) -Algorithm SHA256).Hash -ne $entry.sha256){throw "Continuation source changed after launch: $($entry.path)"}}
}
try {
 $lease=[IO.File]::Open((Join-Path $PSScriptRoot 'g0_u7_continuation_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 if(Test-Path -LiteralPath $run){throw 'Planned new regression directory already exists; inspect and preserve before choosing the next action'}
 @{created_utc=[DateTime]::UtcNow.ToString('o');sources=$sources;matlab_executable=$matlab;python_executable=$python;new_run_root=$run;historical_failed_runs_reused=$false}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $PSScriptRoot 'g0_u7_continuation_plan.json') -Encoding UTF8
 $phase='WAITING_OFFICIAL_INSTALL';Status 'RUNNING' 'Waiting for the owned official MPM install; no MATLAB task starts from a partial installation'
 $deadline=(Get-Date).AddHours(4)
 while($true){
  $install=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'mpm_install_status.json') -Raw|ConvertFrom-Json
  if($install.status -eq 'INSTALLED_RUNTIME_VALIDATION_PENDING'){break}
  if($install.status -eq 'FAILED'){throw "Official MPM installation failed: $($install.error)"}
  if((Get-Date) -gt $deadline){throw 'Official install wait exceeded four hours; installation preserved for review, no MATLAB run launched'}
  Start-Sleep -Seconds 5
 }
 Check-Sources
 & $python (Join-Path $base 'tools/update_official_status.py')
 if($LASTEXITCODE -ne 0){throw 'Official installation status reconciliation failed'}
 $phase='UPDATED_RUNTIME_SMOKE';Status 'RUNNING' 'Checking actual Update 7 root/version, licenses, LP/QP, 13 core checks and intentional error propagation'
 & (Join-Path $PSScriptRoot 'validate_u7_runtime.ps1') -OutputName $ValidationOutputName
 Check-Sources
 $phase='FULL_176_REGRESSION';Status 'RUNNING' 'Fresh 176 trajectories, 214 controller checks and 104 window audits; no historical trajectory reuse'
 & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -CodeRoot (Join-Path $base 'work') -ReferenceRoot (Join-Path (Split-Path $base -Parent) 'week3_20261026_v2') -RunRoot $run -MatlabExe $matlab -PythonExe $python -Stage all -Workers 2 -MaxTasksPerProcess 8
 Check-Sources
 $phase='INDEPENDENT_ACCEPTANCE';Status 'RUNNING' 'Comparing 2992 physical arrays, 2816 controller arrays, diagnostics, metrics and derived outputs against frozen evidence'
 & (Join-Path $base 'tools/accept_g0.ps1') -RunRoot $run -MatlabExe $matlab -PythonExe $python
 Check-Sources
 $receipt=Get-Content -LiteralPath (Join-Path $base 'G0_ACCEPTANCE_DONE.json') -Raw|ConvertFrom-Json
 if($receipt.status -ne 'G0_PASS' -or [IO.Path]::GetFullPath($receipt.run_root) -ne [IO.Path]::GetFullPath($run)){throw 'Acceptance receipt does not certify the current run'}
 $phase='DELIVERY_PACKAGE';Status 'RUNNING' 'Building and verifying the source/evidence delivery archive after successful independent acceptance'
 & $python (Join-Path $base 'tools/package_g0.py')
 if($LASTEXITCODE -ne 0){throw 'G0 delivery archive build failed'}
 $phase='COMPLETE';Status 'DONE' 'G0 limited numerical workflow accepted and packaged; motor/thermal/performance gates remain separate'
} catch {
 Status 'FAILED' ($_|Out-String)
 throw
} finally {
 if($lease){$lease.Dispose()}
}
