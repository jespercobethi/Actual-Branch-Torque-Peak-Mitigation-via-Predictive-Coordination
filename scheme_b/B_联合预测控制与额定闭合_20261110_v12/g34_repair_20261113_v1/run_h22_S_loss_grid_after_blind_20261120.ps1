$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$stage='h22_S_static_recovery_wait_20261120m'
$record=Join-Path $root "logs/$($stage)_launcher.json"
$owner=Get-Content -LiteralPath $record -Encoding UTF8 -Raw|ConvertFrom-Json
$entry=Join-Path $PSScriptRoot 'run_h22_S_static_recovery_after_loss_20261120.ps1'
if($owner.tag -ne $stage -or $owner.source_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
    throw 'Static solver launcher mismatch'
}
$task=Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue
if($task){
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.EndsWith($owner.encoded_command)){
        throw 'Static solver owner identity no longer matches'
    }
    Write-Output "H22_LOSS_GRID_WAITING_FOR_NATIVE_SLOT $($task.Id)"
    if(!$task.WaitForExit(21600000)){throw 'Static solver still holds native slot after six hours'}
}
$r=Get-Content -LiteralPath (Join-Path $root 'S_release/h22_S_loss_second_speed_verified.json') -Encoding UTF8 -Raw|ConvertFrom-Json
if(!$r.physical_witness_pass -or $r.confirmed_new_native_cases.Count -ne 10){
    throw 'Signed rotating witnesses did not qualify the two-speed law'
}
$tag='h22_S_dynamic_loss_grid_native_20261120p'
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $tag -Entry 'g4/h22_S_dynamic_loss_experiment_v1.py' -TaskArguments @('--tag',$tag)
