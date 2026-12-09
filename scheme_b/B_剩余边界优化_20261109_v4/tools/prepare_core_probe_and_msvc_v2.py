from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
source=(root/'em/benchmark_fine_solver_cores.py').read_text(encoding='utf-8')
bad="difference=float(abs(np.asarray(one['traces']['Moving1.Torque']['v'])-four['traces']['Moving1.Torque']['v'])).max())"
good="difference=float(np.max(np.abs(np.asarray(one['traces']['Moving1.Torque']['v'])-np.asarray(four['traces']['Moving1.Torque']['v']))))"
assert source.count(bad)==1;source=source.replace(bad,good).replace('fine_core_benchmark','fine_core_benchmark_v2').replace('fine_solver_core_benchmark','fine_solver_core_benchmark_v2').replace('fine_solver_core_progress','fine_solver_core_progress_v2')
ast.parse(source)
target=root/'em/benchmark_fine_solver_cores_v2.py';assert not target.exists();target.write_text(source,encoding='utf-8')
ps=(root/'tools/build_msvc_interface_mex.ps1').read_text(encoding='utf-8')
ps=ps.replace('native/bin/msvc','native/bin/msvc2').replace('msvc_interface_mex_build','msvc_interface_mex_build_v2').replace('logs/msvc_','logs/msvc2_')
ps=ps.replace('"/IE:/matlab/extern/include"', '"/I$root/native/msvc_timing" "/IE:/matlab/extern/include"')
target=root/'tools/build_msvc_interface_mex_v2.ps1';assert not target.exists();target.write_text(ps,encoding='utf-8')
print('AST-verified core benchmark and isolated MSVC timing declarations prepared')
