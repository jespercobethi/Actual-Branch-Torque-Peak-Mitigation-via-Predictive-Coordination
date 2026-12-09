# -*- coding: utf-8 -*-
# Isolated non-graphical Desktop startup only; no existing user project is touched.
import sys, os, json, time, traceback
sys.path.append(r"E:\AnsysEM\v242\Win64")
sys.path.append(r"E:\AnsysEM\v242\Win64\PythonFiles\DesktopPlugin")
import ScriptEnv
root=u"D:/三电机设计与实际支路峰值约束/week2_20261025_v1"
result={"scope":"Separate non-graphical Desktop/API probe, not a field solve or motor parameter extraction",
        "new_session":True,"solver_executed":False,"license_for_maxwell_solver_verified":False}
start=time.time()
try:
    ScriptEnv.InitializeNew(NonGraphical=True)
    result["desktop_version"]=str(oDesktop.GetVersion())
    project=oDesktop.NewProject()
    project.SaveAs(os.path.join(root,"evidence","week2_interface_probe.aedt"),True)
    project.InsertDesign("Maxwell 2D","week2_interface_probe","Magnetostatic","")
    result["design_type"]=str(project.GetActiveDesign().GetDesignType())
    result["status"]="INTERFACE_PASS"
except Exception as exc:
    result["status"]="INTERFACE_FAILED"
    result["error_type"]=str(type(exc))
    result["error"]=str(exc)
    try:
        result["desktop_messages"]=[str(x) for x in oDesktop.GetMessages("","",0)]
    except Exception as message_error:
        result["message_read_error"]=str(message_error)
finally:
    result["elapsed_seconds"]=time.time()-start
    try:
        ScriptEnv.Shutdown()
        result["shutdown"]="completed"
    except Exception as exc:
        result["shutdown"]="failed: "+str(exc)
    with open(os.path.join(root,"evidence","maxwell_interface_probe_attempt02.json"),"w") as f:
        json.dump(result,f,ensure_ascii=True,indent=2)
print(result["status"])

