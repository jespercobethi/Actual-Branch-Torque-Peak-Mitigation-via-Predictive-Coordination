from pathlib import Path
import os,json,hashlib,numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
root=Path(__file__).resolve().parents[1]
project=Path('E:/B_remaining_optimization_20261109_v4/em/direct_current_rk_preflight_v3/B4_rotating_loss.aedt')
sha=hashlib.sha256(project.read_bytes()).hexdigest()
app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
result=dict(project_sha256_before=sha,traces={})
try:
    for expression in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','SolidLoss(PM0_L)','InputCurrent(Direct_Coil00T)']:
        data=app.post.get_solution_data(expressions=expression,setup_sweep_name='Direct_BackwardEuler : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
        if data:
            t,v=data.get_expression_data(expression,convert_to_SI=True)
            result['traces'][expression]=dict(t=np.asarray(t).ravel().tolist(),v=np.asarray(v).ravel().tolist())
finally:app.release_desktop(close_projects=True,close_desktop=True)
result['project_sha256_after']=hashlib.sha256(project.read_bytes()).hexdigest()
(root/'em/direct_current_v3_failed_point_readback.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
