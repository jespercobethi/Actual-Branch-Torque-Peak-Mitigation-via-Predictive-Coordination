$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$modelRoot='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$tasks=(
    @{label='h22_S_static_train_native_20261120d';entry='run_h22_S_static_training_20261120.ps1'},
    @{label='h22_S_static_model_wait_20261120e';entry='run_h22_S_static_model_after_training_20261120.ps1'}
)
$waiting=@(
    foreach($stage in $tasks){
        $record=Join-Path $modelRoot ('logs/'+$stage.label+'_launcher.json')
        $owner=Get-Content -LiteralPath $record -Encoding UTF8 -Raw|ConvertFrom-Json
        $entry=Join-Path $PSScriptRoot $stage.entry
        if($owner.entry -ne $entry -or $owner.entry_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
            throw 'Static solver launcher or hash mismatch'
        }
        $task=Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue
        if($task){
            $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
            $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
            if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.Contains($entry,[StringComparison]::OrdinalIgnoreCase)){
                throw 'Static solver owner identity no longer matches'
            }
            $task
        }
    }
)
Write-Output "H22_LOSS_200_500_WAITING_FOR_STATIC_NATIVE_SLOT $($waiting.Id)"
foreach($task in $waiting){
    if(!$task.WaitForExit(28800000)){throw 'Static queue still holds the native slot after eight hours'}
}
$tag='h22_S_loss_second_native_20261120g'
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $tag -Entry 'g4/h22_S_loss_second_speed_v1.py' -TaskArguments @('--tag',$tag)
