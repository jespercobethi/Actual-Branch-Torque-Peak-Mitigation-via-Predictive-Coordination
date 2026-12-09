$ErrorActionPreference='Stop';$root=Split-Path $PSScriptRoot -Parent;$work='E:/B_remaining_optimization_20261109_v4/runtime'
$compiler=Get-Content -LiteralPath "$root/evidence/native_compiler.json" -Raw|ConvertFrom-Json
$env:ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache';$env:ZIG_LOCAL_CACHE_DIR=$work+'/zig_cache'
& $compiler.compiler cc -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -DB4_RUNTIME_MAIN -I "$root/runtime" "$root/runtime/controller_runtime.c" -o "$work/b4_controller_replay_verified.exe" *> "$root/logs/native_runtime_verified_compile.log"
if($LASTEXITCODE -ne 0){Get-Content -LiteralPath "$root/logs/native_runtime_verified_compile.log";throw 'Standalone compile failed'}
& $compiler.compiler cc -shared -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -I "$root/runtime" "$root/runtime/controller_runtime.c" -o "$work/b4_controller_runtime_verified.dll" *> "$root/logs/native_runtime_verified_dll_compile.log"
if($LASTEXITCODE -ne 0){Get-Content -LiteralPath "$root/logs/native_runtime_verified_dll_compile.log";throw 'Runtime DLL compile failed'}
$start=[DateTimeOffset]::UtcNow
& "$work/b4_controller_replay_verified.exe" "$work/runtime_fixture.bin" "$work/native_runtime_40000_verified.csv" "$work/native_runtime_replay_verified.json" *> "$root/logs/native_runtime_verified_replay.log"
$code=$LASTEXITCODE
@{actual_exit_code=$code;start_utc=$start.ToString('o');end_utc=[DateTimeOffset]::UtcNow.ToString('o');exe_sha256=(Get-FileHash -LiteralPath "$work/b4_controller_replay_verified.exe").Hash;dll_sha256=(Get-FileHash -LiteralPath "$work/b4_controller_runtime_verified.dll").Hash;source_sha256=(Get-FileHash -LiteralPath "$root/runtime/controller_runtime.c").Hash;fast_math=$false;fp_contract='off'} | ConvertTo-Json|Set-Content -LiteralPath "$root/evidence/native_runtime_verified_process.json" -Encoding UTF8
Copy-Item -LiteralPath "$work/native_runtime_40000_verified.csv" -Destination "$root/reports/native_runtime_40000_verified.csv";Copy-Item -LiteralPath "$work/native_runtime_replay_verified.json" -Destination "$root/evidence/native_runtime_replay_verified.json"
Get-Content -LiteralPath "$root/evidence/native_runtime_replay_verified.json" -Raw
if($code -ne 0){throw ('Standalone equivalence failed='+$code)}
