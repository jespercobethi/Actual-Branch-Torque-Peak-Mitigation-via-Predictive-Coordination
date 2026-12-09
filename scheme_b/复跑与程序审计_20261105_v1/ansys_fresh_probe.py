# -*- coding: utf-8 -*-
# Isolated API availability check. No electromagnetic field solve or motor design.
import sys, os, json, time, traceback
sys.path.append(r'E:\AnsysEM\v242\Win64')
sys.path.append(r'E:\AnsysEM\v242\Win64\PythonFiles\DesktopPlugin')
import ScriptEnv
base=os.path.dirname(os.path.abspath(__file__))
folder=os.path.join(base,'ansys_check')
if not os.path.isdir(folder): os.makedirs(folder)
r={'scope':'New isolated Desktop/API probe only; no motor geometry, windings, field solve, or thermal rating',
   'new_session':True,'solver_executed':False,'motor_model_completed':False,'license_failure_confirmed':False}
start=time.time();stage='initialize';initialized=False
try:
    ScriptEnv.InitializeNew(NonGraphical=True)
    initialized=True
    r['desktop_version']=str(oDesktop.GetVersion())
    stage='new_project';project=oDesktop.NewProject()
    stage='save_empty_project';project.SaveAs(os.path.join(folder,'fresh_interface_probe.aedt'),True)
    stage='insert_maxwell_2d'
    project.InsertDesign('Maxwell 2D','isolated_2d_probe','Magnetostatic','')
    design=project.GetActiveDesign()
    r['design_type']=str(design.GetDesignType());r['design_name']=str(design.GetName())
    r['designs']=[str(x) for x in project.GetTopDesignList()]
    stage='save_design';project.Save()
    r['status']='INTERFACE_PASS_ONLY'
except Exception as e:
    r['status']='INTERFACE_FAILED';r['failed_stage']=stage;r['error']=str(e);r['traceback']=traceback.format_exc()
    if initialized:
        try:r['desktop_messages']=[str(x) for x in oDesktop.GetMessages('','',0)]
        except Exception as e2:r['message_read_error']=str(e2)
finally:
    try:
        if initialized:ScriptEnv.Shutdown()
        r['shutdown']='completed'
    except Exception as e:r['shutdown_error']=str(e)
    r['elapsed_seconds']=time.time()-start
    with open(os.path.join(folder,'fresh_probe.json'),'w') as f:json.dump(r,f,ensure_ascii=True,indent=2)
print(r['status'])
