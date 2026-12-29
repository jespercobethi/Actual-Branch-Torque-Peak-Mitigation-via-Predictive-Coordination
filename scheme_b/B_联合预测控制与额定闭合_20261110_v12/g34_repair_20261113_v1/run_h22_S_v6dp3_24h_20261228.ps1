$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class H22PowerKeepAwakeV6dP3 {
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint SetThreadExecutionState(uint esFlags);
    public static uint Enable() { return SetThreadExecutionState(0x80000001u); }
    public static uint Disable() { return SetThreadExecutionState(0x80000000u); }
}
"@

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_v6dp3_resume_live.json'
$h22CampaignState=Join-Path $h22Root 'logs/S_closed_loop_supervisor_v6dp3_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC_v2.ps1'
$h22Wrapped='g4/h22_S_e_round_reserve_v6d_p3.py'
$h22Lock='E:\B_G34_20261113_v1\g4\queue_control_v3\active.lock'
$h22Pause='E:\B_G34_20261113_v1\g4\queue_control_v3\pause.native_queue'
$h22InitialC=(Get-PSDrive C).Free
$h22InitialPage=(Get-CimInstance Win32_PageFileUsage | Where-Object Name -like 'C:*' |
    Measure-Object -Property AllocatedBaseSize -Sum).Sum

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
        [void][H22PowerKeepAwakeV6dP3]::Enable()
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
            Write-H22Campaign $stage 'waiting_for_resources' $details
            $last=$reason
        }
        Start-Sleep -Seconds 30
    }
}

try{
    [void][H22PowerKeepAwakeV6dP3]::Enable()

    $stages=@(
        @{name='dc_calibration_v6d_p3'; entry='g4_cpp/h22_S_dc_v6d_p3.py'; result='S_release/H22_D_C_campaign_v2_p3/calibration_envelope_v2_p3.json'; arguments=@()},
        @{name='independent_inputs_v6d_p3'; entry='g4_cpp/h22_S_export_vs_v6d_p3.py'; result='S_release/h22_S_formal_VS_private_input_receipt_v3_p3.json'; arguments=@('--tag','h22_S_vs_inputs_20261228v6dp3')},
        @{name='independent_closed_loop_v6d_p3'; entry='g4_cpp/h22_S_vs_campaign_v6d_p3.py'; result='S_release/h22_S_independent_campaign_result_v2_p3.json'; arguments=@()},
        @{name='ablation_robustness_v6d_p3'; entry='g4_cpp/h22_S_ablation_v6d_p3.py'; result='S_release/h22_S_ablation_robustness_result_v1_p3.json'; arguments=@()}
    )
    foreach($stage in $stages){
        $stageOut=Join-Path $h22Root $stage.result
        if(Test-Path -LiteralPath $stageOut -PathType Leaf){continue}
        Wait-H22Resource $stage.name
        $tag="h22_S_v6dp3_$($stage.name)_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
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
    $indResult=Join-Path $h22Root 'S_release/h22_S_independent_campaign_result_v2_p3.json'
    $ablResult=Join-Path $h22Root 'S_release/h22_S_ablation_robustness_result_v1_p3.json'
    $summary=Get-Content -LiteralPath $indResult -Encoding UTF8 -Raw | ConvertFrom-Json
    Write-H22Campaign 'ablation_robustness_v6d_p3' 'v6d_p3_full_24h_suite_complete' @{independent_result=$indResult; ablation_result=$ablResult; all_pairs_completed_v2=$summary.completed_all_registered_pairs}
    Write-H22State 'ablation_robustness_v6d_p3' 'v6d_p3_full_24h_suite_complete' @{independent_result=$indResult; ablation_result=$ablResult; all_pairs_completed_v2=$summary.completed_all_registered_pairs}
}finally{
    [void][H22PowerKeepAwakeV6dP3]::Disable()
}
