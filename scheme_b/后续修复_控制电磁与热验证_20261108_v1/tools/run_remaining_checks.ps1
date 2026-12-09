$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$receipt=Join-Path $root 'evidence/remaining_checks_process.json'
if(Test-Path -LiteralPath $receipt){throw 'Refuse to replace remaining checks receipt'}
$prefs='E:/B_remaining_20261108_v1/matlab_remaining_checks_prefs'
if(Test-Path -LiteralPath $prefs){throw 'Fresh preferences required'}
New-Item -ItemType Directory -Path $prefs -Force | Out-Null
$mr=$root.Replace('\','/').Replace("'","''")
$entry=Join-Path $root 'tools/remaining_checks_entry.m'
[IO.File]::WriteAllText($entry,"addpath('$mr/protection');run_protection_checks('$mr');addpath('$mr/design');run_design_mapping_checks('$mr');addpath('$mr/benchmark');run_latency_benchmark('$mr');",[Text.UTF8Encoding]::new($false))
$psi=[Diagnostics.ProcessStartInfo]::new();$psi.FileName='E:/matlab/bin/matlab.exe';$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.Arguments='-wait -batch "run('''+$entry.Replace('\','/')+''')"';$psi.Environment['MATLAB_PREFDIR']=$prefs
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$start=[DateTimeOffset]::UtcNow;$proc=[Diagnostics.Process]::new();$proc.StartInfo=$psi
if(-not $proc.Start()){throw 'MATLAB did not start'}
$out=$proc.StandardOutput.ReadToEndAsync();$err=$proc.StandardError.ReadToEndAsync();$timedOut=$false
while(-not $proc.WaitForExit(1000)){
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 20){Write-Warning 'Declared 20 minute timeout reached';$timedOut=$true;$proc.Kill($true);$proc.WaitForExit();break}
}
[IO.File]::WriteAllText((Join-Path $root 'logs/remaining_checks.log'),$out.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $root 'logs/remaining_checks.stderr.log'),$err.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
@{actual_exit_code=$proc.ExitCode;timed_out=$timedOut;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath (Join-Path $root 'logs/remaining_checks.log') -Tail 28
if($proc.ExitCode -ne 0 -or $timedOut){throw 'Remaining checks process failed'}
