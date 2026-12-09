from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261108_v2'
s=(OLD/'tests/benchmark_native_frame.m').read_text(encoding='utf-8')
s=s.replace('benchmark_native_frame(root,protocolfile,variant)','benchmark_handoff(root,protocolfile,variant)',1)
s=s.replace('g1native.','g1switch.').replace('g1_current_mex','g1_handoff_current_mex').replace('g1_controller_mex','g1_handoff_controller_mex').replace('o=g1e.options(p);','o=g1switch.options(p);')
start=s.index("folder='blade_support_pilot';");end=s.index('replay(cases{1}',start)
s=s[:start]+"a=load(fullfile(root,'results/handoff_probe',['D003__' variant '.mat']),'r');\nb=load(fullfile(root,'results/handoff_full',['D007__' variant '.mat']),'r');cases={a.r,b.r};\n"+s[end:]
s=s.replace('native_frame_latency_10000','handoff_latency_10000').replace('MEASURED_NATIVE_FRAME_CONTROL_STACK_LATENCY','MEASURED_HANDOFF_CONTROL_STACK_LATENCY')
(ROOT/'tests/benchmark_handoff.m').write_text(s,encoding='utf-8')
mr=ROOT.as_posix().replace("'","''")
(ROOT/'tools/handoff_benchmark_entry.m').write_text(f"addpath('{mr}/src');setup_g1();benchmark_handoff('{mr}','protocol_handoff.json','blade_handoff');",encoding='utf-8')
print('Handoff benchmark ready; must run after production development owner has exited')
