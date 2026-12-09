param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[int]$TimeoutMinutes=20)
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$config=Get-Content -Raw -LiteralPath (Join-Path $root 'config/active_storage_no_C_20261111.json')|ConvertFrom-Json
if($config.status -ne 'NO_PROJECT_EXPERIMENTAL_WRITES_TO_C'){throw 'Storage migration is not complete'}
$pauseFile=Join-Path $root 'config/experiment_pause_20261111.json';if(Test-Path -LiteralPath $pauseFile){$pause=Get-Content -Raw -LiteralPath $pauseFile|ConvertFrom-Json;if($pause.status -in @('USER_PAUSED','ROUND_COMPLETE')){throw 'No additional MATLAB experiment is authorized after the paused or completed round'}}
$target=(Resolve-Path -LiteralPath (Join-Path $root $Entry)).Path;if(-not $target.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside project'}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json');$log=Join-Path $root ('logs/'+$Tag+'.native.log');if((Test-Path -LiteralPath $receipt)-or(Test-Path -LiteralPath $log)){throw 'Refuse overwrite'}
$taskTemp=[IO.Path]::GetFullPath($config.temp_root);if(-not $taskTemp.StartsWith('E:\',[StringComparison]::OrdinalIgnoreCase)){throw 'Temporary files must remain on E'};New-Item -ItemType Directory -Path $taskTemp -Force|Out-Null
$prefs=Join-Path $config.work_root ('_matlabprefs/'+$Tag+'_'+[guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $prefs -Force|Out-Null
$command="run('"+$target.Replace('\','/')+"');";$begin=[DateTimeOffset]::UtcNow
$proc=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs;TEMP=$taskTemp;TMP=$taskTemp} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$timeout=$false;while(-not $proc.HasExited){if(([DateTimeOffset]::UtcNow-$begin).TotalMinutes -gt $TimeoutMinutes){$timeout=$true;$proc.Kill($true);break};Start-Sleep -Milliseconds 500;$proc.Refresh()};$proc.WaitForExit()
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$begin.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$target;entry_sha256=(Get-FileHash -LiteralPath $target).Hash.ToLowerInvariant();preferences=$prefs;temporary_directory=$taskTemp;timed_out=$timeout;C_experimental_output_allowed=$false}|ConvertTo-Json|Set-Content -LiteralPath $receipt -Encoding utf8
Get-Content -LiteralPath $log -Tail 8;if($timeout -or $proc.ExitCode -ne 0){throw ('MATLAB failed '+$proc.ExitCode)}
