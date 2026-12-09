$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$run=Join-Path $base 'runs/numerical_session_v10_20261107'
$diag=Join-Path $base 'diagnostics_20261107'
$python=Join-Path $diag '.venv/Scripts/python.exe'
$status=Join-Path $base 'evidence/persistent_audit_status.json'
function State($phase,$message){@{phase=$phase;detail=$message;run_root=$run;owner_pid=$PID;updated_utc=[DateTime]::UtcNow.ToString('o');full_G0_pass=$false}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $status -Encoding UTF8}
$lease=$null
try {
 $lease=[IO.File]::Open((Join-Path $base 'evidence/persistent_audit_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 State 'WAITING_NUMERICAL_PRODUCTION' 'No new MATLAB process is launched by this watcher'
 $deadline=(Get-Date).AddHours(6)
 while(-not(Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_PRODUCER_DONE.json'))){
  if((Test-Path -LiteralPath (Join-Path $run 'evidence/NUMERICAL_SESSION_FAILED.json')) -or (Test-Path -LiteralPath (Join-Path $run 'evidence/session_parent_failure.json'))){throw 'Persistent numerical producer failed; independent audit not started'}
  if((Get-Date) -gt $deadline){throw 'Numerical audit wait budget exceeded; preserve the active session'}
  Start-Sleep -Seconds 5
 }
 State 'EXACT_SIGNAL_AUDIT' 'Reading all 176 fresh/frozen pairs independently in Python'
 & $python (Join-Path $diag 'audit_persistent_numeric.py')
 if($LASTEXITCODE -ne 0){throw 'Persistent numerical signal comparison failed'}
 State 'METRICS_AND_DERIVED_AUDIT' 'Checking original metrics, allowed diagnostic corrections and all committed derived outputs'
 & $python (Join-Path $diag 'verify_persistent_outputs.py')
 if($LASTEXITCODE -ne 0){throw 'Persistent metric or derived audit failed'}
 State 'NUMERICAL_SUBGATE_COMPLETED_EXIT_GATE_OPEN' 'Numerical evidence audited; G0 overall remains false and MATLAB is not automatically closed'
} catch {
 State 'FAILED' ($_|Out-String)
 throw
} finally {if($lease){$lease.Dispose()}}
