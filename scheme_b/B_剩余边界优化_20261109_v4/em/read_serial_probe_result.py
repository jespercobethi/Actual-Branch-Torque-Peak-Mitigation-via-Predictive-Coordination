from pathlib import Path
import os,json,shutil,traceback,numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1];src=Path('E:/B_remaining_optimization_20261109_v4/em/serial_short_probe/B4_rotating_loss.aedt');folder=src.parent.parent/'serial_probe_post_readback';folder.mkdir(exist_ok=False);project=folder/src.name
shutil.copy2(src,project);shutil.copytree(src.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'),ignore=shutil.ignore_patterns('*.semaphore','*.lock'))
r=dict(status='POSTPROCESSING_COMPLETED_SHORT_PROBE',no_resimulation=True);app=None
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    r['setups']=app.setup_names;r['traces']=[]
    for expr in ['Moving1.Torque','RotorTorque.Torque','InputCurrent(PhaseA)','FluxLinkage(PhaseA)']:
        data=app.post.get_solution_data(expressions=expr,setup_sweep_name='Probe3ms : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
        if data:
            x,y=data.get_expression_data(expr,convert_to_SI=True);r['traces'].append(dict(expression=expr,time_s=np.asarray(x).ravel().tolist(),values=np.asarray(y).ravel().tolist()))
    r['status']='SHORT_PROBE_TIME_AXIS_READBACK_PASS' if r['traces'] else 'SHORT_PROBE_NO_REPORTABLE_DATA'
except Exception as e:r.update(status='SHORT_PROBE_POST_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.release_desktop(close_projects=True,close_desktop=True)
        except Exception:pass
    (ROOT/'em/serial_probe_post_readback.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ['vendor_messages','traceback']},indent=2))
