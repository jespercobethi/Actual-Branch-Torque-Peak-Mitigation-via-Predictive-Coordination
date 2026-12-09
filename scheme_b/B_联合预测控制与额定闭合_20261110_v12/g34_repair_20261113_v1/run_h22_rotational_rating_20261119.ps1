param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$Tag)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $Tag -Entry 'g4/h22_rotational_rating_stage_v1.py' -TaskArguments @(
    '--run-tag',$Tag
)
