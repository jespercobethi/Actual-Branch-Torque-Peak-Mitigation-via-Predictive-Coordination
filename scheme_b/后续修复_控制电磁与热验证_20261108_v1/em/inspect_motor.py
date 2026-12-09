from pathlib import Path
import os,json,sys
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
path=sys.argv[1]
a=Maxwell2d(project=path,design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
r={}
try:
    r['sheets']=a.modeler.sheet_names;r['unclassified']=a.modeler.unclassified_names
    r['coils']=[]
    for name in a.modeler.object_names:
        if name.startswith('Coil'):
            ob=a.modeler[name]
            r['coils'].append(dict(name=name,id=ob.id,material=ob.material_name,is_model=ob.is_model,solve_inside=ob.solve_inside,faces=[dict(id=f.id,area=f.area) for f in ob.faces],bbox=ob.bounding_box))
    r['boundaries']=[dict(name=b.name,type=b.type,props=dict(b.props)) for b in a.boundaries]
    r['design_settings']=a.design_properties.get('ModelSetup',{})
    r['model_depth']=a.model_depth
finally:
    (ROOT/('em/'+(sys.argv[2] if len(sys.argv)>2 else 'motor_readback.json'))).write_text(json.dumps(r,indent=2,default=str),encoding='utf-8')
    a.release_desktop(close_projects=True,close_desktop=True)
print(json.dumps(dict(coil_count=len(r.get('coils',[])),coil0=r.get('coils',[None])[0],non_model=[c['name'] for c in r.get('coils',[]) if not c['is_model']],zero_area=[c['name'] for c in r.get('coils',[]) if not c['faces'] or min(f['area'] for f in c['faces'])<=0],unclassified=r.get('unclassified'))))
