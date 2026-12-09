"""Read native solver properties and test supported RK spellings on an isolated copy.

No solve; never edits any running or frozen project.
"""
from pathlib import Path
import os,json,shutil,re,time,traceback
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
folder=Path('E:/B_remaining_optimization_20261109_v4/em/integration_setting_probe')
folder.mkdir(exist_ok=False)
source=folder.parent/'rk3_excitation_preflight/B4_rotating_loss.aedt'
project=folder/source.name;shutil.copy2(source,project)
receipt=dict(status='RUNNING',source=str(source),project=str(project),tests=[])
app=None;started=time.time()
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    node=app.odesign.GetChildObject('Analysis').GetChildObject('Binding3ms')
    def readback():
        app.save_project()
        text=project.read_text(encoding='utf-8',errors='replace')
        block=text[text.index("$begin 'Binding3ms'"):]
        return dict(properties={str(p):str(node.GetPropValue(p)) for p in node.GetPropNames()},serialized_enum=re.search(r'TimeIntegrationMethod=([^\r\n]+)',block).group(1))
    receipt['before']=readback()
    for value in ['RungeKutta','Runge-Kutta','BackwardEuler']:
        row=dict(channel='native_EditSetup',requested=value)
        try:
            app.oanalysis.EditSetup('Binding3ms',['NAME:Binding3ms','Enabled:=',True,'NonlinearSolverResidual:=','0.005','TimeIntegrationMethod:=',value,'StopTime:=','0.003s','TimeStep:=','0.001s','SaveFieldsType:=','None'])
            row.update(readback())
        except Exception as e:row['error']=str(e)
        receipt['tests'].append(row)
    names=list(node.GetPropNames())
    for name in names:
        if 'integration' in name.lower():
            for value in ['Runge-Kutta','RungeKutta']:
                row=dict(channel='native_OO_SetPropValue',property=name,requested=value)
                try:row['returned']=str(node.SetPropValue(name,value));row.update(readback())
                except Exception as e:row['error']=str(e)
                receipt['tests'].append(row)
    receipt['status']='SETTING_PROBE_COMPLETE_NO_SOLVE'
except Exception as e:receipt.update(status='PROBE_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:receipt['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:receipt['release_error']=str(e)
    receipt['elapsed_s']=time.time()-started
    (ROOT/'em/integration_setting_probe.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(receipt,ensure_ascii=True,indent=2))
if receipt['status']=='PROBE_FAILED':raise SystemExit(1)
