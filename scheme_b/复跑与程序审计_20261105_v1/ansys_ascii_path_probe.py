# -*- coding: utf-8 -*-
# Controlled path diagnostic after the first probe: empty 2D design only.
import sys,os,json,time,traceback
sys.path.append(r'E:\AnsysEM\v242\Win64')
sys.path.append(r'E:\AnsysEM\v242\Win64\PythonFiles\DesktopPlugin')
import ScriptEnv
base=os.path.dirname(os.path.abspath(__file__))
folder=r'E:\B_motor_probe_20261105_v1'
if os.path.exists(folder): raise RuntimeError('Refuse overwrite: independent probe path exists')
os.makedirs(folder)
r={'scope':'Controlled ASCII output path test; independent empty Maxwell 2D design, no motor or field solve',
   'changed_factor':'ASCII output directory instead of Unicode B project path',
   'output_directory':folder,'solver_executed':False,'motor_model_completed':False,'license_failure_confirmed':False}
start=time.time();stage='initialize';initialized=False
try:
    ScriptEnv.InitializeNew(NonGraphical=True);initialized=True
    r['desktop_version']=str(oDesktop.GetVersion());stage='new_project';project=oDesktop.NewProject()
    stage='save_empty_project';project.SaveAs(os.path.join(folder,'ascii_interface_probe.aedt'),True)
    stage='insert_maxwell_2d';project.InsertDesign('Maxwell 2D','isolated_2d_probe','Magnetostatic','')
    design=project.GetActiveDesign();r['design_type']=str(design.GetDesignType());r['design_name']=str(design.GetName())
    stage='save_design';project.Save()
    r['status']='INTERFACE_PASS_ONLY'
except Exception as e:
    r['status']='INTERFACE_FAILED';r['failed_stage']=stage;r['error']=str(e);r['traceback']=traceback.format_exc()
finally:
    try:
        if initialized:ScriptEnv.Shutdown()
        r['shutdown']='completed'
    except Exception as e:r['shutdown_error']=str(e)
    r['elapsed_seconds']=time.time()-start
    with open(os.path.join(base,'ansys_check','ascii_path_probe.json'),'w') as f:json.dump(r,f,ensure_ascii=True,indent=2)
print(r['status'])
