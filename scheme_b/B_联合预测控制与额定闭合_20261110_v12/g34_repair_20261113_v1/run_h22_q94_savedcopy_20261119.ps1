param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$Tag)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
$entry='g4/h22_cold_geometry_only_recovery_v1.py'
$h='E:\B_G34_20261113_v1\g4\h22_20261119_v1'
$oldTag='h22_cold_q94_rst_20261119x'
$d=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$oldReceipt=Join-Path $d ($oldTag+'_process.json')
if(!(Test-Path -LiteralPath $oldReceipt)){
    $old=Get-Content -LiteralPath (Join-Path $h ($oldTag+'_launcher.json')) -Raw -Encoding UTF8|ConvertFrom-Json
    $process=Get-Process -Id ([int]$old.pid) -ErrorAction Stop
    $dt=[math]::Abs(($process.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($old.started_local)).UtcDateTime).TotalSeconds)
    $live=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$old.pid)
    if($process.ProcessName -ne 'pwsh' -or $dt -gt 30 -or !$live.CommandLine.Contains($old.entry) -or
       !$live.CommandLine.EndsWith('-Tag '+$oldTag)){throw 'Previous scoped solver identity is not valid'}
    Write-Output "SAVED_GEOMETRY_FALLBACK_WAITING_FOR_PRIOR_SOLVER_EXIT $($old.pid)"
    if(!$process.WaitForExit(1800000)){throw 'Original pipeline has not ended; not starting another Maxwell session'}
}
$r=Get-Content -LiteralPath $oldReceipt -Raw -Encoding UTF8|ConvertFrom-Json
if($r.actual_exit_code -eq 0){Write-Output 'Existing retry passed, no further runs needed';return}
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag ($Tag+'_prepare') -Entry $entry -TaskArguments @('--prepare')
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $Tag -Entry $entry -TaskArguments @('--run-tag',$Tag)
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag ($Tag+'_report') -Entry $entry -TaskArguments @('--assemble-tag',$Tag)
