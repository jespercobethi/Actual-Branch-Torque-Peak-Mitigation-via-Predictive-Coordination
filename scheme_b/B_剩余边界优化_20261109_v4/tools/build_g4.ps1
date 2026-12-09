$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath "$root/evidence/native_compiler.json" -Raw | ConvertFrom-Json
$build='E:/B_remaining_optimization_20261109_v4/native_build'
if(Test-Path -LiteralPath $build){throw 'Refuse replacing compiler build'}
New-Item -ItemType Directory -Path $build | Out-Null
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$build+'/cache'
$records=@()
foreach($kind in @('controller','current')){
 $source="$root/native/g4_${kind}_mex.c";$output="$root/native/bin/g4_${kind}_mex.mexw64"
 & $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DMATLAB_MEX_FILE -I E:/matlab/extern/include -I "$root/native" $source E:/matlab/extern/lib/win64/microsoft/libmex.lib E:/matlab/extern/lib/win64/microsoft/libmx.lib -o $output *> "$root/logs/g4_${kind}_build.log"
 $code=$LASTEXITCODE;$records+=@{kind=$kind;actual_exit_code=$code;source_sha256=(Get-FileHash -LiteralPath $source).Hash;binary_sha256=if(Test-Path -LiteralPath $output){(Get-FileHash -LiteralPath $output).Hash}else{$null}}
 $records | ConvertTo-Json | Set-Content -LiteralPath "$root/evidence/g4_build.json" -Encoding UTF8
 if($code -ne 0){Get-Content -LiteralPath "$root/logs/g4_${kind}_build.log";throw 'Compilation failed'}
}
