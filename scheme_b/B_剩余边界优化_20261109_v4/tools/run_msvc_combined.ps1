$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$receipt="$root/evidence/msvc_combined_process.json";if(Test-Path -LiteralPath $receipt){throw 'Refuse overwrite'}
& "$root/tools/run_python_script.ps1" -Tag msvc_combined_source_preflight -ScriptRelative tools/audit_msvc_known56.py -ScriptArguments @('preflight')
$prefs='E:/B4_MSVC96_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
$entry="$root/tools/msvc_combined_entry.m";$log="$root/logs/msvc_combined.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$audited=$false;$timeout=$false;$auditError=$null
while(-not $proc.HasExited){
 if(-not $audited -and -not $auditError -and (Test-Path -LiteralPath "$root/evidence/msvc_combined_numerical_done.json")){
  try {
   & "$root/tools/run_python_script.ps1" -Tag msvc_combined_known56_audit -ScriptRelative tools/audit_msvc_known56.py
   & "$root/tools/run_python_script.ps1" -Tag msvc_combined_new40_audit -ScriptRelative tools/audit_msvc_new40.py
   $proc.Refresh();if($proc.HasExited){throw 'Producer exited before audit authorization'}
   @{known56_audit_exit=0;new40_audit_exit=0;producer_still_running=$true}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/msvc_combined_exit_authorized.json" -Encoding UTF8
   $audited=$true
  } catch {$auditError=$_.ToString();@{error=$auditError}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/msvc_combined_parent_failure.json" -Encoding UTF8}
 }
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 90){Write-Warning 'Declared90min MSVC96 budget';$timeout=$true;$proc.Kill($true);break}
 Start-Sleep -Milliseconds 500;$proc.Refresh()
}
$proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');independent_audits_before_exit=$audited;timed_out=$timeout;audit_error=$auditError;native_log=$log;known_software_regression_tasks=56;new_independent_outer_interval_tasks=40;new_independent_control_tasks=0;entry_sha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 12
if($proc.ExitCode -ne 0 -or -not $audited -or $timeout){throw ('MSVC96 producer failed '+$proc.ExitCode)}
