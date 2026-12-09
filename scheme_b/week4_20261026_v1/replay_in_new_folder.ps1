param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference='Stop'
$targetRoot=[System.IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $targetRoot) { throw 'Destination must not exist. Existing evidence is preserved.' }
New-Item -ItemType Directory -Path $targetRoot | Out-Null
foreach ($name in @('matlab','config','vendor','dependency')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $targetRoot $name) -Recurse
}
foreach ($name in @('results','logs','reports','evidence')) { New-Item -ItemType Directory -Path (Join-Path $targetRoot $name) | Out-Null }
$mp=$targetRoot.Replace('\','/').Replace("'","''")
$code="addpath('$mp/matlab'); run_week4_batch('observed_baselines',1,1); check_week4; run_week4_batch('ablations',1,1); run_week4_batch('development',1,1); run_week4_batch('calibration',1,1); run_week4_batch('context_development',1,1); run_week4_batch('validation',1,1); extract_week4_events; run_week4_window_audit('calibration'); run_week4_window_audit('validation'); audit_week4_validation;"
& 'E:/matlab/bin/matlab.exe' -batch $code -logfile (Join-Path $targetRoot 'logs/replay.log')
Write-Output 'Review receipts and checks. The existing MATLAB Settings exit warning may remain.'
