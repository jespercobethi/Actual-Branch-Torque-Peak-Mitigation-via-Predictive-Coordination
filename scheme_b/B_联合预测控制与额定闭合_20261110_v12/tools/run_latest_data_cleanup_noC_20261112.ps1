param([Parameter(Mandatory)][ValidateSet('prepare','commit','verify','smoke')][string]$Phase)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$config = Get-Content -Raw -LiteralPath (Join-Path $root 'config/active_storage_no_C_20261111.json') | ConvertFrom-Json
if ($config.status -ne 'NO_PROJECT_EXPERIMENTAL_WRITES_TO_C') { throw 'Storage migration is not complete' }
$taskTemp = [IO.Path]::GetFullPath($config.temp_root)
if (-not $taskTemp.StartsWith('E:\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Temporary files must remain on E' }
New-Item -ItemType Directory -Path $taskTemp -Force | Out-Null
$env:TEMP = $taskTemp; $env:TMP = $taskTemp
$env:PYTHONPYCACHEPREFIX = Join-Path $taskTemp 'pycache'
$env:MPLCONFIGDIR = Join-Path $taskTemp 'mplconfig'
$env:XDG_CACHE_HOME = Join-Path $taskTemp 'cache'
$env:NUMBA_CACHE_DIR = Join-Path $taskTemp 'numba'
$env:B_PROJECT_WORK_ROOT = $config.future_work_root
# Only the explicitly requested data deletion and its maintenance checks are
# authorized here. The completed experimental round remains paused.
if ($Phase -ne 'smoke') {
    & (Join-Path $PSScriptRoot 'run_python.ps1') -Tag ('latest_data_cleanup_'+$Phase+'_20261112') -Entry 'tools/cleanup_old_data_20261112.py' -TaskArguments @('--phase',$Phase)
    exit
}
$support = 'E:\B_latest_direction_support_20261112_v1'
if (-not (Test-Path -LiteralPath (Join-Path $root 'reports/latest_data_cleanup_integrity_20261112.json'))) { throw 'Deletion and integrity verification must finish before smoke' }
$prefs = Join-Path $support 'matlab_preferences'
New-Item -ItemType Directory -Path $prefs -Force | Out-Null
$entry = (Resolve-Path -LiteralPath (Join-Path $root 'tools/maintenance_main_smoke_20261112_entry.m')).Path
$receipt = Join-Path $root 'evidence/latest_data_cleanup_smoke_20261112_process.json'
$log = Join-Path $support 'maintenance_matlab.log'
if ((Test-Path -LiteralPath $receipt) -or (Test-Path -LiteralPath $log)) { throw 'Refuse overwrite' }
$command = "run('"+$entry.Replace('\','/')+"');"
$begin = [DateTimeOffset]::UtcNow
$proc = Start-Process -FilePath 'E:/matlab/bin/matlab.exe' -ArgumentList @('-wait','-batch',('"'+$command+'"'),'-logfile',('"'+$log+'"')) -Environment @{MATLAB_PREFDIR=$prefs;TEMP=$taskTemp;TMP=$taskTemp} -WorkingDirectory $root -WindowStyle Hidden -PassThru
$timeout = $false
while (-not $proc.HasExited) {
    if (([DateTimeOffset]::UtcNow-$begin).TotalMinutes -gt 10) { $timeout=$true; $proc.Kill($true); break }
    Start-Sleep -Milliseconds 500
    $proc.Refresh()
}
$proc.WaitForExit()
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$begin.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$entry;entry_sha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant();preferences=$prefs;temporary_directory=$taskTemp;timed_out=$timeout;new_independent_experiments=0;purpose='Post-deletion reproduction of three existing stable production cases';C_project_writes=$false} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding utf8
Get-Content -LiteralPath $log -Tail 10
if ($timeout -or $proc.ExitCode -ne 0) { throw ('Maintenance MATLAB smoke failed '+$proc.ExitCode) }
