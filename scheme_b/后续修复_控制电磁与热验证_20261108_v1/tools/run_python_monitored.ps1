param([Parameter(Mandatory)][string]$ScriptRelative,[Parameter(Mandatory)][string]$Tag,[int]$TimeoutMinutes=30)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$script=(Resolve-Path -LiteralPath (Join-Path $root $ScriptRelative)).Path
if(-not $script.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Script is outside the repair root'}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json')
if(Test-Path -LiteralPath $receipt){throw 'Refuse to replace a process receipt'}
$start=[DateTimeOffset]::UtcNow
$stdout=Join-Path $root ('logs/'+$Tag+'.log');$stderr=Join-Path $root ('logs/'+$Tag+'.stderr.log')
$proc=Start-Process -FilePath (Join-Path $root '.venv/Scripts/python.exe') -ArgumentList @(('"'+$script+'"')) -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$pidValue=$proc.Id;$timedOut=$false
while(-not $proc.WaitForExit(1000)){
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt $TimeoutMinutes){
  Write-Warning 'Declared hard timeout reached; terminating only the owned Python process tree'
  $timedOut=$true;$proc.Kill($true);$proc.WaitForExit();break
 }
}
$ec=$proc.ExitCode
@{actual_exit_code=$ec;pid=$pidValue;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timedOut;source_sha256=(Get-FileHash -LiteralPath $script -Algorithm SHA256).Hash.ToLowerInvariant()} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $stdout -Tail 8
if($ec -ne 0 -or $timedOut){Get-Content -LiteralPath $stderr -Tail 8;throw ('Python experiment failed: '+$ec)}
