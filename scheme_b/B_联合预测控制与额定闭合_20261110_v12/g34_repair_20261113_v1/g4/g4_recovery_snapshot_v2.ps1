$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
$project=Split-Path $taskRoot -Parent
$target='E:\B_G34_20261113_v1\g4\recovery_20261113_1840_v2'
if(Test-Path -LiteralPath $target){throw 'Refuse overwrite recovery evidence'}
New-Item -ItemType Directory -Path $target | Out-Null
$rows=Get-CimInstance Win32_Process | Where-Object {$_.ProcessId -in @(79532,63584,75868) -or $_.ParentProcessId -in @(79532,63584,75868)} | Select-Object ProcessId,ParentProcessId,Name,CommandLine,CreationDate
$rows|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $target 'processes_before.json') -Encoding utf8
Get-Process -Id 79532,63584,75868 -ErrorAction SilentlyContinue|Select-Object Id,ProcessName,StartTime,PrivateMemorySize64,WorkingSet64|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $target 'memory_before.json') -Encoding utf8
Get-CimInstance Win32_PageFileUsage|Select-Object Name,AllocatedBaseSize,CurrentUsage,PeakUsage|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $target 'pagefile_before.json') -Encoding utf8
$inputs=@(
 (Join-Path $project 'logs/g4_ref_T20_map_v1.log'),
 (Join-Path $project 'logs/g4_ref_T120_map_v1.log'),
 (Join-Path $project 'reports/g34_repair_20261113_v1/g4_ref_T20_map_v1.json'),
 (Join-Path $project 'reports/g34_repair_20261113_v1/g4_ref_T20_map_v1_partial.json'),
 (Join-Path $project 'reports/g34_repair_20261113_v1/g4_ref_T120_map_v1_partial.json'),
 'E:\B_G34_20261113_v1\g4\native\g4_ref_T120_map_v1\g4_ref_T120_map_v1.aedt',
 'E:\B_G34_20261113_v1\g4\native\g4_ref_T20_map_v1\g4_ref_T20_map_v1.aedt'
)
$manifest=@()
foreach($input in $inputs){
 if(-not(Test-Path -LiteralPath $input)){throw ('Missing evidence '+$input)}
 $output=Join-Path $target ([IO.Path]::GetFileName($input))
 Copy-Item -LiteralPath $input -Destination $output
 $stream=[IO.File]::Open($input,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite); try{$hash=([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($stream))).Replace('-','').ToLowerInvariant()}finally{$stream.Dispose()}
 if((Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash){throw 'Evidence copy mismatch'}
 $manifest+=@{source=$input;copy=$output;sha256=$hash;bytes=(Get-Item -LiteralPath $input).Length}
}
$manifest|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $target 'evidence_manifest_before.json') -Encoding utf8
@{utc=[DateTimeOffset]::UtcNow.ToString('o');status='SCENE_PRESERVED_BEFORE_OWNED_CLEANUP';owned_app=79532;owned_actual_python=63584;owned_launcher=75868;port=58755;license_or_service_actions=0}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $target 'snapshot_receipt.json') -Encoding utf8
$target
