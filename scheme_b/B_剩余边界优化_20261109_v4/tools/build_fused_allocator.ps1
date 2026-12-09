$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath "$root/evidence/native_compiler.json" -Raw | ConvertFrom-Json
$build='E:/B_remaining_optimization_20261109_v4/fused_allocator_build';if(Test-Path -LiteralPath $build){throw 'Build exists'}
New-Item -ItemType Directory -Path $build | Out-Null
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$build+'/cache'
$output="$root/native/bin/fused_allocator_mex.mexw64"
& $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DMATLAB_MEX_FILE -I E:/matlab/extern/include -I "$root/native" "$root/native/fused_allocator_mex.c" E:/matlab/extern/lib/win64/microsoft/libmex.lib E:/matlab/extern/lib/win64/microsoft/libmx.lib -o $output *> "$root/logs/fused_allocator_compile.log"
$code=$LASTEXITCODE
@{actual_exit_code=$code;source_sha256=(Get-FileHash -LiteralPath "$root/native/fused_allocator_mex.c").Hash;binary_sha256=if(Test-Path -LiteralPath $output){(Get-FileHash -LiteralPath $output).Hash}else{$null};fast_math=$false;fp_contract='off'} | ConvertTo-Json | Set-Content -LiteralPath "$root/evidence/fused_allocator_build.json" -Encoding UTF8
if($code -ne 0){Get-Content -LiteralPath "$root/logs/fused_allocator_compile.log";throw 'Compile failed'}
