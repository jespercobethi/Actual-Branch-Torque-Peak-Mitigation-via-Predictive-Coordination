param(
    [string]$OutputRoot = "",
    [switch]$DryRun,
    [int]$TimeoutMinutes = 30
)
$ErrorActionPreference = 'Stop'
$sourceRoot = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $OutputRoot = Join-Path $sourceRoot ("reproductions\replay_" + $stamp)
}
$replayRoot = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $replayRoot) { throw "Choose a new output directory: $replayRoot" }
New-Item -ItemType Directory -Path $replayRoot | Out-Null
foreach ($name in @('matlab','vendor','config')) {
    Copy-Item -LiteralPath (Join-Path $sourceRoot $name) -Destination $replayRoot -Recurse
}
foreach ($name in @('results','logs','evidence','reports')) {
    New-Item -ItemType Directory -Path (Join-Path $replayRoot $name) | Out-Null
}
$matlabBin = 'E:\matlab\bin\matlab.exe'
$matlabPath = ($replayRoot.Replace('\','/')).Replace("'","''")
$matlabCommand = "addpath('$matlabPath/matlab'); week2_environment; run_unit_checks('unit_attempt01'); run_prediction_diagnostics; run_closed_loop('closed_loop_v1',40); postprocess_week2; audit_feasible_excess; run_parameter_contract_checks;"
$logPath = Join-Path $replayRoot 'logs\reproduction.log'
$plan = [ordered]@{
    replay_root = $replayRoot
    matlab = $matlabBin
    command = $matlabCommand
    log = $logPath
    external_inputs = 'Original frozen confirmation_jobs.mat and six raw source trajectories remain required at paths in protocol.json.'
    maxwell_probe = 'Not rerun automatically; previous interface failure remains a separate diagnostic.'
    timeout_minutes = $TimeoutMinutes
    dry_run = [bool]$DryRun
}
$plan | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $replayRoot 'evidence\reproduction_plan.json') -Encoding UTF8
if ($DryRun) {
    Write-Output ("DRY_RUN_READY " + $replayRoot)
    exit 0
}
$runArgs = @('-batch', ('"' + $matlabCommand + '"'), '-logfile', ('"' + $logPath + '"'))
$runProcess = Start-Process -FilePath $matlabBin -ArgumentList $runArgs -WindowStyle Hidden -PassThru
$finished = $runProcess.WaitForExit($TimeoutMinutes * 60 * 1000)
if (-not $finished) {
    Stop-Process -Id $runProcess.Id -Force
    'TIMEOUT: owned MATLAB process stopped; all partial outputs retained.' |
        Set-Content -LiteralPath (Join-Path $replayRoot 'evidence\TIMEOUT.txt') -Encoding UTF8
    throw "Reproduction exceeded timeout. Partial results retained in $replayRoot"
}
$runProcess.Refresh()
if ($runProcess.ExitCode -ne 0) {
    throw "MATLAB returned $($runProcess.ExitCode). Read $logPath; partial outputs retained."
}
$summaryFile = Join-Path $replayRoot 'results\closed_loop_v1\batch_summary.json'
if (-not (Test-Path -LiteralPath $summaryFile)) { throw 'Missing completion report.' }
$summary = Get-Content -LiteralPath $summaryFile -Raw | ConvertFrom-Json
if ($summary.done_tasks -ne 40 -or $summary.failed_tasks -ne 0) {
    throw "Reproduction incomplete; inspect per-task DONE/FAILED receipts in $replayRoot"
}
Write-Output ("REPRODUCTION_COMPLETE " + $replayRoot)

