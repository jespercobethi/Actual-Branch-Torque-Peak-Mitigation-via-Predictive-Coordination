$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$project=Split-Path $base -Parent
$pipeline=Join-Path $base 'tools/run_repair_pipeline.ps1'
$runs=@((Join-Path $PSScriptRoot 'portability/中文运行_v2'),'E:/B_G0_portable_20261106_v2')
$records=@()
foreach($run in $runs) {
 & $pipeline -ProjectRoot $project -RunRoot $run -Stage preflight
 $safe=$run.Replace('\','/').Replace("'","''")
 $log=Join-Path $run 'logs/portability_smoke.log'
 & 'E:/matlab/bin/matlab.exe' -wait -batch "g0_settings=settings;addpath('$safe/matlab');run_week4_batch('observed_baselines',1,8,1);" -logfile $log
 $code=$LASTEXITCODE
 $done=@(Get-ChildItem -LiteralPath (Join-Path $run 'results/observed_baselines') -Filter '*_DONE.json' -File)
 $failed=@(Get-ChildItem -LiteralPath (Join-Path $run 'results/observed_baselines') -Filter '*_FAILED.json' -File)
 $clean=-not((Get-Content -LiteralPath $log -Raw) -match "Settings|错误使用 exit")
 $pass=$code -eq 0 -and $done.Count -eq 1 -and $failed.Count -eq 0 -and $clean
 if($done.Count -eq 1){$r=Get-Content -LiteralPath $done[0].FullName -Raw|ConvertFrom-Json;$pass=$pass -and $r.regression.applicable -and $r.regression.state_difference -lt 1e-8 -and $r.regression.tau_difference_Nm -lt 1e-6}
 $records+=@{run_root=$run;exit_code=$code;done=$done.Count;failed=$failed.Count;clean_exit_log=$clean;passed=$pass}
 if(-not $pass){throw "Portability smoke failed; preserve $run"}
}
@{checks=$records.Count;passed=@($records|Where-Object {$_.passed}).Count;details=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/portability_smoke_checks.json') -Encoding utf8
