param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[string[]]$TaskArguments=@())
$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$taskTarget=(Resolve-Path -LiteralPath (Join-Path $taskRoot $Entry)).Path
if(-not $taskTarget.StartsWith($taskRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry escaped G34'}
if($Tag -notmatch '^[A-Za-z0-9_]+$'){throw 'Invalid tag'}
$taskProject=Split-Path $taskRoot -Parent
$taskBase=Split-Path $taskProject -Parent
$taskVenvDirs=@(Get-ChildItem -LiteralPath $taskBase -Directory -Filter '*20261108_v1')
if($taskVenvDirs.Count -ne 1){throw ('Expected unique 20261108_v1 venv parent, found '+$taskVenvDirs.Count)}
$taskPython=Join-Path $taskVenvDirs[0].FullName '.venv\Scripts\python.exe'
if(-not (Test-Path -LiteralPath $taskPython -PathType Leaf)){throw ('Missing task python: '+$taskPython)}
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
$env:PYTHONUNBUFFERED='1'
$env:PYTHONIOENCODING='utf-8'
$env:ANSYSEM_ROOT242='E:\AnsysEM\v242\Win64'
$taskStart=[DateTimeOffset]::UtcNow
$launcher="import subprocess, sys; log, py, target, *args = sys.argv[1:]; f = open(log, 'wb'); p = subprocess.run([py, '-B', '-X', 'utf8', target, *args], stdout=f, stderr=subprocess.STDOUT); f.close(); sys.exit(p.returncode)"
& $taskPython -B -X utf8 -c $launcher $taskLog $taskPython $taskTarget @TaskArguments
$taskCode=$LASTEXITCODE
$receiptJson=(@{actual_exit_code=$taskCode;start_utc=$taskStart.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$taskTarget;entry_sha256=(Get-FileHash -LiteralPath $taskTarget).Hash.ToLowerInvariant();arguments=$TaskArguments}|ConvertTo-Json -Depth 6)
[IO.File]::WriteAllText($taskReceipt,$receiptJson,[Text.UTF8Encoding]::new($false))
Get-Content -LiteralPath $taskLog -Encoding UTF8 -Tail 10
if($taskCode -ne 0){throw ('G34 process failed '+$taskCode)}
