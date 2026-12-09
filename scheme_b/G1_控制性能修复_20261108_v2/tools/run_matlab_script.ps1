param([Parameter(Mandatory)][string]$Tag,[Parameter(Mandatory)][string]$ScriptRelative,[int]$TimeoutMinutes=30)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
if($Tag -notmatch '^[a-zA-Z0-9_]+$'){throw 'Invalid tag'}
$entry=(Resolve-Path -LiteralPath (Join-Path $root $ScriptRelative)).Path
if(-not $entry.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Entry outside G1 root'}
$receipt=Join-Path $root ('evidence/'+$Tag+'_process.json')
if(Test-Path -LiteralPath $receipt){throw 'Refuse to overwrite a process receipt'}
$prefs='E:/B_G1_'+$Tag+'_'+[guid]::NewGuid().ToString('N');New-Item -ItemType Directory -Path $prefs | Out-Null
$psi=[Diagnostics.ProcessStartInfo]::new();$psi.FileName='E:/matlab/bin/matlab.exe';$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.Arguments='-wait -batch "run('''+$entry.Replace('\','/').Replace("'","''")+''')"';$psi.Environment['MATLAB_PREFDIR']=$prefs
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$start=[DateTimeOffset]::UtcNow;$proc=[Diagnostics.Process]::new();$proc.StartInfo=$psi;if(-not $proc.Start()){throw 'MATLAB did not start'}
$stdout=$proc.StandardOutput.ReadToEndAsync();$stderr=$proc.StandardError.ReadToEndAsync();$timeout=$false
while(-not $proc.WaitForExit(1000)){
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt $TimeoutMinutes){Write-Warning 'Declared hard timeout reached';$timeout=$true;$proc.Kill($true);$proc.WaitForExit();break}
}
[IO.File]::WriteAllText((Join-Path $root ('logs/'+$Tag+'.log')),$stdout.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $root ('logs/'+$Tag+'.stderr.log')),$stderr.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timeout;preferences=$prefs;entry_sha256=(Get-FileHash -LiteralPath $entry -Algorithm SHA256).Hash.ToLowerInvariant()} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath (Join-Path $root ('logs/'+$Tag+'.log')) -Tail 26
if($proc.ExitCode -ne 0 -or $timeout){Get-Content -LiteralPath (Join-Path $root ('logs/'+$Tag+'.stderr.log')) -Tail 15;throw ('MATLAB failed with '+$proc.ExitCode)}
