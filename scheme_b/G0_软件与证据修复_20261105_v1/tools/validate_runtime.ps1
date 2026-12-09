param([Parameter(Mandatory=$true)][string]$MatlabExe,[Parameter(Mandatory=$true)][string]$OutputRoot,[string]$PythonExe='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe',[string]$PreferenceIsolationRoot,[ValidateSet('batch','guarded_r')][string]$EntryMode='batch',[switch]$UseJvm)
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$output=[IO.Path]::GetFullPath($OutputRoot)
if(Test-Path -LiteralPath $output){throw 'Preserve existing runtime-validation evidence; choose another OutputRoot'}
. (Join-Path $PSScriptRoot 'runtime_identity.ps1')
$identity=Get-G0RuntimeIdentity -MatlabExe $MatlabExe -PythonExe $PythonExe
$preferenceMode='user_default'
if($PreferenceIsolationRoot){$PreferenceIsolationRoot=[IO.Path]::GetFullPath($PreferenceIsolationRoot);if($PreferenceIsolationRoot -match '[^\x21-\x7e]'){throw 'Use an ASCII preference root without spaces'};New-Item -ItemType Directory -Path $PreferenceIsolationRoot -Force|Out-Null;$preferenceMode='fresh_per_process'}
New-Item -ItemType Directory -Path $output|Out-Null
$identity|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $output 'runtime_identity.json') -Encoding UTF8
function MPath($s){$s.Replace('\','/').Replace("'","''")}
$outM=MPath $output;$workM=MPath (Join-Path $base 'work/matlab');$testsM=MPath (Join-Path $base 'tests');$rootM=MPath $identity.matlab_root
$expectedBatch=if($EntryMode -eq 'batch'){'true'}else{'false'}
$expectedJvm=if($UseJvm){'true'}else{'false'}
$prefix="g0_settings=settings;assert(batchStartupOptionUsed==$expectedBatch);assert(usejava('jvm')==$expectedJvm);assert(strcmpi(strrep(matlabroot,'\','/'),'$rootM'));assert(strcmp(strtok(version),'$($identity.version)'));"
$command=$prefix+"addpath('$workM');bweek4.setup();addpath('$testsM');assert(license('test','Optimization_Toolbox'),'g0:license','Optimization Toolbox license unavailable');assert(startsWith(lower(strrep(which('linprog'),'\','/')),lower('$rootM/')),'g0:runtime','Solver resolves outside requested runtime');test_g0_core('$outM');op=optimoptions('linprog','Display','none');[xx,ff,ef]=linprog([-1;-1],[1 1],2,[],[],[0;0],[1;1],op);assert(ef>0&&max(abs(xx-[1;1]))<1e-8);opq=optimoptions('quadprog','Display','none');[xq,fq,eq]=quadprog(eye(2),[-1;-1],[],[],[],[],[0;0],[],[],opq);assert(eq>0&&max(abs(xq-[1;1]))<1e-6);bweek2.write_json('$outM/environment_probe.json',struct('matlab_version',version,'matlab_root',matlabroot,'optimization_license',license('test','Optimization_Toolbox'),'linprog',which('linprog'),'quadprog',which('quadprog'),'lp_passed',true,'qp_passed',true,'jvm_enabled',usejava('jvm')));"
$records=@()
foreach($item in @(@{name='smoke';command=$command;expected_exit=0},@{name='intentional_error';command=($prefix+"error('g0:intentional','Expected failure verifies nonzero propagation');");expected_exit=1})){
 $log=Join-Path $output ($item.name+'.log')
 $workerPref='';$effectiveCommand=$item.command
 if($PreferenceIsolationRoot){
  $workerPref=Join-Path $PreferenceIsolationRoot ($item.name+'_'+[Guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $workerPref|Out-Null
  $prefAssert="assert(strcmpi(strrep(prefdir,'\','/'),'$(MPath $workerPref)'),'g0:runtime','Smoke preference directory mismatch');"
  $effectiveCommand=$effectiveCommand.Replace('g0_settings=settings;',"g0_settings=settings;${prefAssert}")
 }
 [IO.File]::WriteAllText((Join-Path $output ($item.name+'.m')),$effectiveCommand,[Text.UTF8Encoding]::new($false))
 if($EntryMode -eq 'guarded_r'){$effectiveCommand="try;$effectiveCommand;catch g0_smoke_error;disp(getReport(g0_smoke_error,'extended','hyperlinks','off'));quit(1,'force');end;quit(0,'force');"}
 [IO.File]::WriteAllText((Join-Path $output ($item.name+'.m')),$effectiveCommand,[Text.UTF8Encoding]::new($false))
 $matlabArguments=@('-wait');if(-not $UseJvm){$matlabArguments+='-nojvm'}
 if($EntryMode -eq 'guarded_r'){$matlabArguments+=@('-nodesktop','-nosplash','-r',('"'+$effectiveCommand+'"'))}else{$matlabArguments+=@('-batch',('"'+$effectiveCommand+'"'))}
 $matlabArguments+=@('-logfile',('"'+$log+'"'))
 if($workerPref){$process=Start-Process -FilePath $MatlabExe -ArgumentList $matlabArguments -Environment @{MATLAB_PREFDIR=$workerPref} -WindowStyle Hidden -PassThru -WorkingDirectory $output}
 else{$process=Start-Process -FilePath $MatlabExe -ArgumentList $matlabArguments -WindowStyle Hidden -PassThru -WorkingDirectory $output}
 $deadline=(Get-Date).AddMinutes(15);$timeout=$false
 while(-not $process.HasExited){if((Get-Date) -gt $deadline){$timeout=$true;Stop-Process -Id $process.Id -Force;break};Start-Sleep -Seconds 2}
 $process.WaitForExit()
 $records+=@{name=$item.name;pid=$process.Id;exit_code=$process.ExitCode;expected_exit_code=$item.expected_exit;timeout=$timeout;log=$log;isolated_preference_directory=$workerPref;finished_utc=[DateTime]::UtcNow.ToString('o')}
 $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $output 'process_receipts.json') -Encoding UTF8
 if($timeout -or $process.ExitCode -ne $item.expected_exit){throw "Runtime $($item.name) failed: exit=$($process.ExitCode); preserve $log"}
 if($item.name -eq 'intentional_error' -and (Get-Content -LiteralPath $log -Raw) -notmatch 'Expected failure verifies nonzero propagation'){throw 'Nonzero exit did not contain the expected intentional-error message'}
}
$core=Get-Content -LiteralPath (Join-Path $output 'core_unit_checks.json') -Raw|ConvertFrom-Json
$probe=Get-Content -LiteralPath (Join-Path $output 'environment_probe.json') -Raw|ConvertFrom-Json
if($core.checks -ne 13 -or $core.passed -ne 13 -or -not $probe.lp_passed -or -not $probe.qp_passed){throw 'Runtime core or solver probe incomplete'}
@{status='RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING';core_checks=13;core_passed=13;actual_version=$probe.matlab_version;actual_root=$probe.matlab_root;optimization_license=$probe.optimization_license;expected_error_exit=1;entry_mode=$EntryMode;jvm_enabled=$probe.jvm_enabled;preference_isolation_mode=$preferenceMode;preference_isolation_root=$PreferenceIsolationRoot;full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $output 'runtime_validation.json') -Encoding UTF8
@{directory=$output;runtime_validation_sha256=(Get-FileHash -LiteralPath (Join-Path $output 'runtime_validation.json')).Hash.ToLowerInvariant();core_unit_checks_sha256=(Get-FileHash -LiteralPath (Join-Path $output 'core_unit_checks.json')).Hash.ToLowerInvariant();full_G0_pass=$false}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $base 'official_update/current_runtime_validation.json') -Encoding UTF8
Write-Output 'RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING'
