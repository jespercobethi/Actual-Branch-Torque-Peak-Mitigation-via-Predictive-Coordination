param([string]$RunId='bounded_msvc4_v1',[ValidateRange(1,24)][int]$LastChunk=24)
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
if($RunId -notmatch '^bounded_msvc4_[a-zA-Z0-9_]+$'){throw 'Invalid runid'}
$py='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/后续修复_控制电磁与热验证_20261108_v1/.venv/Scripts/python.exe'
& $py "$root/tools/audit_bounded_msvc4_chunk.py" preflight;if($LASTEXITCODE -ne 0){throw 'Source preflight failed'}
$folder="$root/results/$RunId";New-Item -ItemType Directory -Path "$folder/chunks" -Force|Out-Null
for($index=1;$index -le $LastChunk;$index++){
 $prefix='{0:D3}' -f $index;$receipt="$folder/chunks/${prefix}_process.json";$audit="$folder/chunks/${prefix}_AUDIT.json"
 if(Test-Path -LiteralPath $audit){
  $a=Get-Content -LiteralPath $audit -Raw|ConvertFrom-Json
  if($a.status -ne 'PASS_BOUNDED_CHUNK_NATURAL_EXIT_AND_POST_EXIT_AUDIT'){throw 'Prior chunk not accepted'}
  if($a.source_manifest_sha256 -ne (Get-FileHash -LiteralPath "$root/evidence/bounded_msvc4_source_freeze.json").Hash.ToLowerInvariant()){throw 'Prior chunk source manifest differs'}
  foreach($f in $a.artifacts){if((Get-FileHash -LiteralPath (Join-Path $root $f.path)).Hash.ToLowerInvariant() -ne $f.sha256){throw 'Existing chunk hash drift'}}
  Write-Output "Verified existing accepted chunk $index";continue
 }
 if(Test-Path -LiteralPath $receipt){throw 'Failed/incomplete prior chunk retained; use a new runid'}
 $prefs='E:/B4_Bounded_'+$RunId+'_'+$prefix+'_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
 $entry="$root/tools/bounded_msvc4_entry.m";$log="$folder/chunks/${prefix}.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
 $proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs;B4_BOUND_CHUNK=[string]$index;B4_BOUND_RUN_ID=$RunId} -WorkingDirectory $root -WindowStyle Hidden -PassThru
 $timeout=$false
 while(-not $proc.HasExited){if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 15){$timeout=$true;$proc.Kill($true);break};Start-Sleep -Milliseconds 500;$proc.Refresh()}
 $proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;chunk=$index;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timeout;post_exit_audit=$true;pre_exit_audit_wait=$false;controller_cleanup_requested=$true;preferences=$prefs}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
 if($proc.ExitCode -ne 0 -or $timeout){Get-Content -LiteralPath $log -Tail 10;throw ('Bounded chunk failed '+$index+' exit='+$proc.ExitCode)}
 & $py "$root/tools/audit_bounded_msvc4_chunk.py" $RunId $index *> "$folder/chunks/${prefix}_audit.log"
 if($LASTEXITCODE -ne 0){Get-Content -LiteralPath "$folder/chunks/${prefix}_audit.log" -Tail 15;throw 'Post-exit chunk audit failed'}
 @{run_id=$RunId;accepted_chunks=$index;total_planned_chunks=24;tasks=$index*4}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/bounded_msvc4_progress.json" -Encoding UTF8
 Write-Output "BOUNDED_ACCEPTED $index/24"
}
