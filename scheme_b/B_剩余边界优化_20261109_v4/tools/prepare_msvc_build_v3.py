from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'tools/build_msvc_interface_mex_v2.ps1').read_text(encoding='utf-8')
source=source.replace('native/bin/msvc2','native/bin/msvc3').replace('msvc_interface_mex_build_v2','msvc_interface_mex_build_v3').replace('logs/msvc2_','logs/msvc3_')
source=source.replace('/DEF:E:/matlab/extern/lib/win64/microsoft/exportsmexfileversion.def','/DEF:E:/matlab/extern/lib/win64/mingw64/exportsmexfileversion.def')
target=root/'tools/build_msvc_interface_mex_v3.ps1';assert not target.exists();target.write_text(source,encoding='utf-8')
entry=(root/'tools/versioned_mex_equivalence_entry.m').read_text(encoding='utf-8').replace('native/bin/versioned','native/bin/msvc3').replace('frozen_versioned_','frozen_msvc_').replace('versioned_mex_equivalence.json','msvc_mex_equivalence.json')
target=root/'tools/msvc_mex_equivalence_entry.m';assert not target.exists();target.write_text(entry,encoding='utf-8')
print('MSVC export-definition path corrected in a new build attempt')
