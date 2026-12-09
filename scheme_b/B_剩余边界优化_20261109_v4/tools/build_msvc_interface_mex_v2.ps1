$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent
$compiler='E:/AnsysEM/v242/Win64/fluent/ntbin/clang/bin/clang-cl.exe';$sdk='E:/AnsysEM/v242/Win64/fluent/ntbin/clang'
$out="$root/native/bin/msvc2";$build='E:/B_remaining_optimization_20261109_v4/msvc_interface_mex_build_v2'
if(Test-Path -LiteralPath $out){throw 'Build exists'};New-Item -ItemType Directory -Path $out|Out-Null;New-Item -ItemType Directory -Path $build|Out-Null
$records=@();Push-Location -LiteralPath $build
try {
 foreach($row in @(@('actor','handoff_controller_mex.c'),@('current','handoff_current_mex.c'),@('monitor','monitor_mex.c'))){
  $kind=$row[0];$source="$root/native/"+$row[1];$output="$out/frozen_msvc_${kind}.mexw64"
  & $compiler /nologo /LD /MT /O2 /fp:strict -fuse-ld=lld /clang:-ffp-contract=off /DMATLAB_MEX_FILE /DMATLAB_MEXCMD_RELEASE=R2017b /DUSE_MEX_CMD /DMW_NEEDS_VERSION_H "/I$root/native/msvc_timing" "/IE:/matlab/extern/include" "/I$root/native" "/I$sdk/MSVC/14.10.25017/include" "/I$sdk/10/Include/10.0.18362.0/ucrt" "/I$sdk/10/Include/10.0.18362.0/shared" "/I$sdk/10/Include/10.0.18362.0/um" $source E:/matlab/extern/version/c_mexapi_version.c /link "/OUT:$output" /DEF:E:/matlab/extern/lib/win64/microsoft/exportsmexfileversion.def "/LIBPATH:$sdk/lib" /DEFAULTLIB:OneCore.Lib /NODEFAULTLIB:kernel32.lib E:/matlab/extern/lib/win64/microsoft/libmex.lib E:/matlab/extern/lib/win64/microsoft/libmx.lib *> "$root/logs/msvc2_${kind}_compile.log"
  $code=$LASTEXITCODE;$records+=@{kind=$kind;actual_exit_code=$code;compiler=$compiler;compiler_sha256=(Get-FileHash -LiteralPath $compiler).Hash;source_sha256=(Get-FileHash -LiteralPath $source).Hash;binary_sha256=if(Test-Path -LiteralPath $output){(Get-FileHash -LiteralPath $output).Hash}else{$null};interface='x86_64-windows-msvc';runtime='/MT';target_MATLAB_API='R2017b';equation_source_changed=$false}
  $records|ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/msvc_interface_mex_build_v2.json" -Encoding UTF8
  if($code -ne 0){Get-Content -LiteralPath "$root/logs/msvc2_${kind}_compile.log" -Tail 25;throw 'MSVC interface build failed'}
 }
} finally {Pop-Location}
