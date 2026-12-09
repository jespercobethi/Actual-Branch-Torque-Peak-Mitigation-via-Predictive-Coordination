param([ValidateSet('tests','development')][string]$Mode='tests')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$tag=if($Mode -eq 'tests'){'allocator_tests'}else{'development_extended'}
$receipt=Join-Path $root ('evidence/'+$tag+'_process.json')
if(Test-Path -LiteralPath $receipt){throw 'Refuse to replace process receipt'}
$script=Join-Path $root ('tools/'+$tag+'_entry.m')
$rootMatlab=$root.Replace('\','/').Replace("'","''")
$body="addpath('$rootMatlab/src');setup_repair();addpath('$rootMatlab/tests');"
if($Mode -eq 'tests'){$body+='test_allocator();'}else{$body+='run_development_extended();'}
[IO.File]::WriteAllText($script,$body,[Text.UTF8Encoding]::new($false))
$prefs='E:/B_remaining_20261108_v1/matlab_prefs_'+$tag
if(Test-Path -LiteralPath $prefs){throw 'Preference path already exists'}
New-Item -ItemType Directory -Path $prefs -Force | Out-Null
$stdout=Join-Path $root ('logs/'+$tag+'.log');$stderr=Join-Path $root ('logs/'+$tag+'.stderr.log')
$entry=$script.Replace('\','/').Replace("'","''")
$psi=[Diagnostics.ProcessStartInfo]::new()
$psi.FileName='E:/matlab/bin/matlab.exe';$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.Arguments='-wait -batch "run('''+$entry+''')"'
$psi.Environment['MATLAB_PREFDIR']=$prefs
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$start=[DateTimeOffset]::UtcNow
$proc=[Diagnostics.Process]::new();$proc.StartInfo=$psi
if(-not $proc.Start()){throw 'MATLAB did not start'}
$outTask=$proc.StandardOutput.ReadToEndAsync();$errTask=$proc.StandardError.ReadToEndAsync()
$timedOut=$false
while(-not $proc.WaitForExit(1000)){
 if(([DateTimeOffset]::UtcNow-$start).TotalMinutes -gt 60){$timedOut=$true;Write-Warning 'Declared 60 minute hard timeout reached';$proc.Kill($true);$proc.WaitForExit();break}
}
[IO.File]::WriteAllText($stdout,$outTask.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($stderr,$errTask.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
$ec=$proc.ExitCode
@{mode=$Mode;pid=$proc.Id;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');actual_exit_code=$ec;timed_out=$timedOut;matlab_root='E:/matlab';preference_path=$prefs;entry_sha256=(Get-FileHash -LiteralPath $script -Algorithm SHA256).Hash.ToLowerInvariant()} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Get-Content -LiteralPath $stdout -Tail 16
if($ec -ne 0 -or $timedOut){throw "MATLAB run failed: $ec"}
Write-Output ('ACTUAL_PROCESS_EXIT_0 '+$tag)
