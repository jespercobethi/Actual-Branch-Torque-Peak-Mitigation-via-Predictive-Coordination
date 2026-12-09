$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$root=Join-Path $PSScriptRoot 'nojvm_entry_probe_v4'
$safe=$root.Replace('\','/').Replace("'","''")
$jobs=@();$records=@()
foreach($w in 3,4){
 $log=Join-Path $base ('evidence/nojvm_real_probe_worker'+$w+'.log')
 if(Test-Path -LiteralPath $log){throw 'Preserve an earlier probe; do not overwrite'}
 $cmd="g0_settings=settings;assert(~usejava('jvm'));addpath('$safe/matlab');run_week4_batch('validation',$w,12);"
 $p=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-nojvm','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -PassThru
 $jobs+=@{process=$p;worker=$w;log=$log}
}
foreach($j in $jobs){$j.process.WaitForExit();$records+=@{worker=$j.worker;pid=$j.process.Id;exit_code=$j.process.ExitCode;log=$j.log}}
$done=@(Get-ChildItem -LiteralPath (Join-Path $root 'results/validation') -Filter '*_DONE.json' -File).Count
$failed=@(Get-ChildItem -LiteralPath (Join-Path $root 'results/validation') -Filter '*_FAILED.json' -File).Count
$pass=@($records|Where-Object {$_.exit_code -ne 0}).Count -eq 0 -and $done -eq 16 -and $failed -eq 0
@{passed=$pass;trajectories=$done;task_failures=$failed;java_vm_enabled=$false;hash_backend='Windows_NET_streaming_SHA256';processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $base 'evidence/nojvm_real_probe.json') -Encoding utf8
if(-not $pass){throw 'No-JVM real workload probe failed; preserve data and logs'}
