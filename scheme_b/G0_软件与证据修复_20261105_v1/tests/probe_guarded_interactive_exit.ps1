$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$root=Join-Path $base 'tests/guarded_interactive_exit_20261107'
$prefRoot='E:/G0_Guarded_Interactive_Probe_20261107'
if((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $prefRoot)){throw 'Preserve prior guarded-exit probe evidence'}
& (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $root -MatlabExe 'E:/matlab/bin/matlab.exe' -PythonExe 'C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe' -Stage preflight -Workers 1 -MaxTasksPerProcess 1 -PreferenceIsolationRoot $prefRoot
$contract=@{scope='Launch/exit diagnostic only, not G0 acceptance';launch_options=@('-wait','-nojvm','-nodesktop','-nosplash','-r');exit_route='Explicit quit(code,force), with try/catch forwarding every MATLAB exception to exit 1';scientific_parameters_changed=$false;first_retested_task='development_D001__govern_full';preference_mode='fresh_per_process';native_nonzero_exit_not_overridden=$true}
$contract|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'evidence/guarded_exit_contract.json') -Encoding UTF8
$rootM=$root.Replace('\','/').Replace("'","''")
$records=@()
function Invoke-Probe($name,$body,$expected){
 $prefs=Join-Path $prefRoot $name;New-Item -ItemType Directory -Path $prefs|Out-Null
 $p=$prefs.Replace('\','/').Replace("'","''")
 $command="g0_settings=settings;try;assert(strcmpi(strrep(matlabroot,'\','/'),'E:/matlab'));assert(strcmpi(strrep(prefdir,'\','/'),'$p'));addpath('$rootM/matlab');bweek4.setup();fprintf('FINISH_FUNCTION=%s\n',which('finish'));$body;catch g0_exception;disp(getReport(g0_exception,'extended','hyperlinks','off'));quit(1,'force');end;quit(0,'force');"
 $log=Join-Path $root ('logs/'+$name+'.log')
 [IO.File]::WriteAllText((Join-Path $root ('runner_scripts/'+$name+'.m')),$command,[Text.UTF8Encoding]::new($false))
 $process=Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-nojvm','-nodesktop','-nosplash','-r',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs} -WorkingDirectory $root -WindowStyle Hidden -PassThru
 Write-Output "GUARDED_EXIT_PROBE $name PID=$($process.Id)"
 $timeout=$false;$deadline=(Get-Date).AddMinutes(10)
 while(-not $process.HasExited){if((Get-Date) -gt $deadline){$timeout=$true;Stop-Process -Id $process.Id -Force;break};Start-Sleep -Seconds 2}
 $process.WaitForExit()
 $script:records+=@{name=$name;pid=$process.Id;exit_code=$process.ExitCode;expected_exit=$expected;timeout=$timeout;log=$log;preference_directory=$prefs;finished_utc=[DateTime]::UtcNow.ToString('o')}
 $script:records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $root 'evidence/guarded_exit_processes.json') -Encoding UTF8
 if($timeout -or $process.ExitCode -ne $expected){throw "Guarded interactive probe failed $name exit=$($process.ExitCode)"}
 if($expected -eq 1 -and (Get-Content -LiteralPath $log -Raw) -notmatch 'GUARDED_EXIT_EXPECTED_ERROR'){throw 'Expected-error process did not report the intended exception'}
}
try {
 Invoke-Probe 'intentional_error' "error('g0:intentional','GUARDED_EXIT_EXPECTED_ERROR');" 1
 foreach($task in @(2,1,3,4,5,6,7,8)){
  $receipt=(Join-Path $root ('logs/task_'+$task+'_COMPLETE.json')).Replace('\','/').Replace("'","''")
  $body="run_week4_batch('development',$task,24);assert(isempty(dir('$rootM/results/development/*_FAILED.json')));g0.write_json('$receipt',struct('actual_root',matlabroot,'actual_version',version,'actual_prefdir',prefdir,'launch_mode','guarded_r'));"
  Invoke-Probe ('task_'+$task) $body 0
 }
 $done=@(Get-ChildItem -LiteralPath (Join-Path $root 'results/development') -File -Filter '*_DONE.json').Count
 if($done -ne 8){throw 'Guarded exit probe does not contain eight completed trajectories'}
 @{status='GUARDED_INTERACTIVE_8_TASK_PROBE_PASS_FULL_G0_PENDING';trajectories=8;intentional_error_exit=1;native_failed_processes=0;full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'evidence/guarded_exit_result.json') -Encoding UTF8
} catch {
 @{status='FAILED';error=($_|Out-String);full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'evidence/guarded_exit_result.json') -Encoding UTF8
 throw
}
