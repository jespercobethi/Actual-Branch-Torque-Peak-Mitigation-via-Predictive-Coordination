$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$stage='h22_S_loss_second_resume_20261120k'
$owner=Get-Content -LiteralPath (Join-Path $root "logs/$($stage)_launcher.json") -Encoding UTF8 -Raw|ConvertFrom-Json
$entry=Join-Path $PSScriptRoot 'g4/h22_S_loss_second_speed_v1.py'
if($owner.tag -ne $stage -or $owner.source_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
    throw 'Rotating solver source or launcher mismatch'
}
$task=Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue
if($task){
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.EndsWith($owner.encoded_command)){
        throw 'Rotating solver owner identity no longer matches'
    }
    Write-Output "H22_V2_BLIND_WAITING_FOR_NATIVE_SLOT $($task.Id)"
    if(!$task.WaitForExit(14400000)){throw 'Rotating solver still holds slot after four hours'}
}
$receipt=Join-Path (Split-Path $PSScriptRoot -Parent) "evidence/g34_repair_20261113_v1/$($stage)_process.json"
if(!(Test-Path -LiteralPath $receipt -PathType Leaf)){throw 'Rotating solver did not produce its process receipt'}
$finished=Get-Content -LiteralPath $receipt -Encoding UTF8 -Raw|ConvertFrom-Json
if($finished.entry -ne $entry -or $finished.entry_sha256 -ne $owner.source_sha256){
    throw 'Rotating solver receipt mismatch'
}
$run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
$mode='g4/h22_S_static_model_recover_v2.py'
$holdTag='h22_S_static_blind_v2_20261120m'
& $run -Tag $holdTag -Entry $mode -TaskArguments @('--solve',$holdTag)
& $run -Tag 'h22_S_static_blind_score_v2_20261120m' -Entry $mode -TaskArguments @('--validate')
