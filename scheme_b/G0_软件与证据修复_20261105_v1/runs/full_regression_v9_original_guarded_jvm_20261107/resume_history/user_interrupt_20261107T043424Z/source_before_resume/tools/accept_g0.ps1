param([string]$RunRoot=(Join-Path (Split-Path $PSScriptRoot -Parent) 'runs/full_regression_v4'),[string]$MatlabExe,[string]$PythonExe,[ValidateRange(1,120)][int]$TimeoutMinutes=30)
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$RunRoot=[IO.Path]::GetFullPath($RunRoot)
if(-not(Test-Path -LiteralPath (Join-Path $RunRoot 'evidence/PIPELINE_DONE.json'))){throw 'Compute pipeline has not completed; G0 acceptance cannot start'}
$acceptLease=[IO.File]::Open((Join-Path $RunRoot 'evidence/independent_acceptance_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
try {
$runManifest=Get-Content -LiteralPath (Join-Path $RunRoot 'evidence/run_manifest.json') -Raw|ConvertFrom-Json
if($runManifest.schema -notin @('g0_run_manifest_v5','g0_run_manifest_v6','g0_run_manifest_v7') -or -not $runManifest.runtime_identity){throw 'Independent acceptance requires a runtime-bound manifest; historical attempts are preserved'}
if(-not $MatlabExe){$MatlabExe=$runManifest.runtime_identity.matlab_executable}
if(-not $PythonExe){$PythonExe=$runManifest.runtime_identity.python_executable}
. (Join-Path $PSScriptRoot 'runtime_identity.ps1')
if((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'runtime_identity.ps1') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $runManifest.runtime_helper_sha256){throw 'Runtime identity helper does not match the compute manifest'}
$acceptRuntime=Get-G0RuntimeIdentity -MatlabExe $MatlabExe -PythonExe $PythonExe
if(($acceptRuntime|ConvertTo-Json -Depth 8 -Compress) -cne ($runManifest.runtime_identity|ConvertTo-Json -Depth 8 -Compress)){throw 'Acceptance runtime differs from compute runtime'}
$safeRoot=$RunRoot.Replace('\','/').Replace("'","''")
$safeTests=(Join-Path $base 'tests').Replace('\','/').Replace("'","''")
$expectedRoot=$acceptRuntime.matlab_root.Replace('\','/').Replace("'","''")
$expectedVersion=$acceptRuntime.version
$entryMode=if($runManifest.entry_mode){$runManifest.entry_mode}else{'batch'}
if($entryMode -notin @('batch','guarded_r')){throw 'Unrecognized bound startup entry mode'}
$expectedBatch=if($entryMode -eq 'batch'){'true'}else{'false'}
$expectedJvm=if($runManifest.java_vm_enabled){'true'}else{'false'}
$preferenceMode=if($runManifest.preference_isolation_mode){$runManifest.preference_isolation_mode}else{'user_default'}
$preferenceRoot=$runManifest.preference_isolation_root
if($preferenceMode -eq 'fresh_per_process' -and -not $preferenceRoot){throw 'Missing bound preference-isolation root'}
$jobCounts=Get-Content -LiteralPath (Join-Path $RunRoot 'config/job_counts.json') -Raw|ConvertFrom-Json
$totalTrajectories=0
foreach($stage in @('observed_baselines','ablations','development','calibration','context_development','validation')){$totalTrajectories += [int]$jobCounts.$stage}
if($totalTrajectories -ne 176){throw 'Independent acceptance requires all original 176 trajectories'}
$comparisonLimit=[int]$runManifest.max_tasks_per_process
$comparisonWorkers=[int]$runManifest.workers_concurrent
if($comparisonLimit -lt 1 -or $comparisonLimit -gt 8 -or $comparisonWorkers -lt 1 -or $comparisonWorkers -gt 2){throw 'Independent acceptance refuses an unbounded runtime plan'}
$comparisonParts=[int][Math]::Ceiling($totalTrajectories/$comparisonLimit)
@{manifest_id=$runManifest.manifest_id;trajectories=$totalTrajectories;parts=$comparisonParts;workers=$comparisonWorkers;max_tasks_per_process=$comparisonLimit;entry_mode=$entryMode;preference_isolation_mode=$preferenceMode;preference_isolation_root=$preferenceRoot}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $RunRoot 'evidence/comparison_plan.json') -Encoding UTF8
$records=@()
for($first=1;$first -le $comparisonParts;$first+=$comparisonWorkers){
 $jobs=@()
 try {
 foreach($part in $first..([Math]::Min($comparisonParts,$first+$comparisonWorkers-1))){
  $workerPref='';$prefAssert=''
  if($preferenceMode -eq 'fresh_per_process'){
   $workerPref=Join-Path $preferenceRoot ('accept_part_'+$part+'_'+[Guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $workerPref|Out-Null
   $prefM=$workerPref.Replace('\','/').Replace("'","''")
   $prefAssert="assert(strcmpi(strrep(prefdir,'\','/'),'$prefM'),'g0:runtime','Acceptance preference directory differs');"
  }
  $batch="g0_settings=settings;assert(batchStartupOptionUsed==$expectedBatch,'g0:runtime','Acceptance startup mode differs');assert(usejava('jvm')==$expectedJvm,'g0:runtime','Acceptance JVM mode differs');assert(strcmpi(strrep(matlabroot,'\','/'),'$expectedRoot'),'g0:runtime','Acceptance MATLAB root differs');assert(strcmp(strtok(version),'$expectedVersion'),'g0:runtime','Acceptance MATLAB version differs');${prefAssert}addpath('$safeTests');verify_g0_regression('$safeRoot',$part,$comparisonParts);"
  if($entryMode -eq 'guarded_r'){$batch="try;$batch;catch g0_accept_error;disp(getReport(g0_accept_error,'extended','hyperlinks','off'));quit(1,'force');end;quit(0,'force');"}
  $log=Join-Path $RunRoot ('logs/regression_part_'+$part+'.log')
  $matlabArguments=@('-wait');if(-not $runManifest.java_vm_enabled){$matlabArguments+='-nojvm'}
  if($entryMode -eq 'guarded_r'){$matlabArguments+=@('-nodesktop','-nosplash','-r',('"'+$batch+'"'))}else{$matlabArguments+=@('-batch',('"'+$batch+'"'))}
  $matlabArguments+=@('-logfile',('"'+$log+'"'))
  if($workerPref){$proc=Start-Process -FilePath $MatlabExe -ArgumentList $matlabArguments -Environment @{MATLAB_PREFDIR=$workerPref} -WindowStyle Hidden -PassThru}
  else{$proc=Start-Process -FilePath $MatlabExe -ArgumentList $matlabArguments -WindowStyle Hidden -PassThru}
  $jobs+=@{process=$proc;part=$part;log=$log;isolated_preference_directory=$workerPref};Write-Output "G0_ACCEPT_PART $part PID=$($proc.Id)"
 }
 } catch {
  foreach($j in $jobs){if(-not $j.process.HasExited){Stop-Process -Id $j.process.Id -Force};$j.process.WaitForExit()}
  throw
 }
 $deadline=(Get-Date).AddMinutes($TimeoutMinutes)
 $timedOut=$false
 while(@($jobs|Where-Object {-not $_.process.HasExited}).Count -gt 0){
  if((Get-Date) -gt $deadline){$timedOut=$true;foreach($j in $jobs){if(-not $j.process.HasExited){Stop-Process -Id $j.process.Id -Force}};break}
  Start-Sleep -Seconds 3
 }
 $failures=@()
 foreach($j in $jobs){
  $j.process.WaitForExit();$records+=@{part=$j.part;pid=$j.process.Id;exit_code=$j.process.ExitCode;log=$j.log;batch_timeout=$timedOut;entry_mode=$entryMode;isolated_preference_directory=$j.isolated_preference_directory;end=(Get-Date).ToString('o')}
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $base 'evidence/regression_process_receipts.json') -Encoding utf8
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $RunRoot 'evidence/regression_process_receipts.json') -Encoding utf8
  if($j.process.ExitCode -ne 0){$failures+="part $($j.part) exit=$($j.process.ExitCode) log=$($j.log)"}
 }
 if($timedOut){throw 'Independent comparison batch timed out; all owned workers stopped and receipts retained'}
 if($failures.Count){throw "Regression comparison failed; both worker outcomes retained: $($failures -join '; ')"}
}
$python=$PythonExe
& $python (Join-Path $base 'tests/merge_regression_parts.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Bounded signal regression merge failed'}
& $python (Join-Path $base 'tests/compare_g0_metrics.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Metric regression failed'}
& $python (Join-Path $PSScriptRoot 'verify_derived_outputs.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'Independent artifact/summary validation failed'}
& $python (Join-Path $PSScriptRoot 'build_g0_report.py') $RunRoot
if($LASTEXITCODE -ne 0){throw 'G0 report/closure failed'}
Write-Output 'G0_ACCEPTANCE_COMPLETED'
} finally { $acceptLease.Dispose() }
