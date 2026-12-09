param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[string[]]$TaskArguments=@())
$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$taskTarget=(Resolve-Path -LiteralPath (Join-Path $taskRoot $Entry)).Path
if(-not $taskTarget.StartsWith($taskRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry escaped G34'}
if($Tag -notmatch '^[A-Za-z0-9_]+$'){throw 'Invalid tag'}
$taskProject=Split-Path $taskRoot -Parent
$taskOut=Join-Path $taskProject 'evidence/g34_repair_20261113_v1'
$taskLogs=Join-Path $taskProject 'logs'
$taskReceipt=Join-Path $taskOut ($Tag+'_process.json')
$taskLog=Join-Path $taskLogs ($Tag+'.log')
if((Test-Path -LiteralPath $taskReceipt) -or (Test-Path -LiteralPath $taskLog)){throw 'Refuse overwrite'}
$taskTemp='E:\B_G34_20261113_v1\_temp'
$env:TEMP=$taskTemp;$env:TMP=$taskTemp
$env:PYTHONPYCACHEPREFIX=Join-Path $taskTemp 'pycache'
$env:MPLCONFIGDIR=Join-Path $taskTemp 'mplconfig'
$env:XDG_CACHE_HOME=Join-Path $taskTemp 'cache'
$env:NUMBA_CACHE_DIR=Join-Path $taskTemp 'numba'
$env:ANSYSEM_ROOT242='E:\AnsysEM\v242\Win64'
$taskPython='D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\后续修复_控制电磁与热验证_20261108_v1\.venv\Scripts\python.exe'
$taskStart=[DateTimeOffset]::UtcNow
& $taskPython -B -X utf8 $taskTarget @TaskArguments *> $taskLog
$taskCode=$LASTEXITCODE
@{actual_exit_code=$taskCode;start_utc=$taskStart.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$taskTarget;entry_sha256=(Get-FileHash -LiteralPath $taskTarget).Hash.ToLowerInvariant();arguments=$TaskArguments}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $taskReceipt -Encoding utf8
Get-Content -LiteralPath $taskLog -Tail 10
if($taskCode -ne 0){throw ('G34 process failed '+$taskCode)}
