param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[string[]]$TaskArguments=@())
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
if($Entry -notmatch '^tools/g2_[A-Za-z0-9_]+\.py$'){throw 'Only G2 task entries are permitted'}
$work='E:\B_G2_em_20261113_v1'
$taskTemp=Join-Path $work '_temp'
New-Item -ItemType Directory -Path $taskTemp -Force|Out-Null
$env:TEMP=$taskTemp;$env:TMP=$taskTemp
$env:PYTHONPYCACHEPREFIX=Join-Path $taskTemp 'pycache'
$env:MPLCONFIGDIR=Join-Path $taskTemp 'mplconfig'
$env:XDG_CACHE_HOME=Join-Path $taskTemp 'cache'
$env:NUMBA_CACHE_DIR=Join-Path $taskTemp 'numba'
$env:ANSYSEM_ROOT242='E:\AnsysEM\v242\Win64'
# Explicit G2 repair authorization is separate from the completed G1 run.
& (Join-Path $PSScriptRoot 'run_python.ps1') -Tag $Tag -Entry $Entry -TaskArguments $TaskArguments
