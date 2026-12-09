"""Isolated diagnostic: equivalent prescribed coil MMF without circuit windings.

Maxwell 2024.2 explicitly falls back to BE when RK is requested with windings.
Test the representation first; no long solve or acceptance from an unmatched model.
"""
from pathlib import Path
import os,json,shutil,sys,time,traceback,re,math
import numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
PREV=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
sys.path.insert(0,str(PREV/'em'))
from motor_geometry import build_geometry
folder=Path('E:/B_remaining_optimization_20261109_v4/em/direct_current_rk_preflight_v2');folder.mkdir(exist_ok=False)
source=folder.parent/'excitation_binding_preflight/B4_rotating_loss.aedt';project=folder/source.name;shutil.copy2(source,project)
config=json.loads((PREV/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'))
geometry=build_geometry(config)
original=json.loads((ROOT/'em/excitation_preflight_receipt.json').read_text(encoding='utf-8'))
receipt=dict(status='RUNNING',diagnostic_only=True,project=str(project),acceptance=False,points=[])
app=None;start=time.time()
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    receipt['original_boundaries']={b.name:dict(b.props) for b in app.boundaries}
    for b in list(app.boundaries):
        if b.type=='Winding':assert b.delete()
    for b in list(app.boundaries):
        if b.type=='Coil':assert b.delete()
    assert not any(b.type in ['Winding','Coil'] for b in app.boundaries)
    receipt['currents']=[]
    for coil in geometry['coils']:
        shift={'A':'','B':'-120deg','C':'+120deg'}[coil['phase']]
        expression=f"{coil['turns']}*B4_Ipk*cos(2*pi*B4_fe*time+B4_thetaq{shift})"
        b=app.assign_current(coil['name'],amplitude=expression,swap_direction=coil['polarity']>0,name='Direct_'+coil['name'])
        assert b
        receipt['currents'].append(dict(coil=coil['name'],name=b.name,expression=expression,positive=coil['polarity']>0))
    app.eddy_effects_on([c['name'] for c in geometry['coils']],False)
    for name in list(app.setup_names):app.delete_setup(name)
    for method in ['BackwardEuler','RungeKutta']:
        name='Direct_'+method
        app.oanalysis.InsertSetup('Transient',['NAME:'+name,'Enabled:=',True,'NonlinearSolverResidual:=','0.005','TimeIntegrationMethod:=',method,'StopTime:=','0.003s','TimeStep:=','0.001s','OutputPerObjectCoreLoss:=',True,'OutputPerObjectSolidLoss:=',True,'SaveFieldsType:=','None'])
        app.save_project();serialized=project.read_text(encoding='utf-8',errors='replace');block=serialized[serialized.index("$begin '"+name+"'"):]
        enum=re.search(r'TimeIntegrationMethod=([^\r\n]+)',block).group(1)
        row=dict(method=method,actual_serialized_enum=enum,traces={})
        if method=='RungeKutta':assert enum!='0','RK silently reverted to BE; abort diagnostic'
        assert app.validate_simple()==1
        begin=time.time();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
        while app.desktop_class.are_there_simulations_running:
            if time.time()-begin>300:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared5min diagnostic budget')
            time.sleep(2)
        row['solver_elapsed_s']=time.time()-begin
        for expression in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','SolidLoss(PM0_L)','InputCurrent(Direct_Coil00T)']:
            data=app.post.get_solution_data(expressions=expression,setup_sweep_name=name+' : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
            if not data:continue
            t,v=data.get_expression_data(expression,convert_to_SI=True)
            row['traces'][expression]=dict(t=np.asarray(t).ravel().tolist(),v=np.asarray(v).ravel().tolist())
        assert 'Moving1.Torque' in row['traces']
        if method=='BackwardEuler':
            row['original_winding_torque_max_difference_Nm']=float(abs(np.asarray(row['traces']['Moving1.Torque']['v'])-original['torque_Nm']).max())
            assert row['original_winding_torque_max_difference_Nm']<.02,'Prescribed-current MMF representation did not match winding model'
        receipt['points'].append(row)
    receipt['status']='DIRECT_CURRENT_RK_DIAGNOSTIC_COMPLETE'
except Exception as e:receipt.update(status='DIAGNOSTIC_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:receipt['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.save_project();app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:receipt['release_error']=str(e)
    receipt['elapsed_s']=time.time()-start
    (ROOT/'em/direct_current_rk_preflight_v2.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k not in ['currents','original_boundaries','vendor_messages']},ensure_ascii=True,indent=2))
if receipt['status']=='DIAGNOSTIC_FAILED':raise SystemExit(1)
