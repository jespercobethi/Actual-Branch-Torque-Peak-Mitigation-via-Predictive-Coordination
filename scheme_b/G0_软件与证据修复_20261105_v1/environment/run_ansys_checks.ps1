$ErrorActionPreference='Stop'
$root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G0_软件与证据修复_20261105_v1/environment'
$work='E:/B_g0_env_20261105_v1/ansys'
$script=Join-Path $root 'ansys_session_check.py'
$exe='E:/AnsysEM/v242/Win64/common/IronPython/ipy64.exe'
if(Test-Path -LiteralPath $work){throw 'Refuse to overwrite Ansys work root'}
New-Item -ItemType Directory -Path $work | Out-Null
$records=@()
function Invoke-Session([string]$action,[string]$project,[string]$tag){
 $receipt=Join-Path $root ($tag+'.json')
 $start=Get-Date
 $proc=Start-Process -FilePath $exe -ArgumentList @(('"'+$script+'"'),$action,('"'+$project+'"'),('"'+$receipt+'"')) -WindowStyle Hidden -PassThru -WorkingDirectory $work
 $pidValue=$proc.Id;$proc.WaitForExit();$ec=$proc.ExitCode
 if(-not (Test-Path -LiteralPath $receipt)){throw "Missing receipt $tag"}
 $d=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
 $script:records+=@{tag=$tag;pid=$pidValue;start=$start.ToString('o');end=(Get-Date).ToString('o');exit_code=$ec;status=$d.status;receipt=$receipt}
 $script:records | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $root 'ansys_process_receipts.json') -Encoding UTF8
 if($ec -ne 0 -or $d.status -ne 'PASS'){throw "Failed $tag"}
 Write-Output "PASS $tag pid=$pidValue"
}
for($i=1;$i -le 3;$i++){
 $folder=Join-Path $work ('case_'+$i);New-Item -ItemType Directory -Path $folder | Out-Null
 $project=Join-Path $folder ('g0_case_'+$i+'.aedt')
 Invoke-Session 'create' $project ('ansys_case'+$i+'_create')
 Invoke-Session 'readback' $project ('ansys_case'+$i+'_reopen')
}
$archive=Join-Path $root '中文归档_第三次空工程'
$restore=Join-Path $work 'restored_case3'
if((Test-Path -LiteralPath $archive) -or (Test-Path -LiteralPath $restore)){throw 'Refuse archive overwrite'}
Copy-Item -LiteralPath (Join-Path $work 'case_3') -Destination $archive -Recurse
Copy-Item -LiteralPath $archive -Destination $restore -Recurse
Invoke-Session 'readback' (Join-Path $restore 'g0_case_3.aedt') 'ansys_archive_restore_reopen'
Write-Output 'ANSYS_G0_CHECKS_COMPLETED'
