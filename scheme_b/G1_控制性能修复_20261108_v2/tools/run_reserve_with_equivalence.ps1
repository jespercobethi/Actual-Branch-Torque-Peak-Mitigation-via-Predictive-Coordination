param([string]$Stage='pilot_round1',[string]$Protocol='protocol_round1.json',[int]$TimeoutMinutes=90)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
if($Stage -notmatch '^[a-zA-Z0-9_]+$' -or $Protocol -notmatch '^[a-zA-Z0-9_.]+\.json$'){throw 'Invalid stage/config identifier'}
$receipt=Join-Path $root ('evidence/'+$Stage+'_process.json')
if(Test-Path -LiteralPath $receipt){throw 'Refuse to replace process receipt'}
$pref='E:/B_G1_v2_'+[guid]::NewGuid().ToString('N')
New-Item -ItemType Directory -Path $pref | Out-Null
$entry=Join-Path $root ('tools/'+$Stage+'_entry.m')
$mr=$root.Replace('\','/').Replace("'","''")
[IO.File]::WriteAllText($entry,"addpath('$mr/src');setup_g1();test_fast_backend('$mr','$Protocol','blade_r010');g1fast.run_stage('$Stage','$Protocol');",[Text.UTF8Encoding]::new($false))
$psi=[Diagnostics.ProcessStartInfo]::new();$psi.FileName='E:/matlab/bin/matlab.exe';$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.Arguments='-wait -batch "run('''+$entry.Replace('\','/')+''')"';$psi.Environment['MATLAB_PREFDIR']=$pref
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$proc=[Diagnostics.Process]::new();$proc.StartInfo=$psi;$start=[DateTimeOffset]::UtcNow
if(-not $proc.Start()){throw 'MATLAB did not start'}
$stdout=$proc.StandardOutput.ReadToEndAsync();$stderr=$proc.StandardError.ReadToEndAsync();$timedOut=$false
while(-not $proc.WaitForExit(1000)){
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt $TimeoutMinutes){Write-Warning 'Declared hard timeout reached';$timedOut=$true;$proc.Kill($true);$proc.WaitForExit();break}
}
[IO.File]::WriteAllText((Join-Path $root ('logs/'+$Stage+'.log')),$stdout.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $root ('logs/'+$Stage+'.stderr.log')),$stderr.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
@{actual_exit_code=$proc.ExitCode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');timed_out=$timedOut;matlab_root='E:/matlab';preferences=$pref;entry_sha256=(Get-FileHash -LiteralPath $entry -Algorithm SHA256).Hash.ToLowerInvariant()} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath (Join-Path $root ('logs/'+$Stage+'.log')) -Tail 22
if($proc.ExitCode -ne 0 -or $timedOut){throw ('MATLAB stage failed with exit '+$proc.ExitCode)}
