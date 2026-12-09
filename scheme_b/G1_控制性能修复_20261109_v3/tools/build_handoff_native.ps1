$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath (Join-Path $root 'evidence/native_compiler.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$work='E:/B_G1_native_handoff_v3'
if(Test-Path -LiteralPath $work){throw 'Refuse to overwrite handoff build'}
New-Item -ItemType Directory -Path $work | Out-Null
foreach($name in @('handoff_controller_mex.c','handoff_current_mex.c','handoff_layout.h','qp_core.h')){Copy-Item -LiteralPath (Join-Path $root ('native/'+$name)) -Destination (Join-Path $work $name)}
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$work+'/local_cache'
$records=@()
foreach($item in @(@{source='handoff_controller_mex.c';output='g1_handoff_controller_mex.mexw64'},@{source='handoff_current_mex.c';output='g1_handoff_current_mex.mexw64'})){
 $output=Join-Path $work $item.output
 & $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DMATLAB_MEX_FILE -I 'E:/matlab/extern/include' -I $work (Join-Path $work $item.source) 'E:/matlab/extern/lib/win64/microsoft/libmex.lib' 'E:/matlab/extern/lib/win64/microsoft/libmx.lib' -o $output *> (Join-Path $root ('logs/'+$item.source+'.build.log'))
 $ec=$LASTEXITCODE;$record=@{source=$item.source;actual_exit_code=$ec;source_sha256=(Get-FileHash -LiteralPath (Join-Path $work $item.source) -Algorithm SHA256).Hash.ToLowerInvariant();output=$output;compiler_sha256=$compiler.exe_sha256;fast_math=$false;fp_contract='off'}
 if(Test-Path -LiteralPath $output){$record['binary_sha256']=(Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()}
 $records+=$record;$records | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $root 'evidence/handoff_native_build.json') -Encoding UTF8
 if($ec -ne 0){Get-Content -LiteralPath (Join-Path $root ('logs/'+$item.source+'.build.log')) -Tail 12;throw 'Handoff native compile failed'}
 Copy-Item -LiteralPath $output -Destination (Join-Path $root ('native/bin/'+$item.output))
}
Write-Output 'Separated observer/shaper handoff implementation compiled'
