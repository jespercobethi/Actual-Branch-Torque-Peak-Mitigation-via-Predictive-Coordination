param([string]$RunName='runtime_binding_20261106')
$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$root=Join-Path $base ('tools/test_runs/'+$RunName)
if(Test-Path -LiteralPath $root){throw 'Preserve prior runtime-binding test evidence; choose a new test directory'}
New-Item -ItemType Directory -Path $root|Out-Null
. (Join-Path $base 'tools/runtime_identity.ps1')
$python='C:/Users/xuan1/AppData/Local/Programs/Python/Python312/python.exe'
$checks=[Collections.Generic.List[object]]::new()
function Check($name,$ok){$checks.Add([ordered]@{name=$name;passed=[bool]$ok});if(-not $ok){throw "Runtime binding check failed: $name"}}
function Compact($value){return ($value|ConvertTo-Json -Depth 8 -Compress)}
function Fixture($name,$omit){
 $dir=Join-Path $root $name;New-Item -ItemType Directory -Path $dir|Out-Null
 $relative=@('bin/matlab.exe','bin/win64/MATLAB.exe','bin/win64/libxml2.dll','bin/win64/libmwxmlutils.dll','bin/win64/libmwflhttpclient_core.dll','bin/win64/addons_registry_core.dll','toolbox/optim/optim/linprog.m','toolbox/optim/optim/quadprog.m')
 foreach($rel in $relative){if($rel -eq $omit){continue};$path=Join-Path $dir $rel;New-Item -ItemType Directory -Path (Split-Path $path -Parent) -Force|Out-Null;[IO.File]::WriteAllText($path,'SYNTHETIC FILE - NEVER EXECUTE')}
 [IO.File]::WriteAllText((Join-Path $dir 'VersionInfo.xml'),'<MathWorks_version_info><version>1.0</version><release>FIXTURE</release><description>synthetic</description></MathWorks_version_info>')
 return $dir
}
$live=Get-G0RuntimeIdentity -MatlabExe 'E:/matlab/bin/matlab.exe' -PythonExe $python
Check 'Live runtime identifies the installed R2021b and eight critical files' ($live.release -eq 'R2021b' -and $live.version -eq '9.11.0.1769968' -and $live.matlab_files.Count -eq 8)
Check 'Identity survives JSON round trip without changing its signed text' ((Compact $live) -ceq (Compact ((Compact $live)|ConvertFrom-Json)))
$a=Fixture 'fixture_A' '';$b=Fixture 'fixture_B' ''
$fakePython=Join-Path $root 'synthetic_python.exe';[IO.File]::WriteAllText($fakePython,'SYNTHETIC FILE - NEVER EXECUTE')
$aExe=Join-Path $a 'bin/matlab.exe';$bExe=Join-Path $b 'bin/matlab.exe'
$before=Get-G0RuntimeIdentity -MatlabExe $aExe -PythonExe $fakePython
$relocated=Get-G0RuntimeIdentity -MatlabExe $bExe -PythonExe $fakePython
Check 'Relocation is detectable even when executable bytes match' ($before.matlab_executable_sha256 -eq $relocated.matlab_executable_sha256 -and (Compact $before) -cne (Compact $relocated))
[IO.File]::AppendAllText((Join-Path $a 'toolbox/optim/optim/linprog.m'),' TAMPERED')
$after=Get-G0RuntimeIdentity -MatlabExe $aExe -PythonExe $fakePython
Check 'Solver mutation changes runtime identity' ((Compact $before) -cne (Compact $after))
$fakeRun=Join-Path $root 'fixture_acceptance';New-Item -ItemType Directory -Path (Join-Path $fakeRun 'evidence')|Out-Null
[IO.File]::WriteAllText((Join-Path $fakeRun 'evidence/PIPELINE_DONE.json'),'{"fixture_only":true,"not_real_compute":true}')
$manifest=[ordered]@{schema='g0_run_manifest_v5';runtime_identity=$before;runtime_helper_sha256=(Get-FileHash -LiteralPath (Join-Path $base 'tools/runtime_identity.ps1')).Hash.ToLowerInvariant();input_signature='SYNTHETIC_NEVER_MATCH'}
$manifest|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $fakeRun 'evidence/run_manifest.json') -Encoding UTF8
$rejected=$false
try { & (Join-Path $base 'tools/accept_g0.ps1') -RunRoot $fakeRun } catch { $rejected=$_.Exception.Message -match 'Acceptance runtime differs' }
Check 'Real acceptance entry rejects changed solver before spawning MATLAB' $rejected
$missing=Fixture 'fixture_missing_solver' 'toolbox/optim/optim/quadprog.m';$rejected=$false
try { $null=Get-G0RuntimeIdentity -MatlabExe (Join-Path $missing 'bin/matlab.exe') -PythonExe $fakePython } catch { $rejected=$_.Exception.Message -match 'Required MATLAB runtime or solver file missing' }
Check 'Missing required solver is rejected' $rejected
$rejected=$false
try { & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $fakeRun -MatlabExe $aExe -PythonExe $fakePython -Stage preflight -Resume } catch { $rejected=$_.Exception.Message -match 'Resume manifest mismatch' }
Check 'Real resume entry rejects a different manifest before spawning MATLAB' $rejected
$manifest.schema='g0_run_manifest_v6';$manifest['preference_isolation_mode']='fresh_per_process';$manifest['preference_isolation_root']='E:/G0_Synthetic_Preference_Root'
$manifest|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $fakeRun 'evidence/run_manifest.json') -Encoding UTF8
$rejected=$false
try { & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $fakeRun -MatlabExe $aExe -PythonExe $fakePython -Stage preflight -Resume } catch { $rejected=$_.Exception.Message -match 'Resume preference-isolation policy differs' }
Check 'Real resume entry rejects a changed preference-isolation policy before spawning MATLAB' $rejected
$manifest.schema='g0_run_manifest_v7';$manifest['preference_isolation_mode']='user_default';$manifest['preference_isolation_root']='';$manifest['entry_mode']='guarded_r'
$manifest|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $fakeRun 'evidence/run_manifest.json') -Encoding UTF8
$rejected=$false
try { & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $fakeRun -MatlabExe $aExe -PythonExe $fakePython -Stage preflight -Resume } catch { $rejected=$_.Exception.Message -match 'Resume entry mode differs' }
Check 'Real resume entry rejects a changed startup entry mode before spawning MATLAB' $rejected
$manifest['entry_mode']='batch';$manifest['java_vm_enabled']=$true
$manifest|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $fakeRun 'evidence/run_manifest.json') -Encoding UTF8
$rejected=$false
try { & (Join-Path $base 'tools/run_repair_pipeline.ps1') -ProjectRoot (Split-Path $base -Parent) -RunRoot $fakeRun -MatlabExe $aExe -PythonExe $fakePython -Stage preflight -Resume } catch { $rejected=$_.Exception.Message -match 'Resume JVM mode differs' }
Check 'Real resume entry rejects a changed JVM mode before spawning MATLAB' $rejected
$parseOk=$true
foreach($name in @('runtime_identity.ps1','run_repair_pipeline.ps1','accept_g0.ps1')){
 $tokens=$null;$errors=$null;$null=[Management.Automation.Language.Parser]::ParseFile((Join-Path $base ('tools/'+$name)),[ref]$tokens,[ref]$errors)
 if($errors.Count){$parseOk=$false}
}
Check 'All three production PowerShell files parse' $parseOk
$result=[ordered]@{checks=$checks.Count;passed=@($checks|Where-Object {$_.passed}).Count;scope='Runtime provenance and rejection checks; fixtures contain no executable software and no simulated trajectories';details=$checks.ToArray()}
$result|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'runtime_binding_checks.json') -Encoding UTF8
$live|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $root 'base_runtime_identity.json') -Encoding UTF8
$result|ConvertTo-Json -Depth 8
