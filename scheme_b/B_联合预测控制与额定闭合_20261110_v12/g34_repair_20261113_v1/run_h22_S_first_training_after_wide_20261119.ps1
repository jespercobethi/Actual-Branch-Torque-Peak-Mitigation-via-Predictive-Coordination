$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$modelRoot='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$evidenceRoot=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$signedReceipt=Join-Path $evidenceRoot 'h22_signed_probe_native_20261119ai_process.json'
$signedSummary=Join-Path $modelRoot 'S_release/h22_signed_map_32_probe_summary.json'
$signedRunner=Join-Path $PSScriptRoot 'g4/h22_fullsuite_signed_map_probe_v1.py'

if(!(Test-Path -LiteralPath $signedReceipt -PathType Leaf)){
    $link=Join-Path $modelRoot 'logs/h22_signed_probe_dependent_20261119ai_launcher.json'
    $owner=Get-Content -LiteralPath $link -Encoding UTF8 -Raw | ConvertFrom-Json
    $entry=Join-Path $PSScriptRoot 'run_h22_wide_probe_after_fullsuite_20261119.ps1'
    if($owner.entry -ne $entry -or $owner.entry_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
        throw 'Signed probe launcher or hash mismatch'
    }
    $task=Get-Process -Id ([int]$owner.pid)
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.Contains($entry,[StringComparison]::OrdinalIgnoreCase)){
        throw 'Signed probe owner identity no longer matches'
    }
    Write-Output "H22_S_TRAINING_WAITING_ON_32_SIGNED_PROBES $($owner.pid)"
    if(!$task.WaitForExit(18000000)){throw 'Signed probe chain did not finish within its local five-hour wait'}
}
$receipt=Get-Content -LiteralPath $signedReceipt -Encoding UTF8 -Raw | ConvertFrom-Json
if($receipt.actual_exit_code -ne 0 -or $receipt.entry -ne $signedRunner -or
   $receipt.entry_sha256 -ne (Get-FileHash -LiteralPath $signedRunner).Hash.ToLowerInvariant()){
    throw 'Signed probe run failed or its entry hash did not match'
}
$verified=Get-Content -LiteralPath $signedSummary -Encoding UTF8 -Raw | ConvertFrom-Json
if($verified.verified_point_count -ne 32 -or $verified.native_result.Count -ne 4){
    throw 'Expected 32 independently read back signed-current samples'
}
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag 'h22_S_48_native_20261119an' -Entry 'g4/h22_S_v20_training_gap_batch_v1.py' -TaskArguments @('--tag','h22_S_48_native_20261119an')
