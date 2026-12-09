$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_model_supervisor_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC.ps1'
$h22Lock='E:\B_G34_20261113_v1\g4\queue_control_v3\active.lock'
$h22Pause='E:\B_G34_20261113_v1\g4\queue_control_v3\pause.native_queue'
$h22Project=Split-Path $PSScriptRoot -Parent
$h22InitialC=(Get-PSDrive C).Free
$h22InitialPage=(Get-CimInstance Win32_PageFileUsage | Where-Object Name -like 'C:*' |
    Measure-Object -Property AllocatedBaseSize -Sum).Sum
$h22Waitable='PHYSICAL_RAM_HEADROOM_BELOW_3_GIB|NON_QUEUE_MATLAB_OR_AEDT_PRESENT|C_FREE_SPACE_DROPPED_BY_MORE_THAN_1_GIB|C_PAGEFILE_GREW_SINCE_QUEUE_PREFLIGHT|E_FREE_SPACE_BELOW_30_GIB|EXPLICIT_NATIVE_PAUSE_FILE'

function Write-H22State($stage,$status,$detail){
    $json=[ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');pid=$PID;stage=$stage;status=$status;detail=$detail}|ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($h22State+'.pending',$json,[Text.UTF8Encoding]::new($false))
    [IO.File]::Move($h22State+'.pending',$h22State,$true)
}

function Wait-H22Resource($stage){
    $last=''
    while($true){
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
        $reason=($details|ConvertTo-Json -Compress)
        if($reason -ne $last){
            Write-H22State $stage 'waiting_for_resources' $details
            $last=$reason
        }
        Start-Sleep -Seconds 30
    }
}

function Invoke-H22Stage($stage,$entry,$resultFile,$progressFile,$arguments){
    $output=Join-Path $h22Root $resultFile
    if(Test-Path -LiteralPath $output -PathType Leaf){return}
    while(!(Test-Path -LiteralPath $output -PathType Leaf)){
        Wait-H22Resource $stage
        $tag="h22_S_supervised_$($stage)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        $argsForStage=& $arguments $tag
        Write-H22State $stage 'running' @{execution_tag=$tag; entry=$entry}
        try{
            & $h22Run -Tag $tag -Entry $entry -TaskArguments @($argsForStage)
        } catch {
            $p=if($progressFile){Join-Path $h22Root $progressFile}else{$null}
            $log=Join-Path $h22Project "logs/$($tag).log"
            $message=if($p -and (Test-Path -LiteralPath $p -PathType Leaf)){
                (Get-Content -LiteralPath $p -Raw -Encoding UTF8|ConvertFrom-Json).error
            }else{''}
            if($message -match $h22Waitable -and
                (Select-String -LiteralPath $log -Encoding UTF8 -Pattern $h22Waitable -Quiet)){
                Write-H22State $stage 'waiting_to_resume' @{recovered_from=$message; execution_tag=$tag}
                Start-Sleep -Seconds 30
                continue
            }
            if(Test-Path -LiteralPath $output -PathType Leaf){
                Write-H22State $stage 'completed_with_numerical_failure' @{execution_tag=$tag; receipt=$output}
                return
            }
            Write-H22State $stage 'stopped_for_diagnosis' @{execution_tag=$tag; error=$message; log=$log}
            throw
        }
        if(!(Test-Path -LiteralPath $output -PathType Leaf)){
            throw "Successful $stage did not produce the declared result"
        }
    }
}

Invoke-H22Stage 'rotating' 'g4/h22_S_loss_second_speed_v1.py' 'S_release/h22_S_loss_second_speed_verified.json' 'logs/S_loss_second_speed_live.json' {
    param($tag)
    @('--tag',$tag)
}
Invoke-H22Stage 'static_native' 'g4/h22_S_static_model_recover_v2.py' 'S_release/h22_S_static_holdout_all141_v2.json' 'logs/S_static_holdout_recovery_live_v2.json' {
    param($tag)
    @('--solve',$tag)
}
Invoke-H22Stage 'static_score' 'g4/h22_S_static_model_recover_v2.py' 'S_release/h22_S_static_model_holdout_validation_v2.json' '' {
    param($tag)
    @('--validate')
}

$h22Anchor=Get-Content -LiteralPath (Join-Path $h22Root 'S_release/h22_S_loss_second_speed_verified.json') -Encoding UTF8 -Raw|ConvertFrom-Json
if(!$h22Anchor.physical_witness_pass){
    Write-H22State 'loss_grid' 'waiting_for_anchor_diagnosis' @{signed_cases=$h22Anchor.confirmed_new_native_cases.Count}
    exit 2
}
Invoke-H22Stage 'loss_grid' 'g4/h22_S_dynamic_loss_experiment_v3.py' 'S_release/h22_S_loss_grid_validation_v3.json' 'logs/S_loss_grid_live_v3.json' {
    param($tag)
    @('--tag',$tag)
}
$h22Static=Get-Content -LiteralPath (Join-Path $h22Root 'S_release/h22_S_static_model_holdout_validation_v2.json') -Encoding UTF8 -Raw|ConvertFrom-Json
$h22Loss=Get-Content -LiteralPath (Join-Path $h22Root 'S_release/h22_S_loss_grid_validation_v3.json') -Encoding UTF8 -Raw|ConvertFrom-Json
Write-H22State 'loss_grid' 'field_experiments_exited' @{
    static_validation_pass=[bool]$h22Static.static_map_accepted_inside_original_task_current_domain;
    signed_loss_validation_pass=[bool]$h22Loss.conditional_dynamic_loss_accepted;
    whole_system_trajectories_run=0
}
