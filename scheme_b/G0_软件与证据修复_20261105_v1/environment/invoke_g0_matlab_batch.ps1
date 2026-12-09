param(
 [Parameter(Mandatory=$true)][string]$Code,
 [Parameter(Mandatory=$true)][string]$WorkingDirectory,
 [Parameter(Mandatory=$true)][string]$LogPath,
 [Parameter(Mandatory=$true)][string]$ProcessReceipt,
 [string]$MatlabExe='E:/matlab/bin/matlab.exe'
)
$ErrorActionPreference='Stop'
if(-not (Test-Path -LiteralPath $WorkingDirectory -PathType Container)){throw 'WorkingDirectory must exist'}
if((Test-Path -LiteralPath $LogPath) -or (Test-Path -LiteralPath $ProcessReceipt)){throw 'Refuse to overwrite an earlier run'}
if($Code -match '(?i)(^|[;,\s])(exit|quit)\s*(\(|;|$)'){throw 'G0 batches must return naturally; explicit exit/quit is not accepted'}
$command='g0_runtime_settings=settings;'+$Code
$start=Get-Date
$p=Start-Process -FilePath $MatlabExe -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$LogPath+'"')) -WindowStyle Hidden -WorkingDirectory $WorkingDirectory -PassThru
$pidValue=$p.Id;$p.WaitForExit();$codeValue=$p.ExitCode
$log=if(Test-Path -LiteralPath $LogPath){Get-Content -LiteralPath $LogPath -Raw}else{''}
$state=if($codeValue -eq 0 -and $log -notmatch '函数或变量 ''Settings''|Unrecognized function or variable ''Settings'''){'PROCESS_COMPLETED'}else{'PROCESS_FAILED'}
$result=@{schema='G0_matlab_process_v1';pid=$pidValue;start=$start.ToString('o');end=(Get-Date).ToString('o');exit_code=$codeValue;status=$state;settings_initialization='base workspace, ordinary settings call';exit_route='natural -batch';log=$LogPath;command=$command;scope='Process completion only; task receipts and data require separate verification'}
$tmp=$ProcessReceipt+'.partial'
$result|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $tmp -Encoding UTF8
Move-Item -LiteralPath $tmp -Destination $ProcessReceipt
Write-Output "$state PID=$pidValue ExitCode=$codeValue"
if($state -eq 'PROCESS_FAILED'){exit 1}
