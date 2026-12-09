from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'tests/benchmark_continuous_state.m').read_text(encoding='utf-8')
text=source.replace('function benchmark_continuous_state(root)','function benchmark_monitor_stack(root)')
text=text.replace("o=g1switch.options(p);old=", "o=g1switch.options(p);mc=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));o.monitor_weight=mc.weight;old=")
text=text.replace('integral=zeros(2,3);','integral=zeros(2,3);ms=zeros(0,1);')
text=text.replace("[~,state,packet]=g1switch.step_frame(frame,[ref.beta;ref.speed],reported,cache,state);", "[~,state,packet,ms,mp,md]=gmon.step_frame(frame,[ref.beta;ref.speed],reported,cache,state,ms,o.monitor_weight);")
text=text.replace('continuous_state_all_40800_periods.csv','monitor_stack_all_40800_periods.csv').replace('continuous_state_timing.json','monitor_stack_timing.json')
text=text.replace("'CONTINUOUS_INSTANCE_WARM_STATE_SERIAL_STACK_MEASURED'","'CONTINUOUS_INSTANCE_ACTOR_PLUS_CAUSAL_MONITOR_AND_TEN_PI_MEASURED'")
text=text.replace("'resource_or_reference_changed',false,", "'monitor_weight',mc.weight,'monitor_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/b4_monitor_mex.mexw64')),'resource_or_reference_changed',false,")
assert 'gmon.step_frame' in text and 'ms=zeros' in text
(ROOT/'tests/benchmark_monitor_stack.m').write_text(text,encoding='utf-8')
(ROOT/'tools/monitor_benchmark_entry.m').write_text("root='"+ROOT.as_posix()+"';addpath([root '/src']);addpath([root '/tests']);setup_g1();benchmark_monitor_stack(root);\n",encoding='utf-8')
