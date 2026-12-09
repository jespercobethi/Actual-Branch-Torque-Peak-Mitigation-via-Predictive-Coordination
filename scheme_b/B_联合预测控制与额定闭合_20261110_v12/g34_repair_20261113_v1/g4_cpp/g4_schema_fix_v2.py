"""Preserve failed v1 and make exact v37=81 parameter-schema variants."""
from g4_cpp_common import *
import re,struct

guard();records=[]
transforms=[
 ('g4_b4_input.py','g4_b4_input_v2.py', [('pg!=82','pg!=81')]),
 ('g4_actor_port.py','g4_actor_port_v2.py', [('p=array(template,(82,))','p=array(template,(81,))')]),
 ('g4_port_regression_v1.py','g4_port_regression_v2.py', [
     ('from g4_b4_input import *','from g4_b4_input_v2 import *'),
     ('from g4_actor_port import *','from g4_actor_port_v2 import *')])]
for old,new,replacements in transforms:
    source=HERE/old;target=HERE/new
    if target.exists():raise FileExistsError(target)
    text=source.read_text(encoding='utf-8')
    for before,after in replacements:
        if text.count(before)!=1:raise ValueError((old,'REPLACEMENT_COUNT',before))
        text=text.replace(before,after)
    target.write_text(text,encoding='utf-8')
    records.append(dict(original=str(source),original_sha256=sha(source),new=str(target),new_sha256=sha(target),
                        replacements=[list(r) for r in replacements]))
header=HERE/'legacy_snapshot_v1/native/handoff_layout.h'
pg=int(re.search(r'^#define PG_COUNT (\d+)$',header.read_text(),re.M).group(1))
source=Path('E:/B_scheme_workspaces_C_to_E_20261111_v1/future_experiments/B_G1_reverse_repair_20261112_v36/inputs/K001.bin')
with source.open('rb') as f:
    raw=f.read(40)
magic=raw[:8].decode();h=struct.unpack('<6I',raw[8:32])
assert magic=='B4SIM001' and h[3]==pg==81
report=dict(utc=utc(),status='PRODUCTION_V37_SCHEMA_CORRECTED_BEFORE_FIRST_FULL_TRAJECTORY',
    production_header=str(header),production_header_sha256=sha(header),production_PG_COUNT=pg,
    generic_ROOT_header_PG_COUNT=82,generic_ROOT_header_used_by_production=False,
    source=str(source),source_sha256=sha(source),binary_header=list(h),
    nominal_model_offset_bytes=40+31*8+pg*8,
    previous_audit_correction='v1 production source audit said 82 nominal doubles by referencing generic ROOT header; production v37 and actual B4 input use 81',
    failed_run_process_receipt=str(EVIDENCE/'g4_port_regression_v1_20261113a_process.json'),
    prior_failed_sources_preserved=True,files=records,formal_G4_tasks=0,G4_pass=False)
write_new(EVIDENCE/'g4_production_schema_correction_v2.json',report);guard()
print('EXACT_V37_SCHEMA_FIXED',pg,'files',len(records),flush=True)
