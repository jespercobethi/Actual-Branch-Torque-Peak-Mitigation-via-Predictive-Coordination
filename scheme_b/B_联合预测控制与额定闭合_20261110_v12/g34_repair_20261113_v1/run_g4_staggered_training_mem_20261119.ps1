param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$RunTag,
      [ValidateRange(1,149)][int]$MaxNew=149)
$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$taskEvidence='E:\B_G34_20261113_v1\g4\evidence_v3'
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $RunTag -Entry 'g4/g4_staggered_train_resume_mem_v3.py' -TaskArguments @(
    '--view', "$taskEvidence\native_staggered_memory_recovery_view_20261119q.json",
    '--qualify', "$taskEvidence\native_static_m7_time300_result_20261118y.json",
    '--budget', "$taskEvidence\native_staggered_pilot_budget_20261118aa.json",
    '--tag', $RunTag,
    '--max-new', [string]$MaxNew
)
