"""Versioned full-H cache and direct-current driver from preserved sources."""
from g4_cpp_common import *
import argparse

guard();records=[]
def emit(old,new,replacements):
    source=HERE/old;target=HERE/new
    if target.exists():raise FileExistsError(target)
    text=source.read_text(encoding='utf-8')
    for before,after in replacements:
        if text.count(before)!=1:raise ValueError((old,'MATCH_COUNT',before))
        text=text.replace(before,after)
    target.write_text(text,encoding='utf-8');records.append(dict(source=str(source),source_sha256=sha(source),new=str(target),new_sha256=sha(target)))
emit('g4_nominal_cache.py','g4_nominal_cache_fullH_v1.py',[
    ('    nodes_s: tuple','    nodes_s: tuple\n    PI_gain_rule: str="full_H_nominal_current_state"'),
    ('    maps=plant.maps','    maps=plant.maps\n    if spec.PI_gain_rule!="full_H_nominal_current_state":raise ValueError("FULL_H_PI_SPEC_REQUIRED")\n    wc=np.array([spec.kp[j]/maps[j].evaluate(0,0,0,spec.PM_temperature_C).differential_H[1,1] for j in range(3)])'),
    ('voltage[j]=kp[j]*error+z[14+2*j:16+2*j]+decoupling','voltage[j]=(wc[j]*f.differential_H)@error+z[14+2*j:16+2*j]+decoupling'),
    ("'B_G4_NOMINAL_FULL20_TANGENT_CACHE_V1'","'B_G4_NOMINAL_FULL20_FULL_H_PI_CACHE_V1'")])
emit('g4_nominal_loss_cache.py','g4_nominal_loss_cache_fullH_v1.py',[
    ('from g4_nominal_cache import *','from g4_nominal_cache_fullH_v1 import *'),
    ("'B_G4_NOMINAL_FULL20_PASSIVE_TANGENT_CACHE_V1'","'B_G4_NOMINAL_FULL20_FULL_H_PI_PASSIVE_CACHE_V1'")])
# Driver API remains the same, using a native current callback when bound.
source=HERE/'g4_loss_backend.py';text=source.read_text(encoding='utf-8');text=text[text.index('def run_one_with_loss('):]
before='    code=backend.lib.g4_loss_run(native.handle,ct.byref(job),outer,current,None,ct.byref(trace))'
after='''    import time
    owner=getattr(controller.current,'__self__',None);context=None
    if owner is not None and hasattr(owner,'native_current_callback'):
        owner.reset_native();current=owner.native_current_callback;context=owner.native_handle
    started=time.perf_counter()
    code=backend.lib.g4_loss_run(native.handle,ct.byref(job),outer,current,context,ct.byref(trace))
    native_run_elapsed_s=time.perf_counter()-started'''
if text.count(before)!=1:raise ValueError('NATIVE_CURRENT_HOOK_NOT_FOUND')
text=text.replace(before,after).replace('def run_one_with_loss(','def run_one_with_loss_fast(',1)
text=text.replace('native_exit_code=int(code),compiled_plant_and_RK4=True,development_only=development_only,',
    'native_exit_code=int(code),compiled_plant_and_RK4=True,development_only=development_only,native_run_elapsed_s=native_run_elapsed_s,')
target=HERE/'g4_loss_driver_fast_v1.py'
if target.exists():raise FileExistsError(target)
target.write_text('"""Direct native current callback; same physical loop, domain checks and full states."""\nfrom g4_loss_backend import *\n\n'+text,encoding='utf-8')
records.append(dict(source=str(source),source_sha256=sha(source),new=str(target),new_sha256=sha(target)))
write_new(EVIDENCE/'g4_fast_python_generation_v1.json',dict(utc=utc(),files=records,prior_sources_preserved=True,
    full_H_PI_common_to_both_policies=True,full_H_rule_enters_nominal_model_hash=True,formal_G4_tasks=0,G4_pass=False))
print('FULL_H_CACHE_AND_FAST_DRIVER_GENERATED',len(records),flush=True)
