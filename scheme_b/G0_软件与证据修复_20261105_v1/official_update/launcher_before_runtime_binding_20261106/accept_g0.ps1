param([string]$RunRoot=(Join-Path (Split-Path $PSScriptRoot -Parent) 'runs/full_regression_v4'))
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$RunRoot=[IO.Path]::GetFullPath($RunRoot)
if(-not(Test-Path -LiteralPath (Join-Path $RunRoot 'evidence/PIPELINE_DONE.json'))){throw 'Compute pipeline has not completed; G0 acceptance cannot start'}
$safeRoot=$RunRoot.Replace('\','/').Replace("'","''")
$safeTests=(Join-Path $base 'tests').Replace('\','/').Replace("'","''")
$records=@()
for($first=1;$first -le 22;$first+=2){
 $jobs=@()
 foreach($part in $first..([Math]::Min(22,$first+1))){
  $batch="g0_settings=settings;assert(~usejava('jvm'));addpath('$safeTests');verify_g0_regression('$safeRoot',$part,22);"
  $log=Join-Path $base ('evidence/regression_part_'+$part+'.log')
  $proc=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-nojvm','-batch',('"'+$batch+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -PassThru
  $jobs+=@{process=$proc;part=$part;log=$log};Write-Output "G0_ACCEPT_PART $part PID=$($proc.Id)"
 }
 foreach($j in $jobs){
  $j.process.WaitForExit();$records+=@{part=$j.part;pid=$j.process.Id;exit_code=$j.process.ExitCode;log=$j.log;end=(Get-Date).ToString('o')}
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $base 'evidence/regression_process_receipts.json') -Encoding utf8
  if($j.process.ExitCode -ne 0){throw "Regression part $($j.part) failed; preserve $($j.log)"}
 }
}
$python='C:/Users/xuan1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
& $python (Join-Path $base 'tests/merge_regression_parts.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Bounded signal regression merge failed'}
& $python (Join-Path $base 'tests/compare_g0_metrics.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Metric regression failed'}
& $python (Join-Path $PSScriptRoot 'verify_derived_outputs.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Independent artifact/summary validation failed'}
& $python (Join-Path $PSScriptRoot 'build_g0_report.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'G0 report/closure failed'}
Write-Output 'G0_ACCEPTANCE_COMPLETED'
