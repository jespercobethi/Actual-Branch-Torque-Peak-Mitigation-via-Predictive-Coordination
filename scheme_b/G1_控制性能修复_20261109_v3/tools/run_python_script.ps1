param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$ScriptRelative,[string[]]$ScriptArguments=@())
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
if($Tag -notmatch '^[a-zA-Z0-9_]+$'){throw 'Invalid tag'}
$entry=(Resolve-Path -LiteralPath (Join-Path $root $ScriptRelative)).Path
if(-not $entry.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside root'}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json')
$log=Join-Path $root ('logs/'+$Tag+'.log')
if((Test-Path -LiteralPath $receipt) -or (Test-Path -LiteralPath $log)){throw 'Refuse overwrite'}
$py='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/后续修复_控制电磁与热验证_20261108_v1/.venv/Scripts/python.exe'
$start=[DateTimeOffset]::UtcNow
& $py $entry @ScriptArguments *> $log
$code=$LASTEXITCODE
@{actual_exit_code=$code;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');python=$py;entry=$entry;arguments=$ScriptArguments;entry_sha256=(Get-FileHash -LiteralPath $entry -Algorithm SHA256).Hash.ToLowerInvariant()} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $log -Tail 30
if($code -ne 0){throw ('Python failed with '+$code)}
