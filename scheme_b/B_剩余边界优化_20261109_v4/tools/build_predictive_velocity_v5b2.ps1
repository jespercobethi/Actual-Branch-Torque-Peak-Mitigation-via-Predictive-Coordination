$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$compiler='E:/AnsysEM/v242/Win64/fluent/ntbin/clang/bin/clang-cl.exe';$sdk='E:/AnsysEM/v242/Win64/fluent/ntbin/clang'
$out="$root/native/bin/predictive_v5b2";$build='E:/B_remaining_optimization_20261109_v4/predictive_v5b2_build'
if(Test-Path -LiteralPath $out){throw 'Build exists'}
New-Item -ItemType Directory -Path $out|Out-Null;New-Item -ItemType Directory -Path $build|Out-Null
$source="$root/native/predictive_velocity_v5b_mex.c";$output="$out/predictive_velocity_v5b_mex.mexw64"
if(-not(Test-Path -LiteralPath $source)){throw 'Missing declared C source'}
Push-Location -LiteralPath $build
try {
 & $compiler /nologo /LD /MT /O2 /fp:strict -fuse-ld=lld /clang:-ffp-contract=off /DMATLAB_MEX_FILE /DMATLAB_MEXCMD_RELEASE=R2017b /DUSE_MEX_CMD /DMW_NEEDS_VERSION_H "/I$root/native/msvc_timing" /IE:/matlab/extern/include "/I$root/native" "/I$sdk/MSVC/14.10.25017/include" "/I$sdk/10/Include/10.0.18362.0/ucrt" "/I$sdk/10/Include/10.0.18362.0/shared" "/I$sdk/10/Include/10.0.18362.0/um" $source E:/matlab/extern/version/c_mexapi_version.c /link "/OUT:$output" /DEF:E:/matlab/extern/lib/win64/mingw64/exportsmexfileversion.def "/LIBPATH:$sdk/lib" /DEFAULTLIB:OneCore.Lib /NODEFAULTLIB:kernel32.lib E:/matlab/extern/lib/win64/microsoft/libmex.lib E:/matlab/extern/lib/win64/microsoft/libmx.lib *> "$root/logs/predictive_v5b2_compile.log"
 $code=$LASTEXITCODE
 @{actual_exit_code=$code;compiler=$compiler;source_sha256=(Get-FileHash -LiteralPath $source).Hash;binary_sha256=if(Test-Path -LiteralPath $output){(Get-FileHash -LiteralPath $output).Hash}else{$null};interface='x86_64-windows-msvc';target_MATLAB_API='R2017b';runtime='/MT'}|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/predictive_v5b2_build.json" -Encoding UTF8
 if($code -ne 0){Get-Content -LiteralPath "$root/logs/predictive_v5b2_compile.log" -Tail 20;throw 'Predictive controller compile failed'}
} finally {Pop-Location}
