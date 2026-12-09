from pathlib import Path
import os,json,shutil,time,traceback,hashlib,numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1];source=Path('E:/B_remaining_optimization_20261109_v4/em/transient_losses_v4/B4_rotating_loss.aedt')
folder=Path('E:/B_remaining_optimization_20261109_v4/em/serial_short_probe');folder.mkdir(exist_ok=False);project=folder/source.name
before=hashlib.sha256(source.read_bytes()).hexdigest();shutil.copy2(source,project);assert hashlib.sha256(source.read_bytes()).hexdigest()==before
r=dict(status='PROBE_RUNNING',diagnostic_only=True,full_G2_acceptance=False,stop_s=.003,time_step_s=.001,cores=1,async_launch=True,declared_solver_timeout_s=180,source_project_sha256=before,running_v4_touched=False);app=None;start=time.time()
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    for name in list(app.setup_names):app.delete_setup(name)
    setup=app.create_setup('Probe3ms');setup.props['StopTime']='0.003s';setup.props['TimeStep']='0.001s';setup.props['SaveFieldsType']='None';assert setup.update();r['validation']=app.validate_simple();app.save_project()
    t=time.time();r['analyze_submission']=app.analyze_setup('Probe3ms',cores=1,tasks=1,blocking=False);assert r['analyze_submission']
    time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        (ROOT/'evidence/serial_probe_progress.json').write_text(json.dumps(dict(elapsed_s=time.time()-t,pid=app.odesktop.GetProcessID())),encoding='utf-8')
        if time.time()-t>180:
            r['stop_request']=str(app.desktop_class.stop_simulations(clean_stop=True));r['status']='DECLARED_SHORT_PROBE_TIMEOUT';break
        time.sleep(2)
    else:
        data=app.post.get_solution_data(expressions=['Moving1.Torque'],setup_sweep_name='Probe3ms : Transient',report_category='Transient');assert data
        x,y=data.get_expression_data('Moving1.Torque',convert_to_SI=True);r['times_s']=np.asarray(x).ravel().tolist();r['torque_Nm']=np.asarray(y).ravel().tolist();r['max_solved_time_s']=float(max(r['times_s']));r['status']='SERIAL_ASYNC_SHORT_PROBE_COMPLETE' if r['max_solved_time_s']>=.003-1e-10 else 'SHORT_PROBE_INCOMPLETE'
    r['solve_elapsed_s']=time.time()-t
except Exception as e:r.update(status='SHORT_PROBE_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception:pass
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception:pass
    r['elapsed_s']=time.time()-start;(ROOT/'em/serial_probe_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ['vendor_messages','traceback']},ensure_ascii=True,indent=2))
