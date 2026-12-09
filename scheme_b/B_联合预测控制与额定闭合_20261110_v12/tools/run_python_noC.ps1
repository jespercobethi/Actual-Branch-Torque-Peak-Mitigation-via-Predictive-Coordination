param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[string[]]$TaskArguments=@())
$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$config=Get-Content -Raw -LiteralPath (Join-Path $root 'config/active_storage_no_C_20261111.json')|ConvertFrom-Json
if($config.status -ne 'NO_PROJECT_EXPERIMENTAL_WRITES_TO_C'){throw 'Storage migration is not complete'}
$taskTemp=[IO.Path]::GetFullPath($config.temp_root);if(-not $taskTemp.StartsWith('E:\',[StringComparison]::OrdinalIgnoreCase)){throw 'Research temporary files must remain on E'}
New-Item -ItemType Directory -Path $taskTemp -Force|Out-Null
$env:TEMP=$taskTemp;$env:TMP=$taskTemp;$env:PYTHONPYCACHEPREFIX=Join-Path $taskTemp 'pycache';$env:MPLCONFIGDIR=Join-Path $taskTemp 'mplconfig';$env:XDG_CACHE_HOME=Join-Path $taskTemp 'cache';$env:NUMBA_CACHE_DIR=Join-Path $taskTemp 'numba';$env:B_PROJECT_WORK_ROOT=$config.future_work_root
$target=(Resolve-Path -LiteralPath (Join-Path $root $Entry)).Path
if(-not $target.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside project'}
$pauseFile=Join-Path $root 'config/experiment_pause_20261111.json'
if(Test-Path -LiteralPath $pauseFile){$pause=Get-Content -Raw -LiteralPath $pauseFile|ConvertFrom-Json;if($pause.status -in @('USER_PAUSED','ROUND_COMPLETE') -and $Entry -notmatch '^tools/(inventory_|report_storage_|audit_storage_)'){throw 'No additional experiment is authorized after the paused or completed round; only storage inventory/reporting may run'}}
$code=Get-Content -Raw -LiteralPath $target
if($code -match "C:/Users/xuan1/Documents/B_" -and $Entry -notmatch 'verify|audit|restore|migration|relocation|storage'){throw 'Historical C-workspace writer is not an active entry; create an E-only version'}
& (Join-Path $PSScriptRoot 'run_python.ps1') -Tag $Tag -Entry $Entry -TaskArguments $TaskArguments
