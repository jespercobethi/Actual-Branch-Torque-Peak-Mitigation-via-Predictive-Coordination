param([string]$BuildName='full_v1')
$ErrorActionPreference='Stop'
if($BuildName -notmatch '^[a-zA-Z0-9_]+$'){throw 'Invalid build identifier'}
$root=Split-Path $PSScriptRoot -Parent
$compiler=Get-Content -LiteralPath (Join-Path $root 'evidence/native_compiler.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$work='E:/B_G1_native_'+$BuildName
if(Test-Path -LiteralPath $work){throw 'Refuse to overwrite native build directory'}
New-Item -ItemType Directory -Path $work | Out-Null
foreach($file in @('controller_mex.c','current_mex.c','controller_layout.h','qp_core.h')){Copy-Item -LiteralPath (Join-Path $root ('native/'+$file)) -Destination (Join-Path $work $file)}
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache'
$env:ZIG_LOCAL_CACHE_DIR=$work+'/local_cache'
$records=@()
foreach($item in @(@{source='controller_mex.c';output='g1_controller_mex.mexw64'},@{source='current_mex.c';output='g1_current_mex.mexw64'})){
 $output=Join-Path $work $item.output
 $tag=$BuildName+'_'+$item.source.Replace('.c','')
 & $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DMATLAB_MEX_FILE -I 'E:/matlab/extern/include' -I $work (Join-Path $work $item.source) 'E:/matlab/extern/lib/win64/microsoft/libmex.lib' 'E:/matlab/extern/lib/win64/microsoft/libmx.lib' -o $output *> (Join-Path $root ('logs/'+$tag+'.log'))
 $ec=$LASTEXITCODE
 $record=@{source=$item.source;actual_exit_code=$ec;compiler_exe_sha256=$compiler.exe_sha256;output=$output;source_sha256=(Get-FileHash -LiteralPath (Join-Path $work $item.source) -Algorithm SHA256).Hash.ToLowerInvariant();fp_contract='off';fast_math=$false}
 if(Test-Path -LiteralPath $output){$record['binary_sha256']=(Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()}
 $records+=$record
 $records | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $root ('evidence/'+$BuildName+'_build.json')) -Encoding UTF8
 Get-Content -LiteralPath (Join-Path $root ('logs/'+$tag+'.log')) -Tail 8
 if($ec -ne 0){throw ('Native compile failed: '+$item.source)}
 Copy-Item -LiteralPath $output -Destination (Join-Path $root ('native/bin/'+$item.output))
}
Write-Output 'Outer controller and current PI compiled; functional equivalence remains required'
