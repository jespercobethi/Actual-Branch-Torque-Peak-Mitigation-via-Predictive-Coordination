param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$Entry,[string[]]$TaskArguments=@())
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$target=(Resolve-Path -LiteralPath (Join-Path $root $Entry)).Path
if(-not $target.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside task'}
if($Tag -notmatch '^[a-zA-Z0-9_]+$'){throw 'Invalid tag'}
foreach($folder in @('logs','evidence')){New-Item -ItemType Directory -Path (Join-Path $root $folder) -Force|Out-Null}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json');$log=Join-Path $root ('logs/'+$Tag+'.log')
if((Test-Path -LiteralPath $receipt) -or (Test-Path -LiteralPath $log)){throw 'Refuse overwrite'}
$python='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/后续修复_控制电磁与热验证_20261108_v1/.venv/Scripts/python.exe'
$begin=[DateTimeOffset]::UtcNow
& $python -X utf8 $target @TaskArguments *> $log
$code=$LASTEXITCODE
@{actual_exit_code=$code;start_utc=$begin.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');entry=$target;entry_sha256=(Get-FileHash -LiteralPath $target).Hash.ToLowerInvariant();arguments=$TaskArguments}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath $receipt -Encoding utf8
Get-Content -LiteralPath $log -Tail 12
if($code -ne 0){throw ('Python failed '+$code)}
