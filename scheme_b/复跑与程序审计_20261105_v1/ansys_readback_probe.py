# -*- coding: utf-8 -*-
import sys,os,json,traceback
sys.path.append(r'E:\AnsysEM\v242\Win64')
sys.path.append(r'E:\AnsysEM\v242\Win64\PythonFiles\DesktopPlugin')
import ScriptEnv
base=os.path.dirname(os.path.abspath(__file__))
path=r'E:\B_motor_probe_20261105_v1\ascii_interface_probe.aedt'
r={'project':path,'scope':'Readback of newly saved empty probe only; no solve'}
initialized=False
try:
    ScriptEnv.InitializeNew(NonGraphical=True);initialized=True
    p=oDesktop.OpenProject(path)
    r['designs']=[str(x) for x in p.GetTopDesignList()]
    d=p.SetActiveDesign('isolated_2d_probe')
    r['design_type']=str(d.GetDesignType());ed=d.SetActiveEditor('3D Modeler')
    r['sheets']=[str(x) for x in ed.GetObjectsInGroup('Sheets')]
    r['solids']=[str(x) for x in ed.GetObjectsInGroup('Solids')]
    r['setups']=[str(x) for x in d.GetModule('AnalysisSetup').GetSetups()]
    r['status']='READBACK_PASS';r['motor_model_completed']=False
except Exception as e:
    r['status']='READBACK_FAILED';r['error']=str(e);r['traceback']=traceback.format_exc()
finally:
    if initialized:ScriptEnv.Shutdown()
    with open(os.path.join(base,'ansys_check','ascii_readback.json'),'w') as f:json.dump(r,f,ensure_ascii=True,indent=2)
print(r['status'])
