$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
$native='E:\B_G34_20261113_v1\g4'
$q=Join-Path $native 'queue_control_v3'
$e=Join-Path $native 'evidence_v3'
$tag='staggered_mem_recovery_20261119s'
$path=Join-Path $e ($tag+'_state.json')
if(Test-Path -LiteralPath $path){throw 'Recovery sequence is already registered'}
$state=[ordered]@{schema='B_G4_MEMORY_RECOVERY_SEQUENCE_V1';owner_pid=$PID;created_local=(Get-Date -Format o);
    status='AWAITING_RESOURCES';actual_repeat_pass=$false;bulk_training_launched=$false;G4_pass=$false}
function Save-State {
    $state.updated_local=Get-Date -Format o
    $pending=$path+'.pending'
    $state|ConvertTo-Json -Depth 12|Set-Content -LiteralPath $pending -Encoding utf8
    [IO.File]::Move($pending,$path,$true)
}
function Require-ResourceWindow {
    $deadline=[DateTimeOffset]::Now.AddHours(8)
    $stable=0
    while([DateTimeOffset]::Now -lt $deadline) {
        if(Test-Path -LiteralPath (Join-Path $q 'pause.native_queue')){throw 'Explicit pause marker is present'}
        $os=Get-CimInstance Win32_OperatingSystem
        $ram=$os.FreePhysicalMemory/1MB
        $as=Get-PSDrive -Name E
        $busy=(Get-Process -Name ansysedt,MAXWELL2DCOMENGINE,maxwell2d,matlab -ErrorAction SilentlyContinue)
        if(!$busy -and !(Test-Path -LiteralPath (Join-Path $q 'active.lock')) -and $ram -ge 3.2 -and $as.Free -ge 30GB) {
            $stable+=1
        } else { $stable=0 }
        $state.current_free_physical_GiB=[math]::Round($ram,5)
        $state.current_free_E_GiB=[math]::Round($as.Free/1GB,5)
        $state.stable_headroom_samples=$stable
        Save-State
        if($stable -ge 2){return}
        Start-Sleep -Seconds 15
    }
    throw 'No safe native launch window arrived within 8 hours'
}
function Launch-OwnedStage($t,$f,$args0){
    $scriptPath=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot $f)).Path
    $receipt=Join-Path $q ($t+'_launcher.json')
    if(Test-Path -LiteralPath $receipt){throw 'Tag already used'}
    $cmd='-NoLogo -NoProfile -NonInteractive -File "{0}" {1}' -f $scriptPath,$args0
    $stdout=Join-Path $q ($t+'_launcher.out.log')
    $stderr=Join-Path $q ($t+'_launcher.err.log')
    $helper=Start-Process -FilePath (Get-Command pwsh.exe).Source -ArgumentList $cmd -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    @{tag=$t;stage_tag=$t;pid=$helper.Id;local_time=(Get-Date -Format o);entry=$scriptPath;
      entry_sha256=(Get-FileHash -LiteralPath $scriptPath).Hash.ToLowerInvariant()}|
        ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding utf8
    return $helper.Id
}
Save-State
try{
    Require-ResourceWindow
    $state.status='RUNNING_8_POINT_RETRY'
    $state.retry_tag='staggered_mem_retry_20261119s'
    Save-State
    & (Join-Path $PSScriptRoot 'run_g4_staggered_training_mem_20261119.ps1') -RunTag $state.retry_tag -MaxNew 1
    $state.status='VERIFYING_RETRY_AND_SAVED_PROJECT'
    Save-State
    $readback=Join-Path $e 'native_staggered_b004_memretry_readback_20261119s.json'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag 'g4_b004_requalify_20261119s' -Entry 'g4/g4_watchdog_repair_campaign_v1.py' -TaskArguments @(
        '--view',(Join-Path $e 'native_staggered_memory_recovery_view_20261119q.json'),'--check-out',$readback
    )
    $rr=Get-Content -LiteralPath $readback -Raw -Encoding UTF8|ConvertFrom-Json -Depth 35
    if(!$rr.numeric_8_verified -or $rr.actual_worker_exit_code -ne 0){throw 'Native independent retry readback failed'}
    $state.actual_repeat_pass=$true
    $state.readback=$readback
    $state.status='RETRY_ACCEPTED_AWAITING_BULK_RESOURCES'
    Save-State
    Require-ResourceWindow
    $t='staggered_train_mem_20261119t';$s='staggered_static_mem_20261119u';$l='signed200_after_memstatic_20261119v'
    $state.training_pid=Launch-OwnedStage $t 'run_g4_staggered_training_mem_20261119.ps1' "-RunTag $t"
    $state.static_successor_pid=Launch-OwnedStage $s 'run_g4_static_successor_mem_20261119.ps1' "-TrainingTag $t -StageTag $s"
    $state.loss_successor_pid=Launch-OwnedStage $l 'run_g4_loss_successor_20261119.ps1' "-StaticTag $s -LossTag $l"
    $state.bulk_training_launched=$true
    $state.training_tag=$t
    $state.status='NATIVE_RETRY_VERIFIED_AND_TRAINING_RESUMED'
    Save-State
}catch{
    $stage=$state.status
    $state.status='FAILED_WITH_RETAINED_EVIDENCE'
    $state.stopped_stage=$stage
    $state.error=$_.Exception.Message
    Save-State
    throw
}
