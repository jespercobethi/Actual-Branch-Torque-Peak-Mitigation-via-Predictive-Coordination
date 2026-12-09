from pathlib import Path
import json,re,csv,hashlib,copy,sys
ROOT=Path(__file__).resolve().parents[1]
source=Path('E:/AnsysEM/v242/Win64/syslib/RMxprt.amat')
text=source.read_text(encoding='utf-8-sig')
begin=text.index("$begin 'DW465_50'");end=text.index("$end 'DW465_50'",begin)+len("$end 'DW465_50'")
block=text[begin:end]
coordinates=re.findall(r"\$begin 'Coordinate'\s+X=([^\r\n]+)\s+Y=([^\r\n]+)\s+\$end 'Coordinate'",block)
points=[[float(h),float(b)] for h,b in coordinates]
assert len(points)>=30 and all(a[0]<b[0] and a[1]<b[1] for a,b in zip(points,points[1:]))
with (ROOT/'em/DW465_50_library_BH.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['H_A_per_m','B_T']);w.writerows(points)
library=dict(name='DW465_50',source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),material_block_sha256=hashlib.sha256(block.encode()).hexdigest(),BH_points=points,H_unit='A/m',B_unit='T',temperature='NOT_SPECIFIED_IN_LIBRARY_RECORD',density_kg_m3=7700,core_loss_coefficients_library_raw=dict(kh=190,kc=.822,ke=0),physical_batch_verified=False,claim='Installed ANSYS library numerical material; not an identified material batch from the senior motor',PM_temperature_record_note='N38SHZ temperature records exist, but N38SHZ is not silently substituted for N38SH')
(ROOT/'em/material_library_receipt.json').write_text(json.dumps(library,ensure_ascii=False,indent=2),encoding='utf-8')
c=json.loads((ROOT/'config/conditional_motor.json').read_text(encoding='utf-8'))
c['design_id']='H36P6_DW465lib_20261108_v2';c['materials']['steel']=dict(name='DW465_50_library',density_kg_m3=7700,nonlinear_BH_available=True,BH_source='em/material_library_receipt.json')
c['field']['operating_points']=['open-circuit flux to define dq','80 A phase-peak q-axis load with three mesh levels']
c['scope_addendum']='Same hypothetical geometry; nonlinear installed-library steel, still hypothetical PM and unverified real cooling/rating'
(ROOT/'config/conditional_motor_library_v2.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(status='LOCAL_LIBRARY_CURVE_FOUND_AND_REGISTERED',BH_points=len(points),design_id=c['design_id'])))
