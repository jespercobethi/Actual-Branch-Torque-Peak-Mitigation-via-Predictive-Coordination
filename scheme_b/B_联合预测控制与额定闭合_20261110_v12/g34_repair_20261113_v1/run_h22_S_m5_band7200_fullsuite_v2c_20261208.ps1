$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class H22PowerKeepAwake {
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint SetThreadExecutionState(uint esFlags);
    public static uint Enable() { return SetThreadExecutionState(0x80000001u); }
    public static uint Disable() { return SetThreadExecutionState(0x80000000u); }
}
"@

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_loss_m5_band7200_v2c_resume_live.json'
$h22CampaignState=Join-Path $h22Root 'logs/S_closed_loop_supervisor_v2c_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC_v2.ps1'
$h22Wrapped='g4/h22_S_e_round_reserve_v2c.py'
$h22Lock='E:\B_G34_20261113_v1\g4\queue_control_v3\active.lock'
$h22Pause='E:\B_G34_20261113_v1\g4\queue_control_v3\pause.native_queue'
$h22Project=Split-Path $PSScriptRoot -Parent
$h22InitialC=(Get-PSDrive C).Free
$h22InitialPage=(Get-CimInstance Win32_PageFileUsage | Where-Object Name -like 'C:*' |
    Measure-Object -Property AllocatedBaseSize -Sum).Sum
$h22Waitable='PHYSICAL_RAM_HEADROOM_BELOW_3_GIB|NON_QUEUE_MATLAB_OR_AEDT_PRESENT|C_FREE_SPACE_DROPPED_BY_MORE_THAN_1_GIB|C_PAGEFILE_GREW_SINCE_QUEUE_PREFLIGHT|E_FREE_SPACE_BELOW_30_GIB|EXPLICIT_NATIVE_PAUSE_FILE'

function Write-JsonAtomic($path,$obj){
    $json=$obj | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($path+'.pending',$json,[Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath ($path+'.pending') -Destination $path -Force
}

function Write-H22State($stage,$status,$detail){
    Write-JsonAtomic $h22State ([ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');pid=$PID;stage=$stage;status=$status;detail=$detail})
}

function Write-H22Campaign($stage,$status,$detail){
    Write-JsonAtomic $h22CampaignState ([ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');pid=$PID;stage=$stage;status=$status;detail=$detail})
}

function Wait-H22Resource($stage){
    $last=''
    while($true){
        [void][H22PowerKeepAwake]::Enable()
        $os=Get-CimInstance Win32_OperatingSystem
        $ram=$os.FreePhysicalMemory
        $cSpace=(Get-PSDrive C).Free
        $eSpace=(Get-PSDrive E).Free
        $pages=(Get-CimInstance Win32_PageFileUsage | Where-Object Name -like 'C:*' |
            Measure-Object -Property AllocatedBaseSize -Sum).Sum
        $usingNative=@(Get-CimInstance Win32_Process -Filter "Name='ansysedt.exe' OR Name='solver2d.exe' OR Name='MAXWELL2DCOMENGINE.exe' OR Name='matlab.exe'")
        if($ram -ge 3*1MB -and $cSpace -ge $h22InitialC-1GB -and $eSpace -ge 30GB -and
            $pages -le $h22InitialPage+64 -and $usingNative.Count -eq 0 -and
            !(Test-Path -LiteralPath $h22Lock) -and !(Test-Path -LiteralPath $h22Pause)){
            return
        }
        $details=[ordered]@{physical_free_GiB=[math]::Round($ram/1MB,3); C_free_GiB=[math]::Round($cSpace/1GB,3);
            C_session_change_GiB=[math]::Round(($cSpace-$h22InitialC)/1GB,3); C_pagefile_allocated_MiB=$pages;
            E_free_GiB=[math]::Round($eSpace/1GB,3); native_slots_in_use=$usingNative.Count;
            paused=(Test-Path -LiteralPath $h22Pause)}
        $reason=($details | ConvertTo-Json -Compress)
        if($reason -ne $last){
            Write-H22State $stage 'waiting_for_resources' $details
            $last=$reason
        }
        Start-Sleep -Seconds 30
    }
}

function Resolve-H22NativePreflight($attempt,$tag){
    if(!$attempt -or $attempt.status -ne 'stopped_with_evidence_preserved'){return $null}
    $label=[string]$attempt.blocked_at
    if($tag -cnotmatch '^[A-Za-z0-9_]+$' -or $label -cnotmatch '^[A-Za-z0-9_]+$'){return $null}
    $path=Join-Path (Split-Path $h22Lock -Parent) ($tag+'_'+$label+'/result.json')
    if(!(Test-Path -LiteralPath $path -PathType Leaf)){return $null}
    $receipt=Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    $pattern='^(?:'+$h22Waitable+')$'
    if($receipt.status -ne 'STOPPED_WITH_RETAINED_EVIDENCE' -or $receipt.new_jobs_started -ne 0 -or
       @($receipt.completed).Count -ne 0 -or $receipt.stop_reason -cnotmatch $pattern){return $null}
    return [pscustomobject]@{reason=$receipt.stop_reason;receipt=$path}
}

function Invoke-H22Stage($stage,$entry,$resultFile,$progressFile,$arguments){
    $output=Join-Path $h22Root $resultFile
    if(Test-Path -LiteralPath $output -PathType Leaf){return}
    while(!(Test-Path -LiteralPath $output -PathType Leaf)){
        Wait-H22Resource $stage
        $tag="h22_S_v2c_$($stage)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        $argsForStage=& $arguments $tag
        Write-H22State $stage 'running' @{execution_tag=$tag; entry=$entry; sleep_prevented=$true; detached_wmi=$true}
        try{
            $forward=@('--entry',$entry,'--')+@($argsForStage | Where-Object {$null -ne $_})
            & $h22Run -Tag $tag -Entry $h22Wrapped -TaskArguments $forward
        } catch {
            $p=if($progressFile){Join-Path $h22Root $progressFile}else{$null}
            $log=Join-Path $h22Project "logs/$($tag).log"
            $attempt=if($p -and (Test-Path -LiteralPath $p -PathType Leaf)){
                Get-Content -LiteralPath $p -Raw -Encoding UTF8 | ConvertFrom-Json
            }else{$null}
            $message=if($attempt){$attempt.error}else{''}
            $preflight=Resolve-H22NativePreflight $attempt $tag
            if($preflight){$message=$preflight.reason}
            if($message -match $h22Waitable -and
                (Test-Path -LiteralPath $log -PathType Leaf) -and
                (Select-String -LiteralPath $log -Encoding UTF8 -Pattern $h22Waitable -Quiet)){
                $detail=@{recovered_from=$message; execution_tag=$tag}
                if($preflight){$detail.native_admission_receipt=$preflight.receipt}
                Write-H22State $stage 'waiting_to_resume' $detail
                Start-Sleep -Seconds 30
                continue
            }
            if(Test-Path -LiteralPath $output -PathType Leaf){
                Write-H22State $stage 'completed_with_numerical_failure' @{execution_tag=$tag; receipt=$output}
                return
            }
            Write-H22State $stage 'stopped_for_diagnosis' @{execution_tag=$tag; error=$message; exception=$_.Exception.Message; log=$log}
            throw
        }
        if(!(Test-Path -LiteralPath $output -PathType Leaf)){
            throw "Successful $stage did not produce the declared result: $output"
        }
    }
}

try{
    [void][H22PowerKeepAwake]::Enable()

    $scoutPath=Join-Path $h22Root 'S_release/h22_S_zero_q_m5_band7200_scouts_result_v2.json'
    if(!(Test-Path -LiteralPath $scoutPath -PathType Leaf)){throw 'M5 v2 scouts receipt is missing'}
    $scouts=Get-Content -LiteralPath $scoutPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if(!$scouts.all_scouts_pass){throw 'M5 v2 scouts did not pass'}

    $plan=Join-Path $h22Root 'S_release/h22_S_zero_q_m5_band7200_manifest_v2c.json'
    if(!(Test-Path -LiteralPath $plan -PathType Leaf)){throw 'M5 v2c band7200 plan is missing'}

    # 1) M5 v2c Remaining (reuses passed 2/2 scouts + runs 8/8 -> 16/16 zero-q accepted)
    Invoke-H22Stage 'm5_v2c_remaining' 'g4/h22_S_zero_q_m5_band7200_v2c.py' 'S_release/h22_S_zero_q_m5_band7200_refinement_result_v2c.json' 'logs/S_loss_zero_q_m5_band7200_live_v2c.json' {
        param($tag)
        @('--continuation-tag',$tag)
    }
    $m5Result=Join-Path $h22Root 'S_release/h22_S_zero_q_m5_band7200_refinement_result_v2c.json'
    $checked=Get-Content -LiteralPath $m5Result -Raw -Encoding UTF8 | ConvertFrom-Json
    if(!$checked.all_zero_q_gates_pass){
        Write-H22State 'm5_v2c_remaining' 'retained_unqualified_coordinates' @{admitted=$checked.exact_accepted_coordinates; result=$m5Result}
        exit 2
    }

    # 2) Prepare v5 loss-grid manifest from M5 v2c & run 8 unopened blind holdouts
    $loss=Join-Path $h22Root 'S_release/h22_S_loss_grid_manifest_v5.json'
    if(!(Test-Path -LiteralPath $loss -PathType Leaf)){
        $tag='h22_S_v2c_grid_prepare_'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        Write-H22State 'loss_grid_prepare' 'running' @{execution_tag=$tag; entry='g4/h22_S_dynamic_loss_prepare_from_m5_v2c.py'}
        & $h22Run -Tag $tag -Entry $h22Wrapped -TaskArguments @('--entry','g4/h22_S_dynamic_loss_prepare_from_m5_v2c.py','--')
    }
    Invoke-H22Stage 'loss_holdouts' 'g4/h22_S_dynamic_loss_experiment_v5.py' 'S_release/h22_S_loss_grid_validation_v5.json' 'logs/S_loss_grid_live_v5.json' {
        param($tag)
        @('--tag',$tag)
    }
    $lossScorePath=Join-Path $h22Root 'S_release/h22_S_loss_grid_validation_v5.json'
    $map=Get-Content -LiteralPath $lossScorePath -Encoding UTF8 -Raw | ConvertFrom-Json
    if(!$map.conditional_dynamic_loss_accepted){
        Write-H22State 'loss_holdouts' 'completed_with_numerical_gate_failures' @{result=$lossScorePath}
        exit 2
    }

    # 3) Observed development (8 trajectories S004..S011)
    Invoke-H22Stage 'observed' 'g4_cpp/h22_S_observed_development_v1.py' 'S_release/S004_S011_development_v1/observed_development_results.json' '' {
        param($tag)
        @()
    }
    $observedPath=Join-Path $h22Root 'S_release/S004_S011_development_v1/observed_development_results.json'
    $observed=Get-Content -LiteralPath $observedPath -Encoding UTF8 -Raw | ConvertFrom-Json
    if($observed.total_attempts -ne 8 -or $observed.completed -ne 8){
        Write-H22Campaign 'observed' 'numerical_gate_not_met' @{attempted=$observed.total_attempts; completed=$observed.completed; receipt=$observedPath}
        Write-H22State 'observed' 'numerical_gate_not_met' @{attempted=$observed.total_attempts; completed=$observed.completed; receipt=$observedPath}
        exit 2
    }

    # 4) Four-stage closed-loop campaign under v2c E-drive reserve
    $stages=@(
        @{name='conditional_duty'; entry='g4/h22_S_conditional_duty_v1.py'; result='thermal/h22_S_signed_conditional_duty_v1.json'; arguments=@()},
        @{name='development_calibration'; entry='g4_cpp/h22_S_dc_campaign_v1.py'; result='S_release/H22_D_C_campaign_v1/calibration_envelope.json'; arguments=@()},
        @{name='independent_inputs'; entry='g4_cpp/h22_S_export_vs_v1.py'; result='S_release/h22_S_formal_VS_private_input_receipt_v1.json'; arguments=@('--tag','h22_S_vs_inputs_20261208v2c')},
        @{name='independent_closed_loop'; entry='g4_cpp/h22_S_vs_campaign_v1.py'; result='S_release/h22_S_independent_campaign_result_v1.json'; arguments=@()}
    )
    foreach($stage in $stages){
        $stageOut=Join-Path $h22Root $stage.result
        if(Test-Path -LiteralPath $stageOut -PathType Leaf){continue}
        Wait-H22Resource $stage.name
        $tag="h22_S_v2c_$($stage.name)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        try{
            Write-H22State $stage.name 'running' @{execution_tag=$tag; entry=$stage.entry; sleep_prevented=$true; detached_wmi=$true}
            Write-H22Campaign $stage.name 'running' @{execution_tag=$tag; entry=$stage.entry}
            $forward=@('--entry',$stage.entry,'--')+@($stage.arguments)
            & $h22Run -Tag $tag -Entry $h22Wrapped -TaskArguments $forward
        }catch{
            Write-H22Campaign $stage.name 'stopped_for_diagnosis' @{error=$_.Exception.Message; execution_tag=$tag}
            Write-H22State $stage.name 'stopped_for_diagnosis' @{error=$_.Exception.Message; execution_tag=$tag}
            throw
        }
    }
    $finalResult=Join-Path $h22Root 'S_release/h22_S_independent_campaign_result_v1.json'
    $summary=Get-Content -LiteralPath $finalResult -Encoding UTF8 -Raw | ConvertFrom-Json
    Write-H22Campaign 'independent_closed_loop' 'all_registered_attempts_scored' @{result=$finalResult; all_pairs_completed=$summary.completed_all_registered_pairs}
    Write-H22State 'independent_closed_loop' 'all_registered_attempts_scored' @{result=$finalResult; all_pairs_completed=$summary.completed_all_registered_pairs}
}finally{
    [void][H22PowerKeepAwake]::Disable()
}
