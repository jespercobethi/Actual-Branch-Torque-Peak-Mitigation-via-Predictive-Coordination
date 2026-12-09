$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_loss_e_round_resume_live.json'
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

function Resolve-H22NativePreflight($attempt,$tag){
    if(!$attempt -or $attempt.status -ne 'stopped_with_evidence_preserved'){return $null}
    $label=[string]$attempt.blocked_at
    if($tag -cnotmatch '^[A-Za-z0-9_]+$' -or $label -cnotmatch '^[A-Za-z0-9_]+$'){return $null}
    $path=Join-Path (Split-Path $h22Lock -Parent) ($tag+'_'+$label+'/result.json')
    if(!(Test-Path -LiteralPath $path -PathType Leaf)){return $null}
    $receipt=Get-Content -LiteralPath $path -Raw -Encoding UTF8|ConvertFrom-Json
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
        $tag="h22_S_supervised_$($stage)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        $argsForStage=& $arguments $tag
        Write-H22State $stage 'running' @{execution_tag=$tag; entry=$entry}
        try{
            $forward=@('--entry',$entry,'--')+@($argsForStage | Where-Object {$null -ne $_})
            & $h22Run -Tag $tag -Entry 'g4/h22_S_e_round_reserve_v1.py' -TaskArguments $forward
        } catch {
            $p=if($progressFile){Join-Path $h22Root $progressFile}else{$null}
            $log=Join-Path $h22Project "logs/$($tag).log"
            $attempt=if($p -and (Test-Path -LiteralPath $p -PathType Leaf)){
                Get-Content -LiteralPath $p -Raw -Encoding UTF8|ConvertFrom-Json
            }else{$null}
            $message=if($attempt){$attempt.error}else{''}
            $preflight=Resolve-H22NativePreflight $attempt $tag
            if($preflight){$message=$preflight.reason}
            if($message -match $h22Waitable -and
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
            Write-H22State $stage 'stopped_for_diagnosis' @{execution_tag=$tag; error=$message; log=$log}
            throw
        }
        if(!(Test-Path -LiteralPath $output -PathType Leaf)){
            throw "Successful $stage did not produce the declared result"
        }
    }
}

$continuity=Join-Path $h22Root 'S_release/h22_S_zero_q_grid_adaptive_manifest_v1.json'
if(!(Test-Path -LiteralPath $continuity -PathType Leaf)){throw 'Expected already registered adaptive grid'}
Invoke-H22Stage 'zero_q_grid' 'g4/h22_S_loss_zero_grid_adaptive_v1.py' 'S_release/h22_S_zero_q_grid_adaptive_result_v1.json' 'logs/S_loss_zero_q_grid_adaptive_live.json' {
    param($tag)
    @('--tag',$tag)
}
$before=Get-Content -LiteralPath (Join-Path $h22Root 'S_release/h22_S_zero_q_grid_adaptive_result_v1.json') -Raw -Encoding UTF8|ConvertFrom-Json
if(!$before.all_zero_q_gates_pass){
    $plan=Join-Path $h22Root 'S_release/h22_S_zero_q_spatial_refinement_manifest_v1.json'
    if(!(Test-Path -LiteralPath $plan -PathType Leaf)){
        $tag='h22_S_storage_spatial_prepare_'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        & $h22Run -Tag $tag -Entry 'g4/h22_S_zero_q_spatial_refinement_v1.py' -TaskArguments @('--prepare')
    }
    Invoke-H22Stage 'spatial_refinement' 'g4/h22_S_zero_q_spatial_refinement_v1.py' 'S_release/h22_S_zero_q_spatial_refinement_result_v1.json' 'logs/S_loss_zero_q_spatial_refinement_live.json' {
        param($tag)
        @('--tag',$tag)
    }
    $m4=Join-Path $h22Root 'S_release/h22_S_zero_q_spatial_refinement_result_v1.json'
    $refined=Get-Content -LiteralPath $m4 -Raw -Encoding UTF8|ConvertFrom-Json
    if(!$refined.all_zero_q_gates_pass){
        Write-H22State 'spatial_refinement' 'retained_unqualified_coordinates' @{admitted=$refined.exact_accepted_coordinates;result=$m4}
        exit 2
    }
}
$loss=Join-Path $h22Root 'S_release/h22_S_loss_grid_manifest_v5.json'
if(!(Test-Path -LiteralPath $loss -PathType Leaf)){
    $tag='h22_S_storage_grid_prepare_'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    & $h22Run -Tag $tag -Entry 'g4/h22_S_dynamic_loss_experiment_v5.py' -TaskArguments @('--prepare')
}
Invoke-H22Stage 'loss_holdouts' 'g4/h22_S_dynamic_loss_experiment_v5.py' 'S_release/h22_S_loss_grid_validation_v5.json' 'logs/S_loss_grid_live_v5.json' {
    param($tag)
    @('--tag',$tag)
}
$result=Join-Path $h22Root 'S_release/h22_S_loss_grid_validation_v5.json'
$map=Get-Content -LiteralPath $result -Encoding UTF8 -Raw|ConvertFrom-Json
if(!$map.conditional_dynamic_loss_accepted){
    Write-H22State 'loss_holdouts' 'completed_with_numerical_gate_failures' @{result=$result}
    exit 2
}
Invoke-H22Stage 'observed' 'g4_cpp/h22_S_observed_development_v1.py' 'S_release/S004_S011_development_v1/observed_development_results.json' '' {
    param($tag)
    @()
}
Write-H22State 'closed_loop_campaign' 'running' @{entry='run_h22_S_campaign_e_round_20261122.ps1'}
& (Join-Path $PSScriptRoot 'run_h22_S_campaign_e_round_20261122.ps1')
Write-H22State 'closed_loop_campaign' 'sequence_exited' @{result='S_release/h22_S_independent_campaign_result_v1.json'}