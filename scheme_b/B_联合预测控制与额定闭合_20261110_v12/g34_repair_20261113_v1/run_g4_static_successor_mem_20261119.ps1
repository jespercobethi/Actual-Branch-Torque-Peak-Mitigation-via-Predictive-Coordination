param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$TrainingTag,
      [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$StageTag)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$taskEvidence='E:\B_G34_20261113_v1\g4\evidence_v3'
$taskQueue='E:\B_G34_20261113_v1\g4\queue_control_v3'
$taskDReceipt=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$taskMap=Join-Path $taskEvidence 'native_staggered_memory_recovery_view_20261119q.json'
$taskQualify=Join-Path $taskEvidence 'native_static_m7_time300_result_20261118y.json'
$taskBudget=Join-Path $taskEvidence 'native_staggered_pilot_budget_20261118aa.json'
$taskInput=Join-Path $taskEvidence ($TrainingTag+'_training_readback.json')
$taskTrainingExit=Join-Path $taskDReceipt ($TrainingTag+'_process.json')
$taskCoefficient=Join-Path $taskEvidence ($StageTag+'_model_seal.json')
$taskOutput=Join-Path $taskEvidence ($StageTag+'_static_map_validation.json')
$taskReport=Join-Path $taskEvidence ($StageTag+'_successor_receipt.json')
$taskOwner=Get-Content -LiteralPath (Join-Path $taskQueue ($TrainingTag+'_launcher.json')) -Raw -Encoding UTF8|ConvertFrom-Json
$taskState=[ordered]@{
    schema='B_G4_STATIC_SUCCESSOR_ACTUAL_RECEIPT_V1'
    start_local=(Get-Date -Format o)
    training_tag=$TrainingTag
    stage_tag=$StageTag
    predecessor_launcher_pid=[int]$taskOwner.pid
    successor_pid=$PID
    failed_stage=$null
    error=$null
    stages_finished=@()
    G4_pass=$false
}
if(Test-Path -LiteralPath $taskReport){throw 'Refuse successor receipt overwrite'}
try{
    if(!(Test-Path -LiteralPath $taskTrainingExit)){
        $taskState.failed_stage='WAIT_FOR_TRAINING_EXIT'
        $taskNativeOwner=Get-Process -Id ([int]$taskOwner.pid) -ErrorAction Stop
        $taskSeconds=[math]::Abs(($taskNativeOwner.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($taskOwner.local_time)).UtcDateTime).TotalSeconds)
        if($taskNativeOwner.ProcessName -ne 'pwsh' -or $taskSeconds -gt 30){throw 'Predecessor process replaced'}
        $taskOwnerCmd=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$taskOwner.pid)
        if(!$taskOwnerCmd.CommandLine.Contains($taskOwner.entry) -or !$taskOwnerCmd.CommandLine.EndsWith('-RunTag '+$TrainingTag)){
            throw 'Predecessor command line differs'
        }
        Write-Output "G4_SUCCESSOR_WAITING_FOR_TRAINING $TrainingTag pid=$($taskOwner.pid)"
        if(!$taskNativeOwner.WaitForExit(39600000)){throw 'Training window expired without interrupting native queue'}
    }
    $taskState.failed_stage='VALIDATE_TRAINING_COMPLETION'
    $taskExit=Get-Content -LiteralPath $taskTrainingExit -Raw -Encoding UTF8|ConvertFrom-Json
    if($taskExit.actual_exit_code -ne 0 -or $taskExit.arguments -notcontains $TrainingTag -or
       $taskExit.entry_sha256 -ne (Get-FileHash -LiteralPath $taskExit.entry -Algorithm SHA256).Hash.ToLowerInvariant()){
        throw 'Predecessor process failed/changed; keep its evidence'
    }
    $taskSnapshot=Get-Content -LiteralPath $taskInput -Raw -Encoding UTF8|ConvertFrom-Json -Depth 70
    if(!$taskSnapshot.eligible_for_staggered_model_fit -or $taskSnapshot.measured_training_points.Count -ne 1584){
        throw 'Training table is incomplete; stop before model or holdouts'
    }
    $taskState.stages_finished+=,'TRAINING_READBACK_ELIGIBLE'
    $taskProcEntry='g4/g4_staggered_close_static_mem_v2.py'
    $taskState.failed_stage='TRAINING_MODEL_SEAL'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag ($StageTag+'_fit') -Entry $taskProcEntry -TaskArguments @(
        'freeze','--view',$taskMap,'--training',$taskInput,'--qualification',$taskQualify,'--out',$taskCoefficient
    )
    $taskState.stages_finished+=,'COEFFICIENTS_SEALED_BEFORE_ANY_HOLDOUT'
    $taskState.failed_stage='INDEPENDENT_HOLDOUT_NATIVE_SOLVES'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag ($StageTag+'_holdout') -Entry $taskProcEntry -TaskArguments @(
        'holdout-run','--view',$taskMap,'--lock',$taskCoefficient,'--budget',$taskBudget,'--tag',($StageTag+'_blind')
    )
    $taskState.stages_finished+=,'INDEPENDENT_NATIVE_HOLDOUT_SOLVES'
    $taskState.failed_stage='INDEPENDENT_HOLDOUT_READBACK_AND_GATES'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag ($StageTag+'_audit') -Entry $taskProcEntry -TaskArguments @(
        'holdout-audit','--view',$taskMap,'--lock',$taskCoefficient,'--out',$taskOutput
    )
    $taskState.stages_finished+=,'STATIC_MAP_GATES_EVALUATED'
    $taskState.failed_stage=$null
    Write-Output "G4_STATIC_SUCCESSOR_COMPLETE $taskOutput"
} catch {
    $taskState.error=$_.Exception.Message
    throw
} finally {
    $taskState.end_local=Get-Date -Format o
    $taskState.result_path_if_written=if(Test-Path -LiteralPath $taskOutput){$taskOutput}else{$null}
    $taskState|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $taskReport -Encoding utf8
}
