$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$root=Join-Path $base 'tests/isolated_preferences_probe_20261106'
$prefRoot='E:/G0_MATLAB_Preferences_Probe_20261106'
$matlab='E:/matlab/bin/matlab.exe'
if((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $prefRoot)){throw 'Preserve existing preference-isolation evidence'}
New-Item -ItemType Directory -Path $prefRoot|Out-Null
$userPrefs=Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'MathWorks/MATLAB/R2021b'
function Pref-Snapshot($folder){
 $items=@();if(Test-Path -LiteralPath $folder){$items=@(Get-ChildItem -LiteralPath $folder -File -Recurse|Sort-Object FullName|ForEach-Object {[ordered]@{path=$_.FullName.Substring($folder.Length+1);sha256=(Get-FileHash -LiteralPath $_.FullName).Hash;bytes=$_.Length}})}
 return ($items|ConvertTo-Json -Depth 6 -Compress)
}
$before=Pref-Snapshot $userPrefs
$oldProcessPref=[Environment]::GetEnvironmentVariable('MATLAB_PREFDIR','Process')
$preflightPrefs=Join-Path $prefRoot 'preflight';New-Item -ItemType Directory -Path $preflightPrefs|Out-Null
try {
 [Environment]::SetEnvironmentVariable('MATLAB_PREFDIR',$preflightPrefs,'Process')
 & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $root -MatlabExe $matlab -PythonExe 'C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe' -Stage preflight -Workers 1 -MaxTasksPerProcess 1
} finally {[Environment]::SetEnvironmentVariable('MATLAB_PREFDIR',$oldProcessPref,'Process')}
[IO.File]::WriteAllText((Join-Path $root 'evidence/user_preferences_before.json'),$before,[Text.UTF8Encoding]::new($false))
@{scope='Diagnostic probe, not G0 acceptance';environment_scope='Child-process-only MATLAB_PREFDIR';preference_root=$prefRoot;user_preference_snapshot_path=$userPrefs;project_numerical_parameters_changed=$false;task_order=@(5,1,2,3,4,6,7,8);reason='Retest the exact task followed by the remaining baseline tasks after serial default-preference exit 0xC0000374'}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'evidence/preference_probe_contract.json') -Encoding UTF8
$records=@()
$rootM=$root.Replace('\','/').Replace("'","''")
try {
 foreach($task in @(5,1,2,3,4,6,7,8)){
  $prefs=Join-Path $prefRoot ('task_'+$task);New-Item -ItemType Directory -Path $prefs|Out-Null
  $prefsM=$prefs.Replace('\','/').Replace("'","''")
  $receipt=Join-Path $root ('logs/pref_task_'+$task+'_COMPLETE.json');$receiptM=$receipt.Replace('\','/').Replace("'","''")
  $command="g0_settings=settings;assert(~usejava('jvm'));assert(strcmpi(strrep(matlabroot,'\','/'),'E:/matlab'));assert(strcmpi(strrep(prefdir,'\','/'),'$prefsM'));addpath('$rootM/matlab');run_week4_batch('observed_baselines',$task,8);g0.write_json('$receiptM',struct('actual_prefdir',prefdir,'actual_root',matlabroot,'actual_version',version));"
  $log=Join-Path $root ('logs/pref_task_'+$task+'.log')
  $process=Start-Process -FilePath $matlab -ArgumentList @('-wait','-nojvm','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WindowStyle Hidden -WorkingDirectory $root -PassThru
  Write-Output "PREFERENCE_PROBE task=$task PID=$($process.Id)"
  $deadline=(Get-Date).AddMinutes(10);$timeout=$false
  while(-not $process.HasExited){if((Get-Date) -gt $deadline){$timeout=$true;Stop-Process -Id $process.Id -Force;break};Start-Sleep -Seconds 2}
  $process.WaitForExit()
  $records+=@{task=$task;pid=$process.Id;exit_code=$process.ExitCode;timeout=$timeout;preference_directory=$prefs;log=$log;receipt=$receipt;finished_utc=[DateTime]::UtcNow.ToString('o')}
  $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'evidence/preference_probe_processes.json') -Encoding UTF8
  if($timeout -or $process.ExitCode -ne 0 -or -not(Test-Path -LiteralPath $receipt)){throw "Isolated preference probe failed task=$task exit=$($process.ExitCode)"}
 }
 $after=Pref-Snapshot $userPrefs
 [IO.File]::WriteAllText((Join-Path $root 'evidence/user_preferences_after.json'),$after,[Text.UTF8Encoding]::new($false))
 if($before -cne $after){throw 'Observed user-preference snapshot changed; retain both snapshots and do not claim isolation is sufficient'}
 $done=@(Get-ChildItem -LiteralPath (Join-Path $root 'results/observed_baselines') -File -Filter '*_DONE.json').Count
 if($done -ne 8){throw 'Isolated probe does not contain eight committed baseline tasks'}
 @{status='ISOLATED_PREFERENCES_8_TASK_PROBE_PASS_FULL_G0_PENDING';actual_root='E:/matlab';trajectories=$done;all_process_exit_zero=$true;user_preferences_snapshot_unchanged=$true;full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'evidence/preference_probe_result.json') -Encoding UTF8
 Write-Output 'ISOLATED_PREFERENCES_8_TASK_PROBE_PASS_FULL_G0_PENDING'
} catch {
 @{status='FAILED';error=($_|Out-String);processes=$records;full_G0_pass=$false}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'evidence/preference_probe_result.json') -Encoding UTF8
 throw
}
