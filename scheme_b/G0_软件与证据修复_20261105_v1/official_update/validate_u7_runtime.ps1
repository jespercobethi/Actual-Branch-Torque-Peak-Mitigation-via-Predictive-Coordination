param([string]$OutputName='u7_runtime_validation')
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$output=Join-Path $PSScriptRoot $OutputName
if(Test-Path -LiteralPath $output){throw 'Preserve the existing runtime validation; choose another OutputName'}
$installation=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'mpm_install_status.json') -Raw|ConvertFrom-Json
if($installation.status -ne 'INSTALLED_RUNTIME_VALIDATION_PENDING'){throw 'Official installation is not complete; runtime validation cannot begin'}
$matlab=Join-Path $installation.destination 'bin/matlab.exe'
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
. (Join-Path $base 'tools/runtime_identity.ps1')
$identity=Get-G0RuntimeIdentity -MatlabExe $matlab -PythonExe $python
if($identity.release -ne 'R2021b' -or $identity.description -notmatch 'Update 7'){throw 'Requested Update 7 is not installed'}
New-Item -ItemType Directory -Path $output|Out-Null
$identity|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $output 'runtime_identity.json') -Encoding UTF8
function MPath($s){$s.Replace('\','/').Replace("'","''")}
$outM=MPath $output;$workM=MPath (Join-Path $base 'work/matlab');$testsM=MPath (Join-Path $base 'tests');$rootM=MPath $identity.matlab_root
$prefix="g0_settings=settings;assert(~usejava('jvm'));assert(strcmpi(strrep(matlabroot,'\','/'),'$rootM'));assert(strcmp(strtok(version),'$($identity.version)'));"
$command=$prefix+"addpath('$workM');bweek4.setup();addpath('$testsM');assert(license('test','Optimization_Toolbox'),'g0:license','Optimization Toolbox license unavailable');assert(startsWith(strrep(which('linprog'),'\','/'),'$rootM/'),'g0:runtime','Solver resolves outside new runtime');test_g0_core('$outM');op=optimoptions('linprog','Display','none');[xx,ff,ef]=linprog([-1;-1],[1 1],2,[],[],[0;0],[1;1],op);assert(ef>0&&max(abs(xx-[1;1]))<1e-8);opq=optimoptions('quadprog','Display','none');[xq,fq,eq]=quadprog(eye(2),[-1;-1],[],[],[],[],[0;0],[],[],opq);assert(eq>0&&max(abs(xq-[1;1]))<1e-6);bweek2.write_json('$outM/environment_probe.json',struct('matlab_version',version,'matlab_root',matlabroot,'optimization_license',license('test','Optimization_Toolbox'),'linprog',which('linprog'),'quadprog',which('quadprog'),'lp_passed',true,'qp_passed',true,'jvm_enabled',usejava('jvm')));"
$records=@()
foreach($item in @(@{name='smoke';command=$command;expected_exit=0},@{name='intentional_error';command=($prefix+"error('g0:intentional','Expected failure verifies nonzero propagation');");expected_exit=1})){
 $log=Join-Path $output ($item.name+'.log')
 [IO.File]::WriteAllText((Join-Path $output ($item.name+'.m')),$item.command,[Text.UTF8Encoding]::new($false))
 $process=Start-Process -FilePath $matlab -ArgumentList @('-wait','-nojvm','-batch',('"'+$item.command+'"'),'-logfile',('"'+$log+'"')) -WindowStyle Hidden -PassThru -WorkingDirectory $output
 $timeout=$false
 if(-not $process.WaitForExit(900000)){$timeout=$true;Stop-Process -Id $process.Id -Force;$process.WaitForExit()}
 $records+=@{name=$item.name;pid=$process.Id;exit_code=$process.ExitCode;expected_exit_code=$item.expected_exit;timeout=$timeout;log=$log;finished_utc=[DateTime]::UtcNow.ToString('o')}
 $records|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $output 'process_receipts.json') -Encoding UTF8
 if($timeout -or $process.ExitCode -ne $item.expected_exit){throw "Updated runtime $($item.name) failed: exit=$($process.ExitCode); preserve $log"}
}
$core=Get-Content -LiteralPath (Join-Path $output 'core_unit_checks.json') -Raw|ConvertFrom-Json
$probe=Get-Content -LiteralPath (Join-Path $output 'environment_probe.json') -Raw|ConvertFrom-Json
if($core.checks -ne 13 -or $core.passed -ne 13 -or -not $probe.lp_passed -or -not $probe.qp_passed){throw 'Updated runtime core or solver probe incomplete'}
@{status='U7_RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING';core_checks=13;core_passed=13;actual_version=$probe.matlab_version;actual_root=$probe.matlab_root;optimization_license=$probe.optimization_license;expected_error_exit=1;full_G0_pass=$false;processes=$records}|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $output 'runtime_validation.json') -Encoding UTF8
@{directory=$output;runtime_validation_sha256=(Get-FileHash -LiteralPath (Join-Path $output 'runtime_validation.json')).Hash.ToLowerInvariant();core_unit_checks_sha256=(Get-FileHash -LiteralPath (Join-Path $output 'core_unit_checks.json')).Hash.ToLowerInvariant();full_G0_pass=$false}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $PSScriptRoot 'current_runtime_validation.json') -Encoding UTF8
Write-Output 'U7_RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING'
