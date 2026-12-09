$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$receipt="$root/evidence/outer_interval_process.json";if(Test-Path -LiteralPath $receipt){throw 'Refuse overwrite'}
& "$root/tools/run_python_script.ps1" -Tag outer_interval_source_preflight -ScriptRelative tools/audit_outer_interval_study.py -ScriptArguments @('preflight')
$prefs='E:/B4_OuterInterval_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
$entry="$root/tools/outer_interval_entry.m";$log="$root/logs/outer_interval.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$audited=$false;$timeout=$false;$auditError=$null
while(-not $proc.HasExited){
 if(-not $audited -and -not $auditError -and (Test-Path -LiteralPath "$root/evidence/outer_interval_numerical_done.json")){
  try {
   & "$root/tools/run_python_script.ps1" -Tag outer_interval_independent_audit -ScriptRelative tools/audit_outer_interval_study.py
   $proc.Refresh();if($proc.HasExited){throw 'Producer exited before audit authorization'}
   @{independent_audit_exit=0;producer_still_running=$true}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/outer_interval_exit_authorized.json" -Encoding UTF8
   $audited=$true
  } catch {$auditError=$_.ToString();@{error=$auditError}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/outer_interval_parent_failure.json" -Encoding UTF8}
 }
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 60){Write-Warning 'Declared60min new40 budget';$timeout=$true;$proc.Kill($true);break}
 Start-Sleep -Milliseconds 500;$proc.Refresh()
}
$proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');independent_audit_before_exit=$audited;timed_out=$timeout;audit_error=$auditError;native_log=$log;new_independent_tasks=40;old56_reused_as_new_acceptance=$false;entry_sha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 8
if($proc.ExitCode -ne 0 -or -not $audited -or $timeout){throw ('Outer interval producer failed '+$proc.ExitCode)}
