$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent;$receipt="$root/evidence/numerical_readback_process.json"
if(Test-Path -LiteralPath $receipt){throw 'Readback receipt exists'}
$prefs='E:/B4_Readback_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
$entry="$root/tools/readback_entry.m";$log="$root/logs/numerical_readback.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$audited=$false;$timeout=$false
while(-not $proc.HasExited){
 if(-not $audited -and (Test-Path -LiteralPath "$root/evidence/readback_matlab_done.json")){
  & "$root/tools/run_python_script.ps1" -Tag numerical_monitor_independent -ScriptRelative tools/audit_numerical_only_monitor.py
  $proc.Refresh();if($proc.HasExited){throw 'Readback exited before authorization'}
  @{independent_python_audit_exit=0;producer_exit_failures_preserved=$true}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/readback_exit_authorized.json" -Encoding UTF8
  $audited=$true
 }
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 30){Write-Warning 'Declared readback timeout';$timeout=$true;$proc.Kill($true);break}
 Start-Sleep -Milliseconds 500;$proc.Refresh()
}
$proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');independent_audit_before_exit=$audited;timed_out=$timeout;producer_exit_gate_pass=$false;native_log=$log}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 8
if($proc.ExitCode -ne 0 -or -not $audited){throw ('Numerical readback exit='+$proc.ExitCode)}
