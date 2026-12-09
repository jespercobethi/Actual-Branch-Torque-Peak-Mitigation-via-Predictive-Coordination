$ErrorActionPreference='Stop'
$root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/environment'
$work='E:/B_g0_matlab_exit_20261105_v2'
$oldPref=$env:MATLAB_PREFDIR;$records=@()
try{
 $env:MATLAB_PREFDIR=(Join-Path $work 'prefs')
 foreach($tag in @('v4_prefix_1','v4_prefix_2','v4_prefix_3','v4_prefix_failure','v4_wrapper_return','v4_wrapper_failure')){
  $result=Join-Path $root ($tag+'_body.json');$receipt=Join-Path $root ($tag+'_receipt.json');$log=Join-Path $root ($tag+'.log')
  if((Test-Path -LiteralPath $result) -or (Test-Path -LiteralPath $receipt)){throw 'Refuse overwrite validation output'}
  $body="diagnose_exit('$result',false)"
  if($tag -eq 'v4_prefix_failure'){$cmd="s=settings;error('g0:InjectedFailure','deliberate validation error')"}
  elseif($tag -eq 'v4_wrapper_failure'){$cmd="addpath('$root');g0_clean_batch_entry('error(''g0:InjectedFailure'',''deliberate validation error'')','$receipt')"}
  elseif($tag -eq 'v4_wrapper_return'){$encoded=$body.Replace("'","''");$cmd="addpath('$root');g0_clean_batch_entry('$encoded','$receipt')"}
  else{$cmd="s=settings;addpath('$root');$body"}
  $p=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -WorkingDirectory $work -PassThru
  $id=$p.Id;$p.WaitForExit();$ec=$p.ExitCode;$txt=Get-Content -LiteralPath $log -Raw
  $records+=@{tag=$tag;pid=$id;exit_code=$ec;settings_error=($txt -match 'Settings');body_receipt=(Test-Path -LiteralPath $result);wrapper_receipt=(Test-Path -LiteralPath $receipt)}
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'natural_exit_validation.json') -Encoding UTF8
  Write-Output "$tag exit=$ec settings=$($txt -match 'Settings')"
 }
}finally{$env:MATLAB_PREFDIR=$oldPref}
