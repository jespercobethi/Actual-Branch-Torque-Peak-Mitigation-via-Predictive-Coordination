$ErrorActionPreference='Stop'
$root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/environment'
$work='E:/B_g0_matlab_exit_20261105_v2'
if(Test-Path -LiteralPath $work){throw 'Refuse to overwrite existing environment test root'}
New-Item -ItemType Directory -Path $work | Out-Null
New-Item -ItemType Directory -Path (Join-Path $work 'prefs') | Out-Null
$originalPref=$env:MATLAB_PREFDIR
$results=@()
try{
 foreach($case in @('original','isolated_pref','defaultpath')){
  if($case -eq 'original'){$env:MATLAB_PREFDIR=$originalPref}else{$env:MATLAB_PREFDIR=(Join-Path $work 'prefs')}
  $result=Join-Path $root ($case+'_v2.json');$log=Join-Path $root ($case+'_v2.log')
  $clean=if($case -eq 'defaultpath'){'true'}else{'false'}
  $cmd="addpath('$root');diagnose_exit('$result',$clean)"
  $args=@('-wait','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"'))
  $start=Get-Date
  $proc=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList $args -WindowStyle Hidden -WorkingDirectory $work -PassThru
  $pidValue=$proc.Id
  $proc.WaitForExit()
  $exitCode=$proc.ExitCode
  $data=if(Test-Path -LiteralPath $log){Get-Content -LiteralPath $log -Raw}else{''}
  $results+=@{case=$case;pid=$pidValue;start=$start.ToString('o');end=(Get-Date).ToString('o');exit_code=$exitCode;receipt_exists=(Test-Path -LiteralPath $result);settings_error=($data -match 'Settings');log=$log}
  $results | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $root 'matlab_exit_case_receipts_v2.json') -Encoding UTF8
  Write-Output "$case pid=$pidValue exit=$exitCode settings=$($data -match 'Settings')"
 }
}finally{$env:MATLAB_PREFDIR=$originalPref}
