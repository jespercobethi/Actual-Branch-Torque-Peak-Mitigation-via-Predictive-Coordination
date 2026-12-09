$ErrorActionPreference='Stop'
$root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/environment'
$work='E:/B_g0_matlab_exit_20261105_v2'
$oldPref=$env:MATLAB_PREFDIR;$records=@()
try{
 $env:MATLAB_PREFDIR=(Join-Path $work 'prefs')
 foreach($tag in @('v3_control_auto','v3_initialized_auto','v3_fixed_1','v3_fixed_2','v3_fixed_3','v3_fixed_failure')){
  $result=Join-Path $root ($tag+'_body.json');$receipt=Join-Path $root ($tag+'_receipt.json');$log=Join-Path $root ($tag+'.log')
  if((Test-Path -LiteralPath $result) -or (Test-Path -LiteralPath $receipt)){throw 'Refuse overwrite validation output'}
  $body="diagnose_exit('$result',false)"
  if($tag -eq 'v3_control_auto'){$cmd="addpath('$root');$body"}
  elseif($tag -eq 'v3_initialized_auto'){$cmd="addpath('$root');s=settings;$body"}
  elseif($tag -eq 'v3_fixed_failure'){$cmd="addpath('$root');g0_clean_batch_entry('error(''g0:InjectedFailure'',''deliberate validation error'')','$receipt')"}
  else{$encoded=$body.Replace("'","''");$cmd="addpath('$root');g0_clean_batch_entry('$encoded','$receipt')"}
  $p=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -WorkingDirectory $work -PassThru
  $id=$p.Id;$p.WaitForExit();$ec=$p.ExitCode;$txt=Get-Content -LiteralPath $log -Raw
  $records+=@{tag=$tag;pid=$id;exit_code=$ec;settings_error=($txt -match 'Settings');body_receipt=(Test-Path -LiteralPath $result);wrapper_receipt=(Test-Path -LiteralPath $receipt)}
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'settings_init_validation.json') -Encoding UTF8
  Write-Output "$tag exit=$ec settings=$($txt -match 'Settings')"
 }
}finally{$env:MATLAB_PREFDIR=$oldPref}
