"""New independent one-core probe; frozen four-core files remain unchanged."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import E34,R34,read,write,sha,guard,event
here=Path(__file__).resolve().parent
guard();assert read(R34/'g4_fast_variation_v1.json')['all_pass']
source=here/'g4_sector_sampling.py';text=source.read_text(encoding='utf-8')
start=text.index('def solve_one_step(');end=text.index('\ndef extract(',start)
function=text[start:end]
assert function.count('cores=4')==1
function=function.replace('cores=4','cores=1').replace("event('g4_fast'","event('g4_singlecore'")
module=here/'g4_sector_sampling_singlecore_v1.py';assert not module.exists()
module.write_text('"""Independent 1-core performance probe; all field equations/accuracy settings unchanged."""\nfrom g4_sector_sampling import *\n\n'+function,encoding='utf-8')
base=here/'g4_fast_variation_probe_v1.py';target=here/'g4_singlecore_probe_v1.py';assert not target.exists()
program=base.read_text(encoding='utf-8')
program=program.replace('from g4_sector_sampling import parameterize_zero,point_variations,solve_one_step,extract',
                        'from g4_sector_sampling import parameterize_zero,point_variations,extract\nfrom g4_sector_sampling_singlecore_v1 import solve_one_step')
program=program.replace('fast_variation_v1','fast_singlecore_v1').replace('g4_fast_variation_protocol_v1','g4_fast_singlecore_protocol_v1')
program=program.replace("event('g4_fast'","event('g4_singlecore'")
program=program.replace('same_desktop_multiple_setups=True,formal80_started=False,G4_pass=False)',
    "same_desktop_multiple_setups=True,cores=1,tasks=1,concurrent_owned_candidate_worker_requested_cores=4,background_load_disclosed=True,formal80_started=False,G4_pass=False)")
program=program.replace('flux<=.02 and torque<=.02','flux<=.001 and torque<=.001')
target.write_text(program,encoding='utf-8')
receipt=E34/'g4_singlecore_source_generation_v1.json';assert not receipt.exists()
write(receipt,dict(source=str(source),source_sha256=sha(source),new_module=str(module),new_module_sha256=sha(module),
                  base_probe=str(base),base_probe_sha256=sha(base),new_probe=str(target),new_probe_sha256=sha(target),
                  physical_and_residual_configuration_unchanged=True,only_requested_core_count_changes=1,
                  independent_project_and_output_files=True,maximum_owned_requested_cores=5))
guard();event('g4_singlecore','NEW_PROBE_READY',entry=str(target))
