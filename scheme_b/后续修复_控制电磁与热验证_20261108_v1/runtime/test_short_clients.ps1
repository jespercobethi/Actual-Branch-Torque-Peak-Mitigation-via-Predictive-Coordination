$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$spool='E:/B_remaining_20261108_v1/broker_test'
if(Test-Path -LiteralPath $spool){throw 'Refuse to overwrite broker spool'}
foreach($d in @('','/inbox','/outbox','/prefs')){New-Item -ItemType Directory -Path ($spool+$d) -Force | Out-Null}
$hashes=@{}
foreach($f in @('runtime/broker_loop.m','runtime/client.py','runtime/test_short_clients.ps1')){$hashes[$f]=(Get-FileHash -LiteralPath (Join-Path $root $f) -Algorithm SHA256).Hash.ToLowerInvariant()}
$contractPath=Join-Path $root 'evidence/short_client_source_contract.json'
$hashes | ConvertTo-Json | Set-Content -LiteralPath $contractPath -Encoding UTF8
$contract=(Get-FileHash -LiteralPath $contractPath -Algorithm SHA256).Hash.ToLowerInvariant()
$mroot=$root.Replace('\','/').Replace("'","''")
$entry=Join-Path $spool 'entry.m'
[IO.File]::WriteAllText($entry,"addpath('$mroot/runtime');broker_loop('$mroot','$spool','$contract');",[Text.UTF8Encoding]::new($false))
$psi=[Diagnostics.ProcessStartInfo]::new();$psi.FileName='E:/matlab/bin/matlab.exe';$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.Arguments='-wait -batch "run('''+$entry+''')"';$psi.Environment['MATLAB_PREFDIR']=($spool+'/prefs')
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$worker=[Diagnostics.Process]::new();$worker.StartInfo=$psi
$start=[DateTimeOffset]::UtcNow
if(-not $worker.Start()){throw 'Worker did not start'}
$out=$worker.StandardOutput.ReadToEndAsync();$err=$worker.StandardError.ReadToEndAsync()
$ready=Join-Path $spool 'worker_ready.json'
while(-not(Test-Path -LiteralPath $ready)){
 if($worker.HasExited){throw 'Worker died before READY'}
 if(([DateTimeOffset]::UtcNow-$start).TotalSeconds -gt 120){throw 'No READY within 120 seconds'}
 Start-Sleep -Milliseconds 200
}
$clients=@()
foreach($cmd in @('probe','simulate_smoke','logical_error','shutdown')){
 $clientStart=[DateTimeOffset]::UtcNow
 $output=& (Join-Path $root '.venv/Scripts/python.exe') (Join-Path $root 'runtime/client.py') $spool $cmd
 $clientEc=$LASTEXITCODE
 $clients+=@{command=$cmd;actual_exit_code=$clientEc;response=($output | ConvertFrom-Json);duration_s=([DateTimeOffset]::UtcNow-$clientStart).TotalSeconds}
}
if(-not $worker.WaitForExit(120000)){throw 'Worker did not exit naturally within 120 seconds'}
[IO.File]::WriteAllText((Join-Path $root 'logs/short_client_worker.log'),$out.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $root 'logs/short_client_worker.stderr.log'),$err.GetAwaiter().GetResult(),[Text.UTF8Encoding]::new($false))
$result=@{clients=$clients;worker_actual_exit_code=$worker.ExitCode;legacy_per_trajectory_MATLAB_native_route_fixed=$false;scope='Short CLI clients and one persistent original MATLAB worker; probe, full-state smoke trajectory, error propagation, natural shutdown';contract=$contract}
$codes=@($clients | ForEach-Object {$_.actual_exit_code})
$samePid=@($clients | ForEach-Object {$_.response.worker_pid} | Select-Object -Unique).Count -eq 1
$result['status']=if(($codes -join ',') -eq '0,0,1,0' -and $worker.ExitCode -eq 0 -and $samePid){'PASS_DECLARED_SHORT_CLIENT_BRIDGE'}else{'FAIL'}
$result | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $root 'evidence/short_client_test_receipt.json') -Encoding UTF8
if($result.status -ne 'PASS_DECLARED_SHORT_CLIENT_BRIDGE'){throw 'Short-client bridge failed'}
Write-Output ($result | ConvertTo-Json -Depth 12)
