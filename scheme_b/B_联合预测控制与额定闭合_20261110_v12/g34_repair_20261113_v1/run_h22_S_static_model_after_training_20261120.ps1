$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$modelRoot='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$evidenceRoot=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$trainTag='h22_S_static_train_native_20261120d'
$trainReceipt=Join-Path $evidenceRoot ($trainTag+'_process.json')
$trainEntry=Join-Path $PSScriptRoot 'g4/h22_S_static_finish_v1.py'
$qualifyEntry=Join-Path $PSScriptRoot 'g4/h22_S_static_model_qualify_v1.py'
$frozenMethod=(Get-FileHash -LiteralPath $qualifyEntry -Algorithm SHA256).Hash

if(!(Test-Path -LiteralPath $trainReceipt -PathType Leaf)){
    $link=Join-Path $modelRoot ('logs/'+$trainTag+'_launcher.json')
    $owner=Get-Content -LiteralPath $link -Encoding UTF8 -Raw | ConvertFrom-Json
    $entry=Join-Path $PSScriptRoot 'run_h22_S_static_training_20261120.ps1'
    if($owner.entry -ne $entry -or $owner.entry_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
        throw 'Native training launcher or hash mismatch'
    }
    $task=Get-Process -Id ([int]$owner.pid)
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$process.CommandLine.Contains($entry,[StringComparison]::OrdinalIgnoreCase)){
        throw 'Native training owner identity no longer matches'
    }
    Write-Output "H22_STATIC_COEFFICIENT_LOCK_WAITING_ON_NATIVE_292 $($owner.pid) $frozenMethod"
    if(!$task.WaitForExit(21600000)){throw 'Native training did not finish within the local six-hour wait'}
}

$done=Get-Content -LiteralPath $trainReceipt -Encoding UTF8 -Raw | ConvertFrom-Json
if($done.actual_exit_code -ne 0 -or $done.entry -ne $trainEntry -or
   $done.entry_sha256 -ne (Get-FileHash -LiteralPath $trainEntry).Hash.ToLowerInvariant()){
    throw 'Native training failed or its entry hash did not match'
}
$data=Get-Content -LiteralPath (Join-Path $modelRoot 'S_release/h22_S_static_training_all792.json') -Encoding UTF8 -Raw |
    ConvertFrom-Json -Depth 40
if($data.measured_count -ne 792 -or $data.completed_jobs.Count -ne 37){
    throw 'Native training file or point count was incomplete'
}
if((Get-FileHash -LiteralPath $qualifyEntry -Algorithm SHA256).Hash -ne $frozenMethod){
    throw 'Training fit method changed after the native batch was dispatched'
}
$run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
$holdTag='h22_S_static_holdouts_native_20261120e'
& $run -Tag 'h22_S_static_coefficients_seal_20261120e' -Entry 'g4/h22_S_static_model_qualify_v1.py' -TaskArguments @('--seal')
& $run -Tag $holdTag -Entry 'g4/h22_S_static_finish_v1.py' -TaskArguments @('--holdout',$holdTag)
& $run -Tag 'h22_S_static_holdouts_score_20261120e' -Entry 'g4/h22_S_static_model_qualify_v1.py' -TaskArguments @('--validate')
