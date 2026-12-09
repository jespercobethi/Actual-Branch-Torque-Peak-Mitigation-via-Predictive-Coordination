param([string]$BuildName='v2')
$ErrorActionPreference='Stop'
if($BuildName -notmatch '^[a-zA-Z0-9_]+$'){throw 'Invalid build name'}
$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath (Join-Path $root 'evidence/native_compiler.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$work='E:/B_G1_native_build_20261108_v2_'+$BuildName
if(Test-Path -LiteralPath $work){throw 'Refuse to overwrite native build directory'}
New-Item -ItemType Directory -Path $work | Out-Null
$source=Join-Path $root 'native/qp_box3_mex.c';Copy-Item -LiteralPath $source -Destination ($work+'/qp_box3_mex.c')
$env:ZIG_GLOBAL_CACHE_DIR=$work+'/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$work+'/zig_local_cache'
$output=$work+'/qp_box3_mex.mexw64'
& $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DMATLAB_MEX_FILE -I 'E:/matlab/extern/include' ($work+'/qp_box3_mex.c') 'E:/matlab/extern/lib/win64/microsoft/libmex.lib' 'E:/matlab/extern/lib/win64/microsoft/libmx.lib' -o $output *> (Join-Path $root ('logs/native_qp_build_'+$BuildName+'.log'))
$ec=$LASTEXITCODE
$receipt=@{actual_exit_code=$ec;source_sha256=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant();compiler=$compiler.compiler;official_compiler_sha256=$compiler.exe_sha256;output=$output;matlab_install_changed=$false;fp_contract='off';fast_math=$false}
if(Test-Path -LiteralPath $output){$receipt['binary_sha256']=(Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()}
$receipt | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root ('evidence/native_qp_build_'+$BuildName+'.json')) -Encoding UTF8
Get-Content -LiteralPath (Join-Path $root ('logs/native_qp_build_'+$BuildName+'.log')) -Tail 12
if($ec -ne 0){throw 'Native QP compile failed'}
New-Item -ItemType Directory -Path (Join-Path $root 'native/bin') -Force | Out-Null
Copy-Item -LiteralPath $output -Destination (Join-Path $root 'native/bin/qp_box3_mex.mexw64')
Write-Output 'Native QP compiled; MATLAB execution verification pending'
