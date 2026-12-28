$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class H22PowerKeepAwakeV6dGold {
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint SetThreadExecutionState(uint esFlags);
    public static uint Enable() { return SetThreadExecutionState(0x80000001u); }
    public static uint Disable() { return SetThreadExecutionState(0x80000000u); }
}
"@

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_v6dgold_resume_live.json'
$h22CampaignState=Join-Path $h22Root 'logs/S_closed_loop_supervisor_v6d_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC_v2.ps1'
$h22Wrapped='g4/h22_S_e_round_reserve_v6d.py'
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
        [void][H22PowerKeepAwakeV6dGold]::Enable()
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
        $tag="h22_S_v6d_$($stage)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        $argsForStage=& $arguments $tag
        Write-H22State $stage 'running' @{execution_tag=$tag; entry=$entry; sleep_prevented=$true; detached_noconsole=$true}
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
    [void][H22PowerKeepAwakeV6dGold]::Enable()

    $lossV6dPlan=Join-Path $h22Root 'S_release/h22_S_loss_grid_manifest_v6d.json'
    if(!(Test-Path -LiteralPath $lossV6dPlan -PathType Leaf)){throw 'V6d-Full-10A loss-grid manifest is missing'}

    # 1) Complete V6d-Full-10A loss grid (378 remaining training coords + freeze lock + 8 fresh unopened blind holdouts)
    Invoke-H22Stage 'loss_v6dgold' 'g4/h22_S_dynamic_loss_experiment_v6d.py' 'S_release/h22_S_loss_grid_validation_v6d.json' 'logs/S_loss_grid_live_v6d.json' {
        param($tag)
        @('--tag',$tag)
    }
    $lossScorePath=Join-Path $h22Root 'S_release/h22_S_loss_grid_validation_v6d.json'
    $map=Get-Content -LiteralPath $lossScorePath -Encoding UTF8 -Raw | ConvertFrom-Json
    if(!$map.conditional_dynamic_loss_accepted){
        Write-H22State 'loss_v6dgold' 'completed_with_numerical_gate_failures' @{result=$lossScorePath}
        exit 2
    }

    # 2) Observed development (8 trajectories S004..S011 under V6d-Full-10A + contact_port_v3)
    Invoke-H22Stage 'observed_v6d' 'g4_cpp/h22_S_observed_development_v6d.py' 'S_release/S004_S011_development_v1/observed_development_results.json' '' {
        param($tag)
        @()
    }
    $observedPath=Join-Path $h22Root 'S_release/S004_S011_development_v1/observed_development_results.json'
    $observed=Get-Content -LiteralPath $observedPath -Encoding UTF8 -Raw | ConvertFrom-Json
    if($observed.total_attempts -ne 8 -or $observed.completed -ne 8){
        Write-H22Campaign 'observed_v6d' 'numerical_gate_not_met' @{attempted=$observed.total_attempts; completed=$observed.completed; receipt=$observedPath}
        Write-H22State 'observed_v6d' 'numerical_gate_not_met' @{attempted=$observed.total_attempts; completed=$observed.completed; receipt=$observedPath}
        exit 2
    }

    # 3) Four-stage closed-loop campaign under V6d-Full-10A + contact_port_v3
    $stages=@(
        @{name='conditional_duty_v6d'; entry='g4/h22_S_conditional_duty_v6d.py'; result='thermal/h22_S_signed_conditional_duty_v1.json'; arguments=@()},
        @{name='development_calibration_v6d'; entry='g4_cpp/h22_S_dc_campaign_v6d.py'; result='S_release/H22_D_C_campaign_v1/calibration_envelope.json'; arguments=@()},
        @{name='independent_inputs_v6d'; entry='g4_cpp/h22_S_export_vs_v6d.py'; result='S_release/h22_S_formal_VS_private_input_receipt_v1.json'; arguments=@('--tag','h22_S_vs_inputs_20261222v6d')},
        @{name='independent_closed_loop_v6d'; entry='g4_cpp/h22_S_vs_campaign_v6d.py'; result='S_release/h22_S_independent_campaign_result_v1.json'; arguments=@()}
    )
    foreach($stage in $stages){
        $stageOut=Join-Path $h22Root $stage.result
        if(Test-Path -LiteralPath $stageOut -PathType Leaf){continue}
        Wait-H22Resource $stage.name
        $tag="h22_S_v6d_$($stage.name)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        try{
            Write-H22State $stage.name 'running' @{execution_tag=$tag; entry=$stage.entry; sleep_prevented=$true; detached_noconsole=$true}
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
    Write-H22Campaign 'independent_closed_loop_v6d' 'all_registered_attempts_scored' @{result=$finalResult; all_pairs_completed=$summary.completed_all_registered_pairs}
    Write-H22State 'independent_closed_loop_v6d' 'all_registered_attempts_scored' @{result=$finalResult; all_pairs_completed=$summary.completed_all_registered_pairs}
}finally{
    [void][H22PowerKeepAwakeV6dGold]::Disable()
}
