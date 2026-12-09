$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_closed_loop_supervisor_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
$h22Wrapped='g4/h22_S_e_round_reserve_v1.py'
$observedPath=Join-Path $h22Root 'S_release/S004_S011_development_v1/observed_development_results.json'
$observed=Get-Content -LiteralPath $observedPath -Encoding UTF8 -Raw|ConvertFrom-Json

function Write-H22Campaign($stage,$status,$detail){
    $json=[ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');pid=$PID;stage=$stage;status=$status;detail=$detail}|ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($h22State+'.pending',$json,[Text.UTF8Encoding]::new($false))
    [IO.File]::Move($h22State+'.pending',$h22State,$true)
}

if($observed.total_attempts -ne 8 -or $observed.completed -ne 8){
    Write-H22Campaign 'observed' 'numerical_gate_not_met' @{attempted=$observed.total_attempts;completed=$observed.completed;receipt=$observedPath}
    exit 2
}

$stages=@(
    @{name='conditional_duty';tag='h22_S_duty_20261122zh';entry='g4/h22_S_conditional_duty_v1.py';arguments=@()},
    @{name='development_calibration';tag='h22_S_dc_campaign_20261122zh';entry='g4_cpp/h22_S_dc_campaign_v1.py';arguments=@()},
    @{name='independent_inputs';tag='h22_S_vs_inputs_20261122zh';entry='g4_cpp/h22_S_export_vs_v1.py';arguments=@('--tag','h22_S_vs_inputs_20261122zh')},
    @{name='independent_closed_loop';tag='h22_S_vs_campaign_20261122zh';entry='g4_cpp/h22_S_vs_campaign_v1.py';arguments=@()}
)
foreach($stage in $stages){
    try{
        Write-H22Campaign $stage.name 'running' @{execution_tag=$stage.tag;entry=$stage.entry}
        $forward=@('--entry',$stage.entry,'--')+@($stage.arguments)
        & $h22Run -Tag $stage.tag -Entry $h22Wrapped -TaskArguments $forward
    }catch{
        Write-H22Campaign $stage.name 'stopped_for_diagnosis' @{error=$_.Exception.Message;execution_tag=$stage.tag}
        throw
    }
}
$result=Join-Path $h22Root 'S_release/h22_S_independent_campaign_result_v1.json'
$summary=Get-Content -LiteralPath $result -Encoding UTF8 -Raw|ConvertFrom-Json -Depth 25
Write-H22Campaign 'independent_closed_loop' 'all_registered_attempts_scored' @{result=$result;all_pairs_completed=$summary.completed_all_registered_pairs}
