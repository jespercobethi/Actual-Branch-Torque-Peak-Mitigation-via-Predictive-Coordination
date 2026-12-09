$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$modelRoot='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$evidenceRoot=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$trainingReceipt=Join-Path $evidenceRoot 'h22_S_48_native_20261119an_process.json'
$trainingSummary=Join-Path $modelRoot 'S_release/h22_S_field_training_first_batch_result.json'
$trainingRunner=Join-Path $PSScriptRoot 'g4/h22_S_v20_training_gap_batch_v1.py'

if(!(Test-Path -LiteralPath $trainingReceipt -PathType Leaf)){
    $link=Join-Path $modelRoot 'logs/h22_S_first_training_dependent_20261119an_launcher.json'
    $owner=Get-Content -LiteralPath $link -Encoding UTF8 -Raw | ConvertFrom-Json
    $entry=Join-Path $PSScriptRoot 'run_h22_S_first_training_after_wide_20261119.ps1'
    if($owner.entry -ne $entry -or $owner.entry_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
        throw 'S training launcher or hash mismatch'
    }
    $task=Get-Process -Id ([int]$owner.pid)
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.Contains($entry,[StringComparison]::OrdinalIgnoreCase)){
        throw 'S training owner identity no longer matches'
    }
    Write-Output "H22_S_ROTATING_LOSS_WAITING_ON_NARROW_TRAINING $($owner.pid)"
    if(!$task.WaitForExit(21600000)){throw 'S training chain did not finish within its local six-hour wait'}
}
$receipt=Get-Content -LiteralPath $trainingReceipt -Encoding UTF8 -Raw | ConvertFrom-Json
if($receipt.actual_exit_code -ne 0 -or $receipt.entry -ne $trainingRunner -or
   $receipt.entry_sha256 -ne (Get-FileHash -LiteralPath $trainingRunner).Hash.ToLowerInvariant()){
    throw 'S training run failed or its entry hash did not match'
}
$verified=Get-Content -LiteralPath $trainingSummary -Encoding UTF8 -Raw | ConvertFrom-Json
if($verified.new_native_points -ne 48 -or $verified.new_native_receipts.Count -ne 6){
    throw 'Expected verified readbacks from all six S training projects'
}
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag 'h22_S_rotating_loss_native_20261119ap' -Entry 'g4/h22_S_rotating_loss_sign_probes_v1.py' -TaskArguments @('--tag','h22_S_rotating_loss_native_20261119ap')
