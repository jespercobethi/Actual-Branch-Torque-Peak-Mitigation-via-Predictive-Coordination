$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22Record=Join-Path $h22Root 'logs/h22_S_model_supervisor_20261120t_launcher.json'
$h22Owner=Get-Content -LiteralPath $h22Record -Raw -Encoding UTF8|ConvertFrom-Json
$h22Entry=Join-Path $PSScriptRoot 'run_h22_S_model_supervisor_20261120.ps1'
if($h22Owner.source_sha256 -ne (Get-FileHash -LiteralPath $h22Entry).Hash.ToLowerInvariant()){
    throw 'H22 field supervisor source mismatch'
}
$h22Job=Get-Process -Id ([int]$h22Owner.pid) -ErrorAction SilentlyContinue
if($h22Job){
    $proc=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$h22Owner.pid)
    $age=[math]::Abs(($h22Job.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($h22Owner.time_local)).UtcDateTime).TotalSeconds)
    if($h22Job.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$proc.CommandLine.EndsWith($h22Owner.encoded_command)){
        throw 'H22 field supervisor identity does not match'
    }
    Write-Output "H22_OBSERVED_S_TASKS_WAITING_FOR_REAL_FIELD_VALIDATION $($h22Job.Id)"
    while(!$h22Job.WaitForExit(60000)){}
}
$release=Get-Content -LiteralPath (Join-Path $h22Root 'logs/S_model_supervisor_live.json') -Encoding UTF8 -Raw|ConvertFrom-Json
if(!$release.detail.static_validation_pass -or !$release.detail.signed_loss_validation_pass){
    throw 'Observed S tasks are waiting for both native field qualifications'
}
$run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
& $run -Tag 'h22_S_observed_development_20261120v' -Entry 'g4_cpp/h22_S_observed_development_v1.py'
