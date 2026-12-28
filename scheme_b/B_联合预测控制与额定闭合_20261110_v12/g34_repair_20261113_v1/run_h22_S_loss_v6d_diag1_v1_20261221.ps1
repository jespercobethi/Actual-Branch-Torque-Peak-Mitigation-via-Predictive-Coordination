$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class H22PowerKeepAwakeV6dDiag1 {
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint SetThreadExecutionState(uint esFlags);
    public static uint Enable() { return SetThreadExecutionState(0x80000001u); }
    public static uint Disable() { return SetThreadExecutionState(0x80000000u); }
}
"@

$h22Root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$h22State=Join-Path $h22Root 'logs/S_loss_v6d_diag1_supervisor_v1_live.json'
$h22Run=Join-Path $PSScriptRoot 'run_g34_noC_v2.ps1'
$h22Wrapped='g4/h22_S_e_round_reserve_v6d_diag1_v1.py'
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

function Wait-H22Resource($stage){
    $last=''
    while($true){
        [void][H22PowerKeepAwakeV6dDiag1]::Enable()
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

try{
    [void][H22PowerKeepAwakeV6dDiag1]::Enable()
    $output=Join-Path $h22Root 'S_release/h22_S_loss_v6d_diag1_result_v1.json'
    $progressFile=Join-Path $h22Root 'logs/S_loss_v6d_diag1_live_v1.json'
    while(!(Test-Path -LiteralPath $output -PathType Leaf)){
        Wait-H22Resource 'v6d_diag1'
        $tag="h22_S_v6d_diag1_$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
        Write-H22State 'v6d_diag1' 'running' @{execution_tag=$tag; entry='g4/h22_S_loss_v6d_diag1_v1.py'; sleep_prevented=$true; detached_noconsole=$true}
        try{
            $forward=@('--entry','g4/h22_S_loss_v6d_diag1_v1.py','--','--tag',$tag)
            & $h22Run -Tag $tag -Entry $h22Wrapped -TaskArguments $forward
        } catch {
            $log=Join-Path $h22Project "logs/$($tag).log"
            $attempt=if(Test-Path -LiteralPath $progressFile -PathType Leaf){
                Get-Content -LiteralPath $progressFile -Raw -Encoding UTF8 | ConvertFrom-Json
            }else{$null}
            $message=if($attempt){$attempt.error}else{''}
            $preflight=Resolve-H22NativePreflight $attempt $tag
            if($preflight){$message=$preflight.reason}
            if($message -match $h22Waitable -and
                (Test-Path -LiteralPath $log -PathType Leaf) -and
                (Select-String -LiteralPath $log -Encoding UTF8 -Pattern $h22Waitable -Quiet)){
                $detail=@{recovered_from=$message; execution_tag=$tag}
                if($preflight){$detail.native_admission_receipt=$preflight.receipt}
                Write-H22State 'v6d_diag1' 'waiting_to_resume' $detail
                Start-Sleep -Seconds 30
                continue
            }
            Write-H22State 'v6d_diag1' 'stopped_for_diagnosis' @{execution_tag=$tag; error=$message; exception=$_.Exception.Message; log=$log}
            throw
        }
    }
    $res=Get-Content -LiteralPath $output -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-H22State 'v6d_diag1' 'complete' @{result=$output; completed_cases=$res.completed_cases; all_pass=$res.all_pilot_cases_pass_5pct_gates}
} finally {
    [void][H22PowerKeepAwakeV6dDiag1]::Disable()
}
