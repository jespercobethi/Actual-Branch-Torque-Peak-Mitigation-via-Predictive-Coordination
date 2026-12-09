from g2_common import *
import re,numpy as np
source=Path('E:/AnsysEM/v242/Win64/syslib/ArnoldMagnetics.amat');text=source.read_text(encoding='utf-8-sig');rows=[]
for grade in ['N38UH','N38EH','N38AH']:
 for T in [20,80,120]:
  name=f'Arnold_Magnetics_{grade}_{T}C';m=re.search(r"^\$begin '"+name+r"'\s.*?^\$end '"+name+r"'\s*$",text,re.M|re.S);assert m,name
  block=m.group(0);p=np.array([[float(h),float(b)] for h,b in re.findall(r"\$begin 'Coordinate'\s+X=([^\r\n]+)\s+Y=([^\r\n]+)\s+\$end 'Coordinate'",block)])
  Br=float(p[-1,1]);J=p[:,1]-4e-7*np.pi*p[:,0];cross=np.flatnonzero((J[:-1]<=0)&(J[1:]>=0));assert len(cross)==1;k=int(cross[0]);Hci=float(np.interp(0,J[k:k+2],p[k:k+2,0]))
  slope=float(np.polyfit(p[-6:,0],p[-6:,1],1)[0]);bad=np.flatnonzero(abs(p[:,1]-(Br+slope*p[:,0]))>.01*Br);knee=float(p[min(int(bad[-1])+1,len(p)-1),0])
  record=dict(name=name,grade=grade,temperature_C=T,source=str(source),source_sha256=sha(source),block_sha256=hashlib.sha256(block.encode()).hexdigest(),
       BH_points=p.tolist(),curve_type='normal',H_unit='A/m',B_unit='T',coercivity_magnitude_A_m=float(re.search(r"Magnitude='([^']+)A_per_meter'",block).group(1)),
       Br_T=Br,Hcj_A_m=Hci,linearity_boundary_1percent_Br_H_A_m=knee,
       recoil_relative_permeability=slope/(4e-7*np.pi),physical_batch_identified=False)
  target=W2/'materials'/f'{grade}_{T}C.json'
  if not target.exists():write(target,record)
  rows.append({key:record[key] for key in ['grade','temperature_C','Br_T','Hcj_A_m','linearity_boundary_1percent_Br_H_A_m']})
write(P2/'material_grade_comparison.json',dict(utc=utc(),status='SOURCE_CURVES_COMPARED_NO_GRADE_ACCEPTANCE_IMPLIED',rows=rows,G1_unchanged=guard_G1()))
print(json.dumps(rows,ensure_ascii=False))
