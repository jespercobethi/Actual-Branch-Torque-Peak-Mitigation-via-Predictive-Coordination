$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$stageTag='h22_S_static_train_native_20261120d'
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $stageTag -Entry 'g4/h22_S_static_finish_v1.py' -TaskArguments @('--train',$stageTag)
