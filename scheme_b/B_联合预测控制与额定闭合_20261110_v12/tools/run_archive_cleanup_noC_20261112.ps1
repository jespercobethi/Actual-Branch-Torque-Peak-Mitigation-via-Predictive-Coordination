param([Parameter(Mandatory)][ValidateSet('prepare','commit','verify')][string]$Phase)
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
# This dedicated launcher implements only the user's subsequent archive-cleanup
# instruction. It does not resume experiments or modify the paused-round state.
& (Join-Path $PSScriptRoot 'run_python.ps1') -Tag ('archive_cleanup_'+$Phase+'_20261112') -Entry 'tools/cleanup_archives_20261112.py' -TaskArguments @('--phase',$Phase)
