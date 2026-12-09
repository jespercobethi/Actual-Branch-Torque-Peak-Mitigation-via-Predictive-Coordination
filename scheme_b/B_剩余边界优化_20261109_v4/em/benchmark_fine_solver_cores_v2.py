"""Finite, fine-mesh1/4core diagnostic; no loss-convergence acceptance here."""
from pathlib import Path
import os,json,math,shutil,time,traceback
import numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
root=Path(__file__).resolve().parents[1]
folder=Path('E:/B_remaining_optimization_20261109_v4/em/fine_core_benchmark_v2');folder.mkdir(exist_ok=False)
source=folder.parent/'excitation_binding_preflight/B4_rotating_loss.aedt';project=folder/source.name;shutil.copy2(source,project)
plan=dict(status='DECLARED_BEFORE_FINEMESH_CORE_BENCHMARK',mesh=dict(steel_mm=2,gap_mm=.2,band_segments=1200),stop_s=.003,dt_s=.0005,
    sequence=[dict(name='Prime1',cores=1,timing_used=False),dict(name='Measure4',cores=4,timing_used=True),dict(name='Measure1',cores=1,timing_used=True)],
    per_solve_budget_s=600,choice='Use4only if actual currents/R checks pass, max torque trace difference<=0.02Nm, and measured4solve is faster than measured1. No change to physical/resource model or acceptance thresholds.')
(root/'config/fine_solver_core_benchmark_v2.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
receipt=dict(status='RUNNING',project=str(project),plan=plan,points=[],formal_G2_acceptance=False);app=None;start=time.time()
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    meshes={m.name:m for m in app.mesh.meshoperations};meshes['MotorLength'].props['MaxLength']='2mm';meshes['MotorLength'].update();meshes['AirgapLength'].props['MaxLength']='.2mm';meshes['AirgapLength'].update();app['B4_BandN']='1200';app['B4_Ipk']='80A'
    for name in list(app.setup_names):app.delete_setup(name)
    for item in plan['sequence']:
        setup=app.create_setup(item['name']);setup.props['StopTime']='.003s';setup.props['TimeStep']='.0005s';setup.props['SaveFieldsType']='None';setup.props['OutputError']=True;setup.props['OutputPerObjectSolidLoss']=True;assert setup.update();app.save_project();assert app.validate_simple()==1
        begin=time.time();assert app.analyze_setup(item['name'],cores=item['cores'],tasks=1,blocking=False);time.sleep(2)
        while app.desktop_class.are_there_simulations_running:
            elapsed=time.time()-begin
            (root/'evidence/fine_solver_core_progress_v2.json').write_text(json.dumps(dict(stage=item['name'],elapsed_s=elapsed)),encoding='utf-8')
            if elapsed>600:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared10min short-case budget')
            time.sleep(5)
        result=dict(item,solver_elapsed_s=time.time()-begin,traces={})
        for expression in ['Moving1.Torque','InputCurrent(PhaseA)','StrandedLoss']:
            data=app.post.get_solution_data(expressions=expression,setup_sweep_name=item['name']+' : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data
            t,v=data.get_expression_data(expression,convert_to_SI=True);result['traces'][expression]=dict(t=np.asarray(t).ravel().tolist(),v=np.asarray(v).ravel().tolist())
        assert result['traces']['Moving1.Torque']['t'][-1]>=.003-1e-9
        expected=1.5*json.loads((root/'em/verified_loaded_receipt_v6.json').read_text(encoding='utf-8'))['plan']['phase_R20_active_ohm']*80**2
        assert max(abs(np.asarray(result['traces']['StrandedLoss']['v'])/expected-1))<.05
        receipt['points'].append(result)
    one=next(p for p in receipt['points'] if p['name']=='Measure1');four=next(p for p in receipt['points'] if p['name']=='Measure4')
    difference=float(np.max(np.abs(np.asarray(one['traces']['Moving1.Torque']['v'])-np.asarray(four['traces']['Moving1.Torque']['v']))));assert difference<=.02
    np.testing.assert_allclose(one['traces']['InputCurrent(PhaseA)']['v'],four['traces']['InputCurrent(PhaseA)']['v'],rtol=0,atol=1e-5)
    receipt.update(status='FINE_MESH_CORE_DIAGNOSTIC_COMPLETE',max_torque_difference_Nm=difference,measured_speedup=four['solver_elapsed_s'] and one['solver_elapsed_s']/four['solver_elapsed_s'],selected_cores=4 if four['solver_elapsed_s']<one['solver_elapsed_s'] else 1)
except Exception as e:receipt.update(status='FINE_CORE_DIAGNOSTIC_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:receipt['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.save_project();app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:receipt['release_error']=str(e)
    receipt['elapsed_s']=time.time()-start;(root/'em/fine_solver_core_benchmark_v2.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k not in ['points','vendor_messages','plan']},indent=2))
if receipt['status']=='FINE_CORE_DIAGNOSTIC_FAILED':raise SystemExit(1)
