$ErrorActionPreference='Stop'
$env:TEMP='E:\B_G34_20261113_v1\_temp'
$env:TMP=$env:TEMP
$env:OPENBLAS_NUM_THREADS='1';$env:OMP_NUM_THREADS='1'
$area='E:\B_G34_20261113_v1\g4\h22_20261119_v1'
$solvetag='h22_cold_q94_20261119u'
$audittag='h22_cold_q94_endpoint_audit_20261119v'
$launcher=Get-Content -LiteralPath (Join-Path $area ($solvetag+'_launcher.json')) -Encoding UTF8 -Raw|ConvertFrom-Json
$d=Join-Path (Split-Path $PSScriptRoot -Parent) 'evidence/g34_repair_20261113_v1'
$receipt=Join-Path $d ($solvetag+'_process.json')
$check=[ordered]@{solver_tag=$solvetag;schema='B_H22_COLD_ENDPOINT_POSTPROCESS_V1';accepted=$false;witness_pid=$PID}
$path=Join-Path $area ($audittag+'_completion.json')
if(Test-Path -LiteralPath $path){throw 'Do not overwrite endpoint audit receipt'}
try {
    if(!(Test-Path -LiteralPath $receipt)){
        $p=Get-Process -Id ([int]$launcher.pid) -ErrorAction Stop
        $cim=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$launcher.pid)
        $shift=[math]::Abs(($p.StartTime.ToUniversalTime()-([DateTimeOffset]::Parse($launcher.started_local)).UtcDateTime).TotalSeconds)
        if($p.ProcessName -ne 'pwsh' -or $shift -gt 30 -or !$cim.CommandLine.Contains($launcher.entry) -or
           !$cim.CommandLine.EndsWith('-Tag '+$solvetag)){throw 'Numerical solve process identity mismatch'}
        Write-Output "COLD_POSTPROCESS_WAITING_FOR_CONFIRMED_COARSE_AND_FINE $($launcher.pid)"
        if(!$p.WaitForExit(5400000)){throw 'Ninety minute local verification window expired'}
    }
    $r=Get-Content -LiteralPath $receipt -Encoding UTF8 -Raw|ConvertFrom-Json
    $m=Join-Path $area ($solvetag+'_cold_voltage_disposition.json')
    if($r.actual_exit_code -ne 0 -or !(Test-Path -LiteralPath $m)){throw 'Cold 380 V gate or native process did not close'}
    $out=Join-Path $area 'h22_current_endpoints_after_cold_recovery_20261119v.json'
    & (Join-Path $PSScriptRoot 'run_g34_noC.ps1') -Tag $audittag -Entry 'g4/h22_cold_recovery_report_v1.py' -TaskArguments @(
        '--result',$m,'--out',$out
    )
    $info=Get-Content -LiteralPath $out -Raw -Encoding UTF8|ConvertFrom-Json -Depth 30
    if($info.comparison.cold_repaired_fine.conditional_required_bus_V -gt 380 -or
       $info.comparison.cold_repaired_fine.conditional_shaft_kW -lt 22){throw 'Endpoint recheck exceeds the cold gate'}
    $check.accepted=$true
    $check.endpoints=$out
} catch {
    $check.error=$_.Exception.Message
    throw
} finally {
    $check.time_local=Get-Date -Format o
    $check|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $path -Encoding utf8
}
