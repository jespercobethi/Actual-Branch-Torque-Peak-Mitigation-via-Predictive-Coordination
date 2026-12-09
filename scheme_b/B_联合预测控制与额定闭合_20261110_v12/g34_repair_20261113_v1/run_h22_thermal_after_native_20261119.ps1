param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$NativeTag,
      [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$ThermalTag)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
$h22='E:\B_G34_20261113_v1\g4\h22_20261119_v1'
$launcher=Join-Path $h22 ($NativeTag+'_launcher.json')
$worker=Get-Content -LiteralPath $launcher -Encoding UTF8 -Raw|ConvertFrom-Json
$memoryState=[ordered]@{utc=[DateTimeOffset]::UtcNow.ToString('o');native_tag=$NativeTag;thermal_tag=$ThermalTag;
    waited_native_pid=[int]$worker.pid;actual_electromagnetic_release=$false;joint_numerical_point_pass=$false;
    real_machine_rating_pass=$false}
$guardedResult=Join-Path $h22 ($ThermalTag+'_completion.json')
if(Test-Path -LiteralPath $guardedResult){throw 'Refusing existing thermal continuation result'}
try{
    $d=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
    $receipt=Join-Path $d ($NativeTag+'_process.json')
    if(!(Test-Path -LiteralPath $receipt)){
        $process=Get-Process -Id ([int]$worker.pid) -ErrorAction Stop
        $dt=[math]::Abs(($process.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($worker.started_local)).UtcDateTime).TotalSeconds)
        $live=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$worker.pid)
        if($process.ProcessName -ne 'pwsh' -or $dt -gt 30 -or !$live.CommandLine.Contains($worker.entry) -or
           !$live.CommandLine.EndsWith('-Tag '+$NativeTag)){throw 'Original solver invocation identity changed'}
        Write-Output "H22_THERMAL_WAITING_FOR_ALL_NATIVE_CASES $NativeTag pid=$($worker.pid)"
        if(!$process.WaitForExit(18000000)){throw 'Native five-hour window expired; no interruption of native process'}
    }
    $r=Get-Content -LiteralPath $receipt -Encoding UTF8 -Raw|ConvertFrom-Json
    $input=Join-Path $h22 ($NativeTag+'_rating_stage_summary.json')
    if($r.actual_exit_code -ne 0 -or !(Test-Path -LiteralPath $input)){throw 'Native stage did not meet its required checks'}
    $memoryState.actual_electromagnetic_release=$true
    $out=Join-Path $h22 ($ThermalTag+'_conditional_rating.json')
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $ThermalTag -Entry 'g4/h22_thermal_rating_check_v2.py' -TaskArguments @(
       '--electromagnetic-summary',$input,'--output',$out
    )
    $u=Get-Content -LiteralPath $out -Raw -Encoding UTF8|ConvertFrom-Json -Depth 45
    $memoryState.joint_numerical_point_pass=$u.joint_22kW_conditional_numerical_point_pass
    $memoryState.thermal_file=$out
} catch {
    $memoryState.error=$_.Exception.Message
    throw
} finally {
    $memoryState.end_local=Get-Date -Format o
    $memoryState|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $guardedResult -Encoding utf8
}
