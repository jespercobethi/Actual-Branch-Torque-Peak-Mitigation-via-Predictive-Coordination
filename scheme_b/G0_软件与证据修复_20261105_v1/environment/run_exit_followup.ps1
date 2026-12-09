$ErrorActionPreference='Stop'
$root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/environment'
$work='E:/B_g0_matlab_exit_20261105_v2'
$oldPref=$env:MATLAB_PREFDIR;$results=@()
try{
 $env:MATLAB_PREFDIR=(Join-Path $work 'prefs')
 foreach($case in @('plain','settings_preload','parallel_preload','without_parallel')){
  $receipt=Join-Path $root ('exit_call_'+$case+'.json');$log=Join-Path $root ('exit_call_'+$case+'.log')
  if(Test-Path -LiteralPath $receipt){throw 'Refuse overwrite followup receipt'}
  $cmd="addpath('$root');diagnose_exit_call('$receipt','$case')"
  $p=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -WorkingDirectory $work -PassThru
  $id=$p.Id;$p.WaitForExit();$ec=$p.ExitCode;$txt=Get-Content -LiteralPath $log -Raw
  $results+=@{case=$case;pid=$id;exit_code=$ec;settings_error=($txt -match '错误使用 exit')};$results|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $root 'matlab_exit_followup_receipts.json') -Encoding UTF8
  Write-Output "$case exit=$ec"
 }
}finally{$env:MATLAB_PREFDIR=$oldPref}
