param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$StaticTag,
      [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$LossTag)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$taskEvidence='E:\B_G34_20261113_v1\g4\evidence_v3'
$taskQueue='E:\B_G34_20261113_v1\g4\queue_control_v3'
$taskStaticReceipt=Join-Path $taskEvidence ($StaticTag+'_successor_receipt.json')
$taskMap=Join-Path $taskEvidence ($StaticTag+'_static_map_validation.json')
$taskOwner=Get-Content -LiteralPath (Join-Path $taskQueue ($StaticTag+'_launcher.json')) -Encoding UTF8 -Raw|ConvertFrom-Json
$taskReport=Join-Path $taskEvidence ($LossTag+'_successor_receipt.json')
$taskOutput=Join-Path $taskEvidence ($LossTag+'_native_result.json')
$taskState=[ordered]@{
    schema='B_G4_LOSS_SUCCESSOR_ACTUAL_RECEIPT_V1'
    start_local=(Get-Date -Format o)
    static_tag=$StaticTag
    loss_tag=$LossTag
    predecessor_launcher_pid=[int]$taskOwner.pid
    successor_pid=$PID
    failed_stage=$null
    error=$null
    G4_pass=$false
}
if(Test-Path -LiteralPath $taskReport){throw 'Refuse loss successor receipt overwrite'}
try{
    if(!(Test-Path -LiteralPath $taskStaticReceipt)){
        $taskState.failed_stage='WAIT_FOR_STATIC_QUALIFICATION'
        $taskNativeOwner=Get-Process -Id ([int]$taskOwner.pid) -ErrorAction Stop
        $taskSeconds=[math]::Abs(($taskNativeOwner.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($taskOwner.local_time)).UtcDateTime).TotalSeconds)
        if($taskNativeOwner.ProcessName -ne 'pwsh' -or $taskSeconds -gt 30){throw 'Static process replaced'}
        $taskOwnerCmd=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$taskOwner.pid)
        if(!$taskOwnerCmd.CommandLine.Contains($taskOwner.entry) -or !$taskOwnerCmd.CommandLine.EndsWith('-StageTag '+$StaticTag)){
            throw 'Static successor command line differs'
        }
        Write-Output "G4_LOSS_SUCCESSOR_WAITING_FOR_STATIC $StaticTag pid=$($taskOwner.pid)"
        if(!$taskNativeOwner.WaitForExit(50400000)){throw 'Static qualification window expired without stopping the active solver'}
    }
    $taskState.failed_stage='REQUIRE_QUALIFIED_STATIC_HOLDOUT_RESULT'
    $taskPrior=Get-Content -LiteralPath $taskStaticReceipt -Raw -Encoding UTF8|ConvertFrom-Json
    if(($null -ne $taskPrior.error) -or ($taskPrior.stages_finished -notcontains 'STATIC_MAP_GATES_EVALUATED') -or
       (!(Test-Path -LiteralPath $taskMap))){throw 'Static stage did not qualify; keep the native artifacts and do not dispatch losses'}
    $taskState.failed_stage='SIGNED_SECOND_SPEED_NATIVE_CASES'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $LossTag -Entry 'g4/g4_signed_second_speed_stage_v1.py' -TaskArguments @(
        '--view',(Join-Path $taskEvidence 'native_second_speed_execution_view_20261119d.json'),
        '--static',$taskMap,'--tag',$LossTag,'--out',$taskOutput
    )
    $taskState.failed_stage=$null
    Write-Output "G4_LOSS_SUCCESSOR_COMPLETE $taskOutput"
} catch {
    $taskState.error=$_.Exception.Message
    throw
} finally {
    $taskState.end_local=Get-Date -Format o
    $taskState.result_path_if_written=if(Test-Path -LiteralPath $taskOutput){$taskOutput}else{$null}
    $taskState|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $taskReport -Encoding utf8
}
