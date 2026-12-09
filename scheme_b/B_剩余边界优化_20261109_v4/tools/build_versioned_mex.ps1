$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath "$root/evidence/native_compiler.json" -Raw|ConvertFrom-Json
$out="$root/native/bin/versioned";if(Test-Path -LiteralPath $out){throw 'Build already exists'};New-Item -ItemType Directory -Path $out|Out-Null
$build='E:/B_remaining_optimization_20261109_v4/versioned_mex_build';New-Item -ItemType Directory -Path $build|Out-Null
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$build+'/cache'
$records=@()
foreach($row in @(@('actor','handoff_controller_mex.c'),@('current','handoff_current_mex.c'),@('monitor','monitor_mex.c'))){
 $kind=$row[0];$source="$root/native/"+$row[1];$output="$out/frozen_versioned_${kind}.mexw64"
 & $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -fwrapv -DMATLAB_MEX_FILE -DMATLAB_MEXCMD_RELEASE=R2017b -DUSE_MEX_CMD -DMW_NEEDS_VERSION_H -I E:/matlab/extern/include -I "$root/native" $source E:/matlab/extern/version/c_mexapi_version.c E:/matlab/extern/lib/win64/mingw64/exportsmexfileversion.def E:/matlab/extern/lib/win64/mingw64/libmex.lib E:/matlab/extern/lib/win64/mingw64/libmx.lib -o $output *> "$root/logs/versioned_${kind}_compile.log"
 $code=$LASTEXITCODE;$records+=@{kind=$kind;actual_exit_code=$code;source_sha256=(Get-FileHash -LiteralPath $source).Hash;binary_sha256=if(Test-Path -LiteralPath $output){(Get-FileHash -LiteralPath $output).Hash}else{$null};MATLAB_MEXCMD_RELEASE='R2017b';vendor_version_source_sha256=(Get-FileHash -LiteralPath E:/matlab/extern/version/c_mexapi_version.c).Hash;MinGW_import_libraries=$true;official_supported_compiler=$false}
 $records|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/versioned_mex_build.json" -Encoding UTF8
 if($code -ne 0){Get-Content -LiteralPath "$root/logs/versioned_${kind}_compile.log";throw 'Versioned build failed'}
}
