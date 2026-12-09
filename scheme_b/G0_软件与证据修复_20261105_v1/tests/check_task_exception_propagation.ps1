$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$root=Join-Path $base 'tests/task_exception_propagation_20261107'
$prefs='E:/G0_Task_Exception_Probe_20261107'
if((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $prefs)){throw 'Preserve prior paired exception-propagation evidence'}
New-Item -ItemType Directory -Path $root|Out-Null
New-Item -ItemType Directory -Path $prefs|Out-Null
$beforeCode=Join-Path $root 'before_code';Copy-Item -LiteralPath (Join-Path $base 'work') -Destination $beforeCode -Recurse
Copy-Item -LiteralPath (Join-Path $base 'diagnostics_20261107/source_before_exception_rethrow/run_week4_batch.m') -Destination (Join-Path $beforeCode 'matlab/run_week4_batch.m') -Force
$records=@()
foreach($version in @('before','after')){
 $code=if($version -eq 'before'){$beforeCode}else{Join-Path $base 'work'}
 $run=Join-Path $root $version
 $prefRoot=Join-Path $prefs $version
 & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $run -CodeRoot $code -MatlabExe 'E:/matlab/bin/matlab.exe' -PythonExe 'C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe' -Stage preflight -Workers 1 -MaxTasksPerProcess 1 -PreferenceIsolationRoot $prefRoot
 $jobPref=Join-Path $prefRoot 'injected_bad_job';New-Item -ItemType Directory -Path $jobPref|Out-Null
 $m=$run.Replace('\','/').Replace("'","''");$p=$jobPref.Replace('\','/').Replace("'","''")
 $cmd="g0_settings=settings;assert(strcmpi(strrep(prefdir,'\','/'),'$p'));addpath('$m/matlab');bweek4.setup();z=load('$m/config/prepared_jobs.mat');q=z.stages.development{2};q.cfg=struct();z.stages.development{2}=q;save('$m/config/prepared_jobs.mat','-struct','z','-v7');fprintf('FAULT_FIXTURE_ONLY bad cfg injected after preflight to exercise worker catch\n');run_week4_batch('development',2,24);fprintf('WORKER_RETURNED_NORMALLY\n');"
 $log=Join-Path $run 'logs/injected_exception.log'
 [IO.File]::WriteAllText((Join-Path $run 'runner_scripts/injected_exception.m'),$cmd,[Text.UTF8Encoding]::new($false))
 $process=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-nojvm','-batch',('"'+$cmd+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$jobPref} -WindowStyle Hidden -WorkingDirectory $run -PassThru
 $deadline=(Get-Date).AddMinutes(3);$timeout=$false
 while(-not $process.HasExited){if((Get-Date) -gt $deadline){$timeout=$true;Stop-Process -Id $process.Id -Force;break};Start-Sleep -Seconds 2}
 $process.WaitForExit()
 $folder=Join-Path $run 'results/development'
 $failed=@(Get-ChildItem -LiteralPath $folder -File -Filter '*_FAILED.json');$done=@(Get-ChildItem -LiteralPath $folder -File -Filter '*_DONE.json');$mat=@(Get-ChildItem -LiteralPath $folder -File -Filter '*.mat')
 $record=@{version=$version;exit_code=$process.ExitCode;timeout=$timeout;failed_receipts=$failed.Count;done_receipts=$done.Count;trajectory_MATs=$mat.Count;source_sha256=(Get-FileHash -LiteralPath (Join-Path $run 'matlab/run_week4_batch.m')).Hash;log=$log;fixture_scope='Deliberately invalid cloned cfg after preflight; not a scientific trajectory or formal G0 run'}
 $records+=$record
 $records|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'paired_process_receipts.json') -Encoding UTF8
 $expected=if($version -eq 'before'){0}else{1}
 if($timeout -or $process.ExitCode -ne $expected -or $failed.Count -ne 1 -or $done.Count -ne 0 -or $mat.Count -ne 0){throw "Unexpected paired exception probe result for $version; preserve all evidence"}
 if($version -eq 'before' -and (Get-Content -LiteralPath $log -Raw) -notmatch 'WORKER_RETURNED_NORMALLY'){throw 'Before-version did not reach the expected swallowed-exception return'}
 if($version -eq 'after' -and (Get-Content -LiteralPath $log -Raw) -match 'WORKER_RETURNED_NORMALLY'){throw 'After-version incorrectly returned normally'}
 Write-Output "TASK_EXCEPTION_PROBE $version exit=$($process.ExitCode) failed_receipts=$($failed.Count)"
}
@{checks=2;passed=2;before_error_was_swallowed=$true;after_error_propagated=$true;no_scientific_data_committed=$true;original_project_config_changed=$false;full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'task_exception_checks.json') -Encoding UTF8
Write-Output 'TASK_EXCEPTION_PROPAGATION_2_CHECKS_PASS'
