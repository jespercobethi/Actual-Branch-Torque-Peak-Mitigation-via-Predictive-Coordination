$ErrorActionPreference='Stop'
$base='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/复跑与程序审计_20261105_v1'
$run=Join-Path $base 'replay_week4'
$exe='E:/matlab/bin/matlab.exe'
$scriptFolder=Join-Path $run 'runner_scripts'
New-Item -ItemType Directory -Path $scriptFolder -Force | Out-Null
$records=[System.Collections.Generic.List[object]]::new()
function Save-Progress($phase,$status){
  @{phase=$phase;status=$status;time=(Get-Date).ToString('o');records=@($records.ToArray())} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $base 'evidence/replay_progress.json') -Encoding utf8
}
function Invoke-Pair($phase,$commands,$expected){
  $workers=@()
  for($w=1;$w -le 2;$w++){
    $script=Join-Path $scriptFolder ($phase+'_'+$w+'.m')
    $marker=Join-Path $run ('logs/'+$phase+'_'+$w+'_COMPLETE.json')
    if(Test-Path -LiteralPath $marker){throw "Refuse silent retry: existing $marker"}
    $lines=@("addpath('$run/matlab');",$commands[$w-1],"bweek2.write_json('$marker',struct('completed',true,'phase','$phase','worker',$w));")
    [System.IO.File]::WriteAllText($script,($lines -join "`r`n"),[System.Text.UTF8Encoding]::new($false))
    $log=Join-Path $run ('logs/'+$phase+'_'+$w+'.log')
    $arg=@('-wait','-batch',('"run('''+$script.Replace('\','/')+''')"'),'-logfile',('"'+$log+'"'))
    $proc=Start-Process -FilePath $exe -ArgumentList $arg -WindowStyle Hidden -PassThru -WorkingDirectory $run
    $workers+=@{worker=$w;process=$proc;marker=$marker;log=$log;start=(Get-Date)}
    $records.Add(@{phase=$phase;worker=$w;pid=$proc.Id;start=(Get-Date).ToString('o');log=$log})
    Write-Output "START $phase worker=$w PID=$($proc.Id)"
  }
  Save-Progress $phase 'RUNNING'
  $deadline=(Get-Date).AddMinutes(45)
  while(@($workers | Where-Object { -not $_.process.HasExited }).Count -gt 0){
    if((Get-Date) -gt $deadline){Save-Progress $phase 'TIMEOUT_ATTENTION_REQUIRED';throw "$phase exceeded 45 minute phase timeout; worker processes retained for diagnosis"}
    Start-Sleep -Seconds 5
  }
  foreach($item in $workers){
    $item.process.WaitForExit()
    $last=$records | Where-Object {$_.phase -eq $phase -and $_.worker -eq $item.worker} | Select-Object -Last 1
    $last.end=(Get-Date).ToString('o');$last.exit_code=$item.process.ExitCode;$last.completed=Test-Path -LiteralPath $item.marker
    if(-not $last.completed){Save-Progress $phase 'FAILED';throw "Worker $($item.worker) did not create complete marker; see $($item.log)"}
  }
  if($expected -gt 0){
    $result=Join-Path $run ('results/'+$phase)
    $done=@(Get-ChildItem -LiteralPath $result -Filter '*_DONE.json' -File).Count
    $failed=@(Get-ChildItem -LiteralPath $result -Filter '*_FAILED.json' -File).Count
    if($done -ne $expected -or $failed -ne 0){Save-Progress $phase 'TASK_FAILURE';throw "$phase done=$done expected=$expected failed=$failed"}
    Write-Output "COMPLETE $phase done=$done failed=$failed"
  } else { Write-Output "COMPLETE $phase" }
  Save-Progress $phase 'COMPLETED'
}
try{
  Invoke-Pair 'observed_baselines' @("run_week4_batch('observed_baselines',1,2);","run_week4_batch('observed_baselines',2,2);") 8
  Invoke-Pair 'ablations' @("check_week4;run_week4_batch('ablations',1,2);","run_week4_batch('ablations',2,2);") 16
  Invoke-Pair 'development' @("run_week4_batch('development',1,2);","run_week4_batch('development',2,2);") 24
  Invoke-Pair 'calibration' @("run_week4_batch('calibration',1,2);","run_week4_batch('calibration',2,2);") 8
  Invoke-Pair 'context_development' @("run_week4_batch('context_development',1,2);","run_week4_batch('context_development',2,2);") 24
  Invoke-Pair 'validation' @("run_week4_batch('validation',1,2);","run_week4_batch('validation',2,2);") 96
  Invoke-Pair 'window_audits' @("run_week4_window_audit('calibration',1,2);run_week4_window_audit('validation',1,2);","run_week4_window_audit('calibration',2,2);run_week4_window_audit('validation',2,2);") 0
  Invoke-Pair 'postprocess' @("extract_week4_events;","audit_week4_validation;") 0
  Save-Progress 'ALL' 'COMPLETED'
}catch{
  $_ | Out-String | Set-Content -LiteralPath (Join-Path $base 'evidence/replay_controller_failure.txt') -Encoding utf8
  Write-Error $_
  exit 1
}
