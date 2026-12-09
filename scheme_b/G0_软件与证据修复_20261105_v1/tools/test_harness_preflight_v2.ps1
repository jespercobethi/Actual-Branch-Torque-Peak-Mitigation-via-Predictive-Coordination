$ErrorActionPreference='Stop'
$base=Split-Path $PSScriptRoot -Parent
$project=Split-Path $base -Parent
$test=Join-Path $PSScriptRoot 'test_runs_v2'
$snapshot=Join-Path $test 'code_snapshot'
if(Test-Path -LiteralPath $snapshot){throw 'Refuse overwrite existing test snapshot'}
New-Item -ItemType Directory -Path $snapshot -Force|Out-Null
foreach($name in @('matlab','config','vendor','dependency','build_week4_summary.py')){Copy-Item -LiteralPath (Join-Path $base ('work/'+$name)) -Destination (Join-Path $snapshot $name) -Recurse}
$pipeline=Join-Path $PSScriptRoot 'run_repair_pipeline.ps1'
$rows=[Collections.Generic.List[object]]::new()
$chinese=Join-Path $test '中文预检运行'
& $pipeline -ProjectRoot $project -RunRoot $chinese -CodeRoot $snapshot -Stage preflight
$rows.Add(@{name='Chinese_run_root_preflight';passed=(Test-Path -LiteralPath (Join-Path $chinese 'evidence/run_manifest.json'))})
$ascii='E:/B_g0_harness_test_20261106_v2'
& $pipeline -ProjectRoot $project -RunRoot $ascii -CodeRoot $snapshot -Stage preflight
$rows.Add(@{name='ASCII_run_root_preflight';passed=(Test-Path -LiteralPath (Join-Path $ascii 'evidence/run_manifest.json'))})
& $pipeline -ProjectRoot $project -RunRoot $chinese -CodeRoot $snapshot -Stage preflight -Resume
$rows.Add(@{name='Identical_manifest_resume';passed=$true})
$before=(Get-FileHash -LiteralPath (Join-Path $chinese 'config/context_calibration.json') -Algorithm SHA256).Hash
[IO.File]::AppendAllText((Join-Path $snapshot 'config/context_calibration.json'),"`n")
$caught=$false;try{& $pipeline -ProjectRoot $project -RunRoot $chinese -CodeRoot $snapshot -Stage preflight -Resume}catch{$caught=$_.Exception.Message -match 'manifest mismatch';$_.Exception.Message|Set-Content -LiteralPath (Join-Path $test 'manifest_mismatch_error.txt') -Encoding utf8}
$rows.Add(@{name='Changed_source_manifest_resume_rejected';passed=$caught})
# A valid root containing no historical regression MATs must fail before simulation.
$fake=Join-Path $test 'missing_reference/week3_20261026_v2';New-Item -ItemType Directory -Path (Join-Path $fake 'results/main') -Force|Out-Null
$run=Join-Path $test 'missing_dependency_run';$caught=$false
try{& $pipeline -ProjectRoot $project -RunRoot $run -ReferenceRoot $fake -CodeRoot $snapshot -Stage preflight}catch{$caught=$true;$_|Out-String|Set-Content -LiteralPath (Join-Path $test 'missing_dependency_error.txt') -Encoding utf8}
$matCount=@(Get-ChildItem -LiteralPath (Join-Path $run 'results') -Recurse -File -Filter '*.mat').Count
$rows.Add(@{name='Missing_history_fails_before_new_simulation';passed=($caught -and $matCount -eq 0 -and -not(Test-Path -LiteralPath (Join-Path $run 'evidence/run_manifest.json')));new_simulation_mats=$matCount})
$passed=@($rows|Where-Object {$_.passed}).Count
@{checks=$rows.Count;passed=$passed;all_passed=($passed -eq $rows.Count);details=@($rows.ToArray());ascii_test_directory=$ascii}|ConvertTo-Json -Depth 12|Set-Content -LiteralPath (Join-Path $test 'preflight_checks.json') -Encoding utf8
if($passed -ne $rows.Count){throw 'Harness preflight checks failed'}
Write-Output "HARNESS_PREFLIGHT_TESTS_PASS $passed"
