$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_closed_loop_supervisor_live.json'
$record=Join-Path $h22Root 'logs/h22_S_observed_development_wait_20261120v_launcher.json'
$owner=Get-Content -LiteralPath $record -Raw -Encoding UTF8|ConvertFrom-Json
$entry=Join-Path $PSScriptRoot 'run_h22_observed_S_after_models_20261120.ps1'
if($owner.source_sha256 -ne (Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()){
    throw 'Observed H22 launcher source mismatch'
}

function Write-CampaignState($stage,$status,$detail){
    $json=[ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');pid=$PID;stage=$stage;status=$status;detail=$detail}|ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($h22State+'.pending',$json,[Text.UTF8Encoding]::new($false))
    [IO.File]::Move($h22State+'.pending',$h22State,$true)
}

$task=Get-Process -Id ([int]$owner.pid) -ErrorAction SilentlyContinue
if($task){
    $proc=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$owner.pid)
    $age=[math]::Abs(($task.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($owner.time_local)).UtcDateTime).TotalSeconds)
    if($task.ProcessName -ne 'pwsh' -or $age -gt 30 -or !$proc.CommandLine.EndsWith($owner.encoded_command)){
        throw 'Observed H22 process identity mismatch'
    }
    Write-CampaignState 'observed' 'waiting' @{owner_id=$task.Id}
    while(!$task.WaitForExit(60000)){}
}
$obsPath=Join-Path $h22Root 'S_release/S004_S011_development_v1/observed_development_results.json'
if(!(Test-Path -LiteralPath $obsPath -PathType Leaf)){
    Write-CampaignState 'observed' 'waiting_for_diagnosis' @{expected_receipt=$obsPath}
    exit 2
}
$obs=Get-Content -LiteralPath $obsPath -Encoding UTF8 -Raw|ConvertFrom-Json
if($obs.total_attempts -ne 8 -or $obs.completed -ne 8){
    Write-CampaignState 'observed' 'numerical_gate_not_met' @{attempted=$obs.total_attempts;completed=$obs.completed;receipt=$obsPath}
    exit 2
}

$run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
$stage='conditional_duty'
try{
    Write-CampaignState $stage 'running' @{definition='6 s ON and 54 s REST'}
    & $run -Tag h22_S_duty_20261120x -Entry 'g4/h22_S_conditional_duty_v1.py'
    $stage='development_calibration'
    Write-CampaignState $stage 'running' @{development_trials=384; calibration_trials=96}
    & $run -Tag h22_S_dc_campaign_20261120x -Entry 'g4_cpp/h22_S_dc_campaign_v1.py'
    $stage='independent_inputs'
    Write-CampaignState $stage 'running' @{validation_tasks=80;stress_tasks=16}
    & $run -Tag h22_S_vs_inputs_20261120x -Entry 'g4_cpp/h22_S_export_vs_v1.py' -TaskArguments @('--tag','h22_S_vs_inputs_20261120x')
    $stage='independent_closed_loop'
    Write-CampaignState $stage 'running' @{planned_trajectories=192}
    & $run -Tag h22_S_vs_campaign_20261120x -Entry 'g4_cpp/h22_S_vs_campaign_v1.py'
    $end=Join-Path $h22Root 'S_release/h22_S_independent_campaign_result_v1.json'
    $summary=Get-Content -LiteralPath $end -Encoding UTF8 -Raw|ConvertFrom-Json -Depth 25
    Write-CampaignState $stage 'all_registered_attempts_scored' @{result=$end; all_pairs_completed=$summary.completed_all_registered_pairs}
}catch{
    Write-CampaignState $stage 'stopped_for_diagnosis' @{error=$_.Exception.Message}
    throw
}
