$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$receipt="$root/evidence/versioned_producer_process.json";if(Test-Path -LiteralPath $receipt){throw 'Refuse overwrite'}
& "$root/tools/run_python_script.ps1" -Tag versioned_source_preflight -ScriptRelative tools/audit_versioned_producer.py -ScriptArguments @('preflight')
$prefs='E:/B4_Versioned_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs | Out-Null
$entry="$root/tools/versioned_producer_entry.m";$log="$root/logs/versioned_producer.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$audited=$false;$timeout=$false;$auditError=$null
while(-not $proc.HasExited){
 if(-not $audited -and -not $auditError -and (Test-Path -LiteralPath "$root/evidence/versioned_numerical_done.json")){
  try {
   & "$root/tools/run_python_script.ps1" -Tag versioned_independent_audit -ScriptRelative tools/audit_versioned_producer.py
   $proc.Refresh();if($proc.HasExited){throw 'Producer exited before audit authorization'}
   @{independent_audit_exit=0;producer_still_running=$true}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/versioned_exit_authorized.json" -Encoding UTF8
   $audited=$true
  } catch {$auditError=$_.ToString();@{error=$auditError}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/versioned_parent_failure.json" -Encoding UTF8}
 }
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 60){Write-Warning 'Declared60min producer budget';$timeout=$true;$proc.Kill($true);break}
 Start-Sleep -Milliseconds 500;$proc.Refresh()
}
$proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');independent_audit_before_exit=$audited;timed_out=$timeout;audit_error=$auditError;native_log=$log;settings_initialized_at_entry=$true;matlab_CLR_hashing_intentionally_removed=$true;root_cause_proven=$false;old_heap_failures_reclassified=$false;entry_sha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 10
if($proc.ExitCode -ne 0 -or -not $audited -or $timeout){throw ('Versioned producer failed '+$proc.ExitCode)}
