[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$ProjectRoot,
 [Parameter(Mandatory=$true)][string]$RunRoot,
 [string]$ReferenceRoot,
 [string]$CodeRoot=(Join-Path (Split-Path $PSScriptRoot -Parent) 'work'),
 [string]$MatlabExe='E:/matlab/bin/matlab.exe',
 [string]$PythonExe='C:/Users/xuan1/AppData/Local/Python/pythoncore-3.14-64/python.exe',
 [ValidateSet('all','runtime_plan','preflight','observed_baselines','checks','ablations','development','calibration','context_development','validation','window_audits','postprocess','summary','validate')][string]$Stage='all',
 [switch]$Resume,
 [int]$Workers=2,
 [int]$TimeoutMinutes=60,
 [ValidateRange(1,16)][int]$MaxTasksPerProcess=8,
 [string]$PreferenceIsolationRoot,
 [ValidateSet('batch','guarded_r')][string]$EntryMode='batch',
 [switch]$UseJvm
)
$ErrorActionPreference='Stop'
if($Workers -lt 1 -or $Workers -gt 2){throw 'Workers must be 1 or 2'}
$ProjectRoot=[IO.Path]::GetFullPath($ProjectRoot)
$RunRoot=[IO.Path]::GetFullPath($RunRoot)
$CodeRoot=[IO.Path]::GetFullPath($CodeRoot)
if(-not $ReferenceRoot){$ReferenceRoot=Join-Path $ProjectRoot 'week3_20261026_v2'}
$ReferenceRoot=[IO.Path]::GetFullPath($ReferenceRoot)
foreach($p in @($ProjectRoot,$CodeRoot,$ReferenceRoot,$MatlabExe,$PythonExe)){if(-not(Test-Path -LiteralPath $p)){throw "Preflight missing dependency: $p"}}
$preferenceMode='user_default'
if($PreferenceIsolationRoot){
 $PreferenceIsolationRoot=[IO.Path]::GetFullPath($PreferenceIsolationRoot)
 if($PreferenceIsolationRoot -match '[^\x21-\x7e]'){throw 'Isolated MATLAB preference root must be an ASCII path without spaces'}
 if(-not (Get-Command Start-Process).Parameters.ContainsKey('Environment')){throw 'Per-child preference isolation requires PowerShell Start-Process -Environment support'}
 New-Item -ItemType Directory -Path $PreferenceIsolationRoot -Force|Out-Null
 $preferenceMode='fresh_per_process'
}
function Quote-Matlab([string]$s){return $s.Replace('\','/').Replace("'","''")}
function Write-JsonAtomic([string]$path,$value){$tmp=$path+'.partial';$json=$value|ConvertTo-Json -Depth 40;[IO.File]::WriteAllText($tmp,$json,[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $tmp -Destination $path -Force}
function Hash-Text([string]$s){$h=[Security.Cryptography.SHA256]::Create();try{return ([BitConverter]::ToString($h.ComputeHash([Text.Encoding]::UTF8.GetBytes($s)))).Replace('-','').ToLowerInvariant()}finally{$h.Dispose()}}
function Get-PartitionCount([int]$count){return [int]($Workers*[Math]::Ceiling($count/($Workers*$MaxTasksPerProcess)))}
$jobCounts=Get-Content -LiteralPath (Join-Path $CodeRoot 'config/job_counts.json') -Raw|ConvertFrom-Json
if($Stage -eq 'runtime_plan'){
 $plan=@()
 foreach($name in @('observed_baselines','ablations','development','calibration','context_development','validation')){
  $count=[int]$jobCounts.$name;$parts=Get-PartitionCount $count
  foreach($worker in 1..$parts){$ids=@(1..$count|Where-Object {(($_-1)%$parts) -eq ($worker-1)});$plan+=@{stage=$name;worker=$worker;partitions=$parts;task_ids=$ids;tasks=$ids.Count}}
 }
 @{schema='g0_bounded_process_v7';launch_mode='direct_base_command';entry_mode=$EntryMode;java_vm_enabled=[bool]$UseJvm;hash_backend='Windows_NET_streaming_SHA256';max_tasks_per_process=$MaxTasksPerProcess;workers_concurrent=$Workers;plan=$plan}|ConvertTo-Json -Depth 8
 return
}
function Get-CodeFiles([string]$root){
 $list=@()
 foreach($dir in @('matlab','config','vendor','dependency')){
  $folder=Join-Path $root $dir;if(-not(Test-Path -LiteralPath $folder)){throw "Missing code/config directory: $folder"}
  foreach($f in Get-ChildItem -LiteralPath $folder -File -Recurse){$list+=@{path=$f.FullName.Substring($root.TrimEnd('\','/').Length+1).Replace('\','/');sha256=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant();bytes=$f.Length}}
 }
 foreach($name in @('build_week4_summary.py')){$p=Join-Path $root $name;if(-not(Test-Path -LiteralPath $p)){throw "Missing summary source: $p"};$list+=@{path=$name;sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant();bytes=(Get-Item -LiteralPath $p).Length}}
 return @($list|Sort-Object {$_.path})
}
$inputFiles=Get-CodeFiles $CodeRoot
. (Join-Path $PSScriptRoot 'runtime_identity.ps1')
$runtimeHelperHash=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'runtime_identity.ps1') -Algorithm SHA256).Hash.ToLowerInvariant()
$runtimeIdentity=Get-G0RuntimeIdentity -MatlabExe $MatlabExe -PythonExe $PythonExe
$runtimeIdentityText=$runtimeIdentity|ConvertTo-Json -Depth 8 -Compress
$signaturePayload=@{source=$inputFiles;project_root=$ProjectRoot;reference_root=$ReferenceRoot;runner_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()}
# Explicit stable order; dictionaries are not used to derive the signature.
$signatureText=($inputFiles|ForEach-Object {$_.path+'|'+$_.sha256+'|'+$_.bytes}) -join "`n"
$signatureText+="`nPROJECT=$ProjectRoot`nREFERENCE=$ReferenceRoot`nRUNNER=$($signaturePayload.runner_sha256)`nWORKERS=$Workers`nMAX_TASKS_PER_PROCESS=$MaxTasksPerProcess`nUSE_JVM=$([bool]$UseJvm)"
$signatureText+="`nRUNTIME_HELPER=$runtimeHelperHash`nRUNTIME=$runtimeIdentityText"
$signatureText+="`nPREFERENCE_MODE=$preferenceMode`nPREFERENCE_ROOT=$PreferenceIsolationRoot"
$signatureText+="`nENTRY_MODE=$EntryMode"
$inputSignature=Hash-Text $signatureText
$manifestId=Hash-Text ($inputSignature+"`nRUN=$RunRoot")
$records=[Collections.Generic.List[object]]::new()
$lease=$null
$runM=Quote-Matlab $RunRoot
function Acquire-Lease {
 $script:lease=[IO.File]::Open((Join-Path $RunRoot 'evidence/pipeline_owner.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 $bytes=[Text.Encoding]::UTF8.GetBytes("PID=$PID START=$((Get-Date).ToString('o'))");$script:lease.SetLength(0);$script:lease.Write($bytes,0,$bytes.Length);$script:lease.Flush()
 $prior=Join-Path $RunRoot 'evidence/pipeline_progress.json'
 if(Test-Path -LiteralPath $prior){
  $q=Get-Content -LiteralPath $prior -Raw|ConvertFrom-Json
  foreach($entry in $q.records){if($entry.status -eq 'RUNNING' -and (Get-Process -Id $entry.pid -ErrorAction SilentlyContinue)){throw "Prior MATLAB worker PID $($entry.pid) is still alive; do not run duplicate owners"}}
 }
}
function Invoke-MatlabBatch([string]$phase,[string[]]$commands){
 $items=@();$scripts=Join-Path $RunRoot 'runner_scripts'
 foreach($w in 1..$commands.Count){
  $command=$commands[$w-1];$func='g0_'+$phase+'_'+$w
  $script=Join-Path $scripts ($func+'.m');$receipt=Join-Path $RunRoot ('logs/'+$phase+'_'+$w+'_COMPLETE.json')
  $safeCommand=$command.Replace("'","''");$safeReceipt=Quote-Matlab $receipt
  $expectedJvm=if($UseJvm){'true'}else{'false'}
  $expectedRoot=Quote-Matlab $runtimeIdentity.matlab_root
  $expectedVersion=$runtimeIdentity.version
  $expectedBatch=if($EntryMode -eq 'batch'){'true'}else{'false'}
  $workerPref='';$prefAssert=''
  if($PreferenceIsolationRoot){
   $workerPref=Join-Path $PreferenceIsolationRoot ($func+'_'+[Guid]::NewGuid().ToString('N'))
   New-Item -ItemType Directory -Path $workerPref|Out-Null
   $prefAssert="assert(strcmpi(strrep(prefdir,'\','/'),'$(Quote-Matlab $workerPref)'),'g0:runtime','Actual preference directory differs from the isolated child directory');"
  }
  $batch="g0_settings=settings;assert(batchStartupOptionUsed==$expectedBatch,'g0:runtime','Actual startup entry differs from manifest');assert(usejava('jvm')==$expectedJvm,'g0:runtime','JVM mode mismatch');assert(strcmpi(strrep(matlabroot,'\','/'),'$expectedRoot'),'g0:runtime','Actual MATLAB root differs from manifest');assert(strcmp(strtok(version),'$expectedVersion'),'g0:runtime','Actual MATLAB version differs from manifest');${prefAssert}addpath('$runM/matlab');$command;g0.write_json('$safeReceipt',struct('completed',true,'launch_mode','direct_base_command','entry_mode','$EntryMode','batch_startup_option_used',batchStartupOptionUsed,'jvm_enabled',usejava('jvm'),'hash_backend','Windows_NET_streaming_SHA256','matlab_root',matlabroot,'matlab_version',version,'actual_preference_directory',prefdir,'preference_isolation_mode','$preferenceMode'));"
  if($EntryMode -eq 'guarded_r'){$batch="try;$batch;catch g0_launch_error;disp(getReport(g0_launch_error,'extended','hyperlinks','off'));quit(1,'force');end;quit(0,'force');"}
  $text=$batch+"`r`n"
  [IO.File]::WriteAllText($script,$text,[Text.UTF8Encoding]::new($false))
  $log=Join-Path $RunRoot ('logs/'+$phase+'_'+$w+'.log')
  $arguments=@('-wait');if(-not $UseJvm){$arguments+='-nojvm'}
  if($EntryMode -eq 'guarded_r'){$arguments+=@('-nodesktop','-nosplash','-r',('"'+$batch+'"'))}
  else{$arguments+=@('-batch',('"'+$batch+'"'))}
  $arguments+=@('-logfile',('"'+$log+'"'))
  if($workerPref){$proc=Start-Process -FilePath $MatlabExe -ArgumentList $arguments -WorkingDirectory $RunRoot -Environment @{MATLAB_PREFDIR=$workerPref} -WindowStyle Hidden -PassThru}
  else{$proc=Start-Process -FilePath $MatlabExe -ArgumentList $arguments -WorkingDirectory $RunRoot -WindowStyle Hidden -PassThru}
  $row=@{phase=$phase;worker=$w;pid=$proc.Id;command=$command;log=$log;start=(Get-Date).ToString('o');status='RUNNING';entry_mode=$EntryMode;isolated_preference_directory=$workerPref;preference_isolation_mode=$preferenceMode};$records.Add($row)
  $items+=@{process=$proc;row=$row;receipt=$receipt}
  Write-Output "START $phase worker=$w PID=$($proc.Id)"
 }
 Write-JsonAtomic (Join-Path $RunRoot 'evidence/pipeline_progress.json') @{status='RUNNING';phase=$phase;records=@($records.ToArray())}
 $deadline=(Get-Date).AddMinutes($TimeoutMinutes)
 while(@($items|Where-Object {-not $_.process.HasExited}).Count -gt 0){
  if((Get-Date) -gt $deadline){
   foreach($i in $items){if(-not $i.process.HasExited){$i.row.status='HARD_TIMEOUT';Stop-Process -Id $i.process.Id -Force}}
   Write-JsonAtomic (Join-Path $RunRoot 'evidence/pipeline_progress.json') @{status='HARD_TIMEOUT';phase=$phase;records=@($records.ToArray())}
   throw "Owned MATLAB workers exceeded hard timeout ($TimeoutMinutes min); partial artifacts retained"
  }
  Start-Sleep -Seconds 3
 }
 $failures=@()
 foreach($i in $items){
  $i.process.WaitForExit();$i.row.exit_code=$i.process.ExitCode;$i.row.end=(Get-Date).ToString('o')
  if($i.process.ExitCode -ne 0){$i.row.status='FAILED';$failures+="worker $($i.row.worker) exit=$($i.process.ExitCode) log=$($i.row.log)";continue}
  if(-not(Test-Path -LiteralPath $i.receipt)){$i.row.status='FAILED';$failures+="Missing worker completion receipt: $($i.receipt)";continue}
  $r=Get-Content -LiteralPath $i.receipt -Raw|ConvertFrom-Json;if(-not $r.completed){$i.row.status='FAILED';$failures+='Worker did not complete';continue};$i.row.status='DONE'
 }
 Write-JsonAtomic (Join-Path $RunRoot 'evidence/pipeline_progress.json') @{status='PHASE_DONE';phase=$phase;records=@($records.ToArray())}
 if($failures.Count -gt 0){throw "MATLAB phase $phase failed: $($failures -join '; ')"}
}
function Run-SimulationStage([string]$name){
 $parts=Get-PartitionCount ([int]$jobCounts.$name)
 for($first=1;$first -le $parts;$first+=$Workers){
  $cmds=@();foreach($w in $first..([Math]::Min($parts,$first+$Workers-1))){$cmds+="run_week4_batch('$name',$w,$parts);"}
  Invoke-MatlabBatch ($name+'_batch'+$first) $cmds
 }
 Invoke-MatlabBatch ($name+'_verify') @("g0.validate_stage('$runM','$name');")
}
function Assert-Snapshot {
 $m=Get-Content -LiteralPath (Join-Path $RunRoot 'evidence/run_manifest.json') -Raw|ConvertFrom-Json
 if($m.schema -in @('g0_run_manifest_v6','g0_run_manifest_v7') -and ($m.preference_isolation_mode -cne $preferenceMode -or [string]$m.preference_isolation_root -cne [string]$PreferenceIsolationRoot)){throw 'Resume preference-isolation policy differs from the run manifest'}
 if($m.schema -eq 'g0_run_manifest_v7' -and $m.entry_mode -cne $EntryMode){throw 'Resume entry mode differs from the run manifest'}
 if($m.schema -eq 'g0_run_manifest_v7' -and $m.java_vm_enabled -ne [bool]$UseJvm){throw 'Resume JVM mode differs from the run manifest'}
 if((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'runtime_identity.ps1') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $runtimeHelperHash){throw 'Runtime identity helper changed during execution'}
 $currentRuntime=Get-G0RuntimeIdentity -MatlabExe $MatlabExe -PythonExe $PythonExe
 if(($currentRuntime|ConvertTo-Json -Depth 8 -Compress) -cne $runtimeIdentityText){throw 'MATLAB or Python runtime changed during execution; preserve this run and create a new run'}
 if($m.input_signature -ne $inputSignature){throw 'Resume manifest mismatch: source/config/runner/roots changed; create a new run'}
 if($m.manifest_id -ne $manifestId -or $m.run_root -ne $RunRoot){throw 'Run identity mismatch; artifacts cannot be transplanted between runs'}
 foreach($f in $m.run_files){$path=Join-Path $RunRoot $f.path;if(-not(Test-Path -LiteralPath $path)){throw "Missing snapshotted file $path"};if((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $f.sha256){throw "Run snapshot mismatch: $path"}}
 $deps=Get-Content -LiteralPath (Join-Path $RunRoot 'evidence/dependency_manifest.json') -Raw|ConvertFrom-Json
 foreach($f in $deps.dependencies){if(-not(Test-Path -LiteralPath $f.path)){throw "Historical dependency missing: $($f.path)"};if((Get-FileHash -LiteralPath $f.path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $f.sha256){throw "Historical dependency changed: $($f.path)"}}
}
try {
 if(Test-Path -LiteralPath $RunRoot){
  if(-not $Resume){throw 'RunRoot exists; use -Resume with identical manifest, or a new RunRoot'}
  if(-not(Test-Path -LiteralPath (Join-Path $RunRoot 'evidence/run_manifest.json'))){throw 'Existing run has no committed preflight manifest; preserve it and use a new RunRoot'}
  Acquire-Lease
  Assert-Snapshot
 } else {
  if($Resume){throw 'Cannot resume a missing RunRoot'}
  New-Item -ItemType Directory -Path $RunRoot|Out-Null
  foreach($d in @('matlab','config','vendor','dependency')){Copy-Item -LiteralPath (Join-Path $CodeRoot $d) -Destination (Join-Path $RunRoot $d) -Recurse}
  Copy-Item -LiteralPath (Join-Path $CodeRoot 'build_week4_summary.py') -Destination (Join-Path $RunRoot 'build_week4_summary.py')
  foreach($d in @('evidence','logs','reports','results','runner_scripts')){New-Item -ItemType Directory -Path (Join-Path $RunRoot $d)|Out-Null}
  Acquire-Lease
  Invoke-MatlabBatch 'preflight' @("prepare_g0_run('$(Quote-Matlab $ProjectRoot)','$runM','$(Quote-Matlab $ReferenceRoot)');")
  $runFiles=Get-CodeFiles $RunRoot
  $manifest=@{schema='g0_run_manifest_v7';input_signature=$inputSignature;manifest_id=$manifestId;project_root=$ProjectRoot;reference_root=$ReferenceRoot;code_root=$CodeRoot;run_root=$RunRoot;source_files=$inputFiles;run_files=$runFiles;runner_sha256=$signaturePayload.runner_sha256;runtime_identity=$runtimeIdentity;runtime_helper_sha256=$runtimeHelperHash;created=(Get-Date).ToString('o');max_tasks_per_process=$MaxTasksPerProcess;workers_concurrent=$Workers;launch_mode='direct_base_command';entry_mode=$EntryMode;uses_evalin_function_wrapper=$false;java_vm_enabled=[bool]$UseJvm;hash_backend='Windows_NET_streaming_SHA256';preference_isolation_mode=$preferenceMode;preference_isolation_root=$PreferenceIsolationRoot}
  Write-JsonAtomic (Join-Path $RunRoot 'evidence/run_manifest.json') $manifest
  Assert-Snapshot
 }
 if($Stage -eq 'preflight'){Write-Output 'PREFLIGHT_ONLY_COMPLETE';return}
 $order=@('observed_baselines','checks','ablations','development','calibration','context_development','validation','window_audits','postprocess','summary','validate')
 foreach($phase in $order){
  if($Stage -ne 'all' -and $Stage -ne $phase){continue}
  Assert-Snapshot
  if($phase -in @('observed_baselines','ablations','development','calibration','context_development','validation')){
   if($phase -eq 'ablations'){Invoke-MatlabBatch 'observed_dependency' @("g0.validate_stage('$runM','observed_baselines');")}
   Run-SimulationStage $phase
  } elseif($phase -eq 'checks'){
   Invoke-MatlabBatch 'checks' @("g0.validate_stage('$runM','observed_baselines');check_week4;")
  } elseif($phase -eq 'window_audits'){
   Invoke-MatlabBatch 'window_dependencies' @("g0.validate_stage('$runM','calibration');g0.validate_stage('$runM','validation');")
   foreach($target in @('calibration','validation')){
    $parts=Get-PartitionCount ([int]$jobCounts.$target)
    for($first=1;$first -le $parts;$first+=$Workers){
     $cmds=@();foreach($w in $first..([Math]::Min($parts,$first+$Workers-1))){$cmds+="run_week4_window_audit('$target',$w,$parts);"}
     Invoke-MatlabBatch ('windows_'+$target+'_batch'+$first) $cmds
    }
   }
  } elseif($phase -eq 'postprocess'){
   if($Workers -eq 2){Invoke-MatlabBatch 'postprocess' @('extract_week4_events;','audit_week4_validation;')}
   else {Invoke-MatlabBatch 'postprocess' @('extract_week4_events;audit_week4_validation;')}
  } elseif($phase -eq 'summary'){
   & $PythonExe (Join-Path $RunRoot 'build_week4_summary.py')
   if($LASTEXITCODE -ne 0){throw 'Summary generation failed; no pipeline DONE is accepted'}
  } elseif($phase -eq 'validate'){
   Invoke-MatlabBatch 'final_validation' @("g0.validate_all('$runM');")
  }
 }
 Write-JsonAtomic (Join-Path $RunRoot 'evidence/pipeline_progress.json') @{status='REQUESTED_STAGES_DONE';requested_stage=$Stage;records=@($records.ToArray())}
 Write-Output "G0_REQUESTED_STAGES_COMPLETE $Stage $RunRoot"
} catch {
 if(Test-Path -LiteralPath (Join-Path $RunRoot 'evidence')){Write-JsonAtomic (Join-Path $RunRoot 'evidence/pipeline_failure.json') @{status='FAILED';requested_stage=$Stage;error=($_|Out-String);records=@($records.ToArray())}}
 throw
} finally {
 if($lease){$lease.Dispose()}
}
