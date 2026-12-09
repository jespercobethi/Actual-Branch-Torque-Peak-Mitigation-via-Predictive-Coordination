$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
for($index=1;$index -le 2;$index++){
 $receipt="$root/evidence/csim_readback_v2_${index}_process.json";if(Test-Path -LiteralPath $receipt){throw 'Readback receipt exists'}
 $prefs='E:/B4_CsimRead2_'+$index+'_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
 $entry="$root/tools/csim_numeric_readback_entry.m";$log="$root/logs/csim_readback_v2_${index}.native.log";$command="run('"+$entry.Replace('\','/')+"');";$start=[DateTimeOffset]::UtcNow
 $proc=Start-Process -FilePath E:/matlab/bin/matlab.exe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs;B4_READBACK_ID=[string]$index} -WorkingDirectory $root -WindowStyle Hidden -PassThru
 $timeout=$false
 while(-not $proc.HasExited){if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 20){$timeout=$true;$proc.Kill($true);break};Start-Sleep -Milliseconds 500;$proc.Refresh()}
 $proc.WaitForExit();@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timeout;controller_MEX_execution=$false;CLR_hash_calls=$false;readback=$index}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding UTF8
 Get-Content -LiteralPath $log -Tail 4
 if($proc.ExitCode -ne 0 -or $timeout){throw ('Readback failed '+$index+' exit='+$proc.ExitCode)}
}
