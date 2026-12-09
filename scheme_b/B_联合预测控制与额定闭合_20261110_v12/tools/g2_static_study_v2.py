from g2_common import *
assert read(E2/'builder_order_fix.json')['geometry_material_or_gate_changed'] is False
source=ROOT/'tools/g2_static_study.py'
code=source.read_text(encoding='utf-8').replace('static_study','static_study_v2')
code=code.replace("f'Static{T}C'","f'Static{T}C_V2'").replace("f'Static{T}C.aedt'","f'Static{T}C_V2.aedt'")
exec(compile(code,str(source),'exec'),globals())
