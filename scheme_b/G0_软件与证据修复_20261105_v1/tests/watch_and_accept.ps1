$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$run=Join-Path $base 'runs/full_regression_v4'
$lock=$null
function Status($s,$extra){@{status=$s;time=(Get-Date).ToString('o');run_root=$run;detail=$extra}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/acceptance_progress.json') -Encoding utf8}
try {
 $lock=[IO.File]::Open((Join-Path $base 'evidence/acceptance_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 Status 'WAITING_COMPUTE' 'No duplicate integration or acceptance owner'
 $deadline=(Get-Date).AddHours(2)
 while($true){
  if(Test-Path -LiteralPath (Join-Path $run 'evidence/pipeline_failure.json')){throw 'Compute pipeline failed; independent acceptance not started'}
  $p=Get-Content -LiteralPath (Join-Path $run 'evidence/pipeline_progress.json') -Raw|ConvertFrom-Json
  if($p.status -eq 'REQUESTED_STAGES_DONE' -and $p.requested_stage -eq 'all'){break}
  if((Get-Date) -gt $deadline){throw 'Wait deadline exceeded; preserve running compute for review'}
  Start-Sleep -Seconds 5
 }
 Status 'INDEPENDENT_ACCEPTANCE' 'Checking physical/controller signals, metrics, diagnostic corrections and derived data'
 & (Join-Path $base 'tools/accept_g0.ps1') -RunRoot $run
 Status 'DONE' 'G0 acceptance report and machine status created'
} catch {Status 'FAILED' ($_|Out-String);throw}
finally {if($lock){$lock.Dispose()}}
