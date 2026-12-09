$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$receipt="$root/evidence/fresh_monitor_supported_process.json"
if(Test-Path -LiteralPath $receipt){throw 'Refuse replacing supported receipt'}
$prefs='E:/B4_Supported_Preferences_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs | Out-Null
$entry="$root/tools/supported_entry.m";$log="$root/logs/fresh_monitor_supported.native.log"
$command="run('"+$entry.Replace('\','/').Replace("'","''")+"');"
$start=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$audited=$false;$timedOut=$false;$auditExit=$null
while(-not $proc.HasExited){
 if(-not $audited -and (Test-Path -LiteralPath "$root/evidence/supported_numerical_done.json")){
  & "$root/tools/run_python_script.ps1" -Tag supported_monitor_independent -ScriptRelative tools/audit_supported_monitor.py
  $auditExit=(Get-Content -LiteralPath "$root/evidence/supported_monitor_independent_process.json" -Raw | ConvertFrom-Json).actual_exit_code
  $proc.Refresh();if($proc.HasExited){throw 'Producer exited before audit authorization'}
  @{numerical_audit_exit_code=$auditExit;no_claim_of_zero_residual_misses=$true} | ConvertTo-Json | Set-Content -LiteralPath "$root/evidence/supported_exit_authorized.json" -Encoding UTF8
  $audited=$true
 }
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 60){Write-Warning 'Declared60minute timeout reached for owned supported batch';$timedOut=$true;$proc.Kill($true);break}
 Start-Sleep -Milliseconds 500;$proc.Refresh()
}
$proc.WaitForExit()
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timedOut;settings_initialized_at_entry=$true;working_directory=$root;native_log=$log;preferences=$prefs;independent_audit_before_exit=$audited;audit_exit_code=$auditExit;entry_sha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 12
if($proc.ExitCode -ne 0 -or -not $audited -or $timedOut){throw ('Supported producer exit='+$proc.ExitCode)}
