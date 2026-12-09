# -*- coding: utf-8 -*-
import sys,os,json,time,hashlib,traceback
sys.path.append(r'E:\AnsysEM\v242\Win64')
sys.path.append(r'E:\AnsysEM\v242\Win64\PythonFiles\DesktopPlugin')
import ScriptEnv
action=sys.argv[1];project_path=os.path.abspath(sys.argv[2]);receipt=os.path.abspath(sys.argv[3])
r={'action':action,'project':project_path,'new_session':True,'solver_executed':False,
   'scope':'G0 environment empty-design create/save/reopen only; not a motor model or license solve verification'}
initialized=False;stage='initialize';started=time.time()
try:
    ScriptEnv.InitializeNew(NonGraphical=True);initialized=True
    r['desktop_version']=str(oDesktop.GetVersion())
    if action=='create':
        if os.path.exists(project_path):raise RuntimeError('Refuse to overwrite project')
        folder=os.path.dirname(project_path)
        if not os.path.isdir(folder):os.makedirs(folder)
        stage='new_project';p=oDesktop.NewProject()
        stage='save_empty';p.SaveAs(project_path,True)
        stage='insert_design';p.InsertDesign('Maxwell 2D','g0_empty_design','Magnetostatic','')
        stage='save_design';p.Save()
    elif action=='readback':
        stage='open_saved';p=oDesktop.OpenProject(project_path)
    else:raise RuntimeError('Unknown action')
    stage='object_readback';r['designs']=[str(x) for x in p.GetTopDesignList()]
    d=p.SetActiveDesign('g0_empty_design');r['design_type']=str(d.GetDesignType())
    ed=d.SetActiveEditor('3D Modeler')
    r['sheets']=[str(x) for x in ed.GetObjectsInGroup('Sheets')]
    r['solids']=[str(x) for x in ed.GetObjectsInGroup('Solids')]
    r['setups']=[str(x) for x in d.GetModule('AnalysisSetup').GetSetups()]
    assert len(r['designs'])==1 and r['design_type']=='Maxwell 2D'
    assert len(r['sheets'])==0 and len(r['solids'])==0 and len(r['setups'])==0
    r['status']='PASS'
except Exception as e:
    r['status']='FAILED';r['failed_stage']=stage;r['error']=str(e);r['traceback']=traceback.format_exc()
finally:
    try:
        if initialized:ScriptEnv.Shutdown()
        r['shutdown']='completed'
    except Exception as e:r['shutdown_error']=str(e)
    r['elapsed_seconds']=time.time()-started
    if os.path.isfile(project_path):
        r['project_bytes']=os.path.getsize(project_path)
        r['project_sha256']=hashlib.sha256(open(project_path,'rb').read()).hexdigest()
    with open(receipt,'w') as f:json.dump(r,f,ensure_ascii=True,indent=2)
print(r['status'])
if r['status']!='PASS':sys.exit(1)
