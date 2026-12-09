param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = 'Stop'
$sourceRoot = $PSScriptRoot
$targetRoot = [System.IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $targetRoot) { throw 'Destination must not already exist. Existing evidence will not be overwritten.' }
New-Item -ItemType Directory -Path $targetRoot | Out-Null
foreach ($name in @('matlab','config','vendor','dependency')) {
    Copy-Item -LiteralPath (Join-Path $sourceRoot $name) -Destination (Join-Path $targetRoot $name) -Recurse
}
foreach ($name in @('results','logs','evidence','reports')) { New-Item -ItemType Directory -Path (Join-Path $targetRoot $name) | Out-Null }
$matlabPath = $targetRoot.Replace('\','/').Replace("'","''")
$expression = "addpath('$matlabPath/matlab'); check_week3_reproduction; run_week3_batch('main',1,1); run_sensitivity_repair; run_margin_audit('validation_fresh'); audit_fresh_trajectories;"
& 'E:/matlab/bin/matlab.exe' -batch $expression -logfile (Join-Path $targetRoot 'logs/replay.log')
Write-Output 'Inspect DONE/FAILED receipts and replay.log. MATLAB may retain the pre-existing Settings exit warning.'
