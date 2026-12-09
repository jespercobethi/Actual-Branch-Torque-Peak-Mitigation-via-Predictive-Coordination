"""Update prepared-only exporter to root's pre-outcome two-temperature v2."""
from g4_cpp_common import *
guard();rows=[]
jobs=[('g4_export_dc_v1.m','g4_export_dc_v2.m',[
    ('function g4_export_dc_v1(stage,tag)','function g4_export_dc_v2(stage,tag)'),
    ("g4_experiment_protocol_root_v1.json","g4_experiment_protocol_root_v2.json"),
    ('assert(T==40&&seedbase*1000+count<2^32);',"assert(isequal(T(:)',[40 100])&&seedbase*1000+count<2^32);"),
    ("'temperature_C',T","'temperature_scenarios_C',T"),
    ("'6s, 0.1ms physical and 1ms outer, fixed uniform40C'","'6s, 0.1ms physical and 1ms outer; one exog reused at fixed40C and100C, not independent units'")]),
    ('g4_export_dc_v1.py','g4_export_dc_v2.py',[
        ('g4_experiment_protocol_root_v1.json','g4_experiment_protocol_root_v2.json'),
        ('g4_export_dc_v1','g4_export_dc_v2')])]
for old,new,replacements in jobs:
    s=HERE/old;t=HERE/new
    if t.exists():raise FileExistsError(t)
    text=s.read_text(encoding='utf-8')
    for before,after in replacements:
        count=text.count(before)
        if count<1:raise ValueError((old,before))
        text=text.replace(before,after)
    t.write_text(text,encoding='utf-8');rows.append(dict(source=str(s),source_sha256=sha(s),new=str(t),sha256=sha(t)))
write_new(EVIDENCE/'g4_export_dc_source_generation_v2.json',dict(utc=utc(),files=rows,
    root_protocol_sha256=sha(D34/'g4_experiment_protocol_root_v2.json'),outcomes_seen_before_change=False,
    raw_exogenous_exported_once=True,formal_V_S_generated=False))
guard();print('TWO_TEMPERATURE_EXPORTER_PREPARED',len(rows),flush=True)
