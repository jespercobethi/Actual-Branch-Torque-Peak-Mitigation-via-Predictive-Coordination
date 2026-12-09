param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[int]$TimeoutMinutes=20)
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$target=(Resolve-Path -LiteralPath (Join-Path $root $Entry)).Path
if(-not $target.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside root'}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json');$log=Join-Path $root ('logs/'+$Tag+'.native.log')
if((Test-Path -LiteralPath $receipt) -or (Test-Path -LiteralPath $log)){throw 'Refuse overwrite'}
$prefs='E:/B_v6_prefs_'+$Tag+'_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs|Out-Null
$command="run('"+$target.Replace('\','/')+"');";$begin=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$timeout=$false
while(-not $proc.HasExited){if(([DateTimeOffset]::UtcNow-$begin).TotalMinutes -gt $TimeoutMinutes){$timeout=$true;$proc.Kill($true);break};Start-Sleep -Milliseconds 500;$proc.Refresh()}
$proc.WaitForExit()
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$begin.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$target;entry_sha256=(Get-FileHash -LiteralPath $target).Hash.ToLowerInvariant();preferences=$prefs;timed_out=$timeout}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding utf8
Get-Content -LiteralPath $log -Tail 8
if($timeout -or $proc.ExitCode -ne 0){throw ('MATLAB failed '+$proc.ExitCode)}
