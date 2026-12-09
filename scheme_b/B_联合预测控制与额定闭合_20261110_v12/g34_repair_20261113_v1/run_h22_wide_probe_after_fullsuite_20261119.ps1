$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
$root='E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag'
$tag='h22_fullsuite_newmodel_20261119ag'
$base=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$end=Join-Path $base ($tag+'_process.json')
$r=Get-Content -LiteralPath (Join-Path $root ('logs/'+$tag+'_launcher.json')) -Encoding UTF8 -Raw|ConvertFrom-Json
if(!(Test-Path -LiteralPath $end)){
    $p=Get-Process -Id ([int]$r.pid) -ErrorAction Stop
    $delta=[math]::Abs(($p.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($r.time_local)).UtcDateTime).TotalSeconds)
    $command=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$r.pid)
    if($p.ProcessName -ne 'pwsh' -or $delta -gt 30 -or !$command.CommandLine.Contains($r.entry) -or
       !$command.CommandLine.EndsWith('-Tag '+$tag)){throw 'Upstream H22 process identity does not match'}
    Write-Output "H22_SIGNED_PROBE_WAITING_FOR_NATIVE_HEAT $($r.pid)"
    if(!$p.WaitForExit(14400000)){throw 'Upstream native run has not ended within its local four-hour wait'}
}
$ver=Get-Content -LiteralPath $end -Encoding UTF8 -Raw|ConvertFrom-Json
if($ver.actual_exit_code -ne 0){throw 'H22 rated-point or thermal checks stopped; do not dispatch signed probes'}
$ff=Join-Path $root 'electromagnetic/h22_native_and_thermal_summary.json'
if(!(Test-Path -LiteralPath $ff)){throw 'No actual H22 thermal release for signed probe'}
$q=Get-Content -LiteralPath $ff -Raw -Encoding UTF8|ConvertFrom-Json -Depth 48
if(!$q.conditional_thermal_pass -or !$q.conditional_electromagnetic_five_new_native_points_pass){throw 'No passing H22 point-heat record'}
& (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag 'h22_signed_probe_native_20261119ai' -Entry 'g4/h22_fullsuite_signed_map_probe_v1.py' -TaskArguments @('--tag','h22_signed_probe_native_20261119ai')
