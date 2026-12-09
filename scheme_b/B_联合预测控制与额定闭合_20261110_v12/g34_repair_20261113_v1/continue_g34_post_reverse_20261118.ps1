param([switch]$RunFourPilotChunks,[int]$WaitMinutes=60)
$ErrorActionPreference='Stop'
if($WaitMinutes -lt 1 -or $WaitMinutes -gt 90){throw 'Wait minutes must be bounded manually'}
$taskRoot=$PSScriptRoot
$wrapper=Join-Path $taskRoot 'run_g34_noC.ps1'
$project=Split-Path $taskRoot -Parent
$work='E:/B_G34_20261113_v1'
$env:TEMP=Join-Path $work '_temp'
$env:TMP=$env:TEMP
$ev=Join-Path $work 'g4/evidence_v3'
$ctl=Join-Path $work 'g4/queue_control_v3'
$report=Join-Path $project 'reports/g34_repair_20261113_v1'
$receipts=Join-Path $project 'evidence/g34_repair_20261113_v1'
$done=Join-Path $receipts 'g4_reverse_wrap_actual_20261118j_process.json'
$thermal=Join-Path $receipts 'g3_g4_bidirectional_thermal_20261118j_process.json'
$deadline=[DateTimeOffset]::UtcNow.AddMinutes($WaitMinutes)
while(-not (Test-Path -LiteralPath $done)){
    if([DateTimeOffset]::UtcNow -gt $deadline){throw 'Reverse run remains active: no new native work launched'}
    Start-Sleep -Seconds 6
}
$reverse=Get-Content -LiteralPath $done -Raw -Encoding UTF8|ConvertFrom-Json
if($reverse.actual_exit_code -eq 0){
    while(-not (Test-Path -LiteralPath $thermal)){
        if([DateTimeOffset]::UtcNow -gt $deadline){throw 'Waiting for the already launched thermal postprocessor'}
        Start-Sleep -Seconds 4
    }
    $th=Get-Content -LiteralPath $thermal -Raw -Encoding UTF8|ConvertFrom-Json
    if($th.actual_exit_code -eq 0){
        $r=Join-Path $report 'g3_g4_bidirectional_source_screen_20261118j.json'
        $rest=Join-Path $report 'g3_g4_rest_heat_signed_fine_20261118r.json'
        & $wrapper -Tag 'g3_rest_margin_bidir_fine_20261118r' -Entry 'g3_g4_rest_heat_margin_v1.py' -TaskArguments @('--baseline',$r,'--output',$rest)
        & $wrapper -Tag 'g3_switched_rest_bidir_fine_20261118r' -Entry 'g3_g4_switched_rest_v1.py' -TaskArguments @('--screen',$r,'--conservative',$rest,'--out',(Join-Path $report 'g3_g4_switched_rest_signed_fine_20261118r.json'))
    }
}
if(Test-Path -LiteralPath (Join-Path $ctl 'active.lock')){throw 'Existing native queue lock: no second owner permitted'}
$qualified=Join-Path $ev 'native_static_m7_prospective_result_20261118r.json'
& $wrapper -Tag 'g4_static_M7_20261118r' -Entry 'g4/g4_static_anchor_requalification_v4.py' -TaskArguments @('--view',(Join-Path $ev 'native_static_m7_prospective_view_20261118m.json'),'--result',$qualified,'--run-tag','m7_prospective_20261118r')
if($RunFourPilotChunks){
    & $wrapper -Tag 'g4_staggered_pilot_20261118r' -Entry 'g4/g4_staggered_native_plan_v1.py' -TaskArguments @('--view',(Join-Path $ev 'native_staggered_map_plan_20261118n.json'),'--qualify',$qualified,'--tag','staggered_pilot_20261118r','--max-new','4')
}
