from pathlib import Path
import os,json,shutil,time,traceback,math,numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1];source=Path('E:/B_remaining_optimization_20261109_v4/em/transient_losses_v5_serial/B4_rotating_loss.aedt')
folder=source.parent.parent/'rk3_excitation_preflight';folder.mkdir(exist_ok=False);project=folder/source.name;shutil.copy2(source,project)
dq=json.loads((ROOT/'em/dq_map_receipt.json').read_text(encoding='utf-8'));angle=math.atan2(dq['axes']['q'][1],dq['axes']['q'][0])
previous=json.loads((ROOT/'em/transient_loss_receipt_v5.json').read_text(encoding='utf-8'));Ra=previous['plan']['phase_R20_active_ohm']
r=dict(status='RUNNING_BINDING_PREFLIGHT',diagnostic_only=True,physical_current_phase_peak_A=80,cores=1,solver_budget_s=300,
    rejected_prior_load_labels=['B4_Q80_TimeCoarse','B4_Q80_TimeFine'],rejection_reason='MS-to-transient conversion reset windingCurrent to0mA; setting a design amplitude variable did not reconnect it',
    prior_no_load_solve_remains_valid=True,full_G2_acceptance=False);app=None;start=time.time()
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    app['B4_Ipk']='80A';app['B4_fe']='10Hz';app['B4_thetaq']=f'{angle:.16g}rad';r['winding_readback']={}
    for ph,shift in zip('ABC',['','-120deg','+120deg']):
        b=next(b for b in app.boundaries if b.name=='Phase'+ph);expression=f'B4_Ipk*cos(2*pi*B4_fe*time+B4_thetaq{shift})'
        b.props['Type']='Current';b.props['IsSolid']=False;b.props['Current']=expression;b.props['Resistance']='0ohm';b.props['Inductance']='0H';assert b.update()
        r['winding_readback'][b.name]=dict(Current=str(b.props['Current']),Resistance=str(b.props['Resistance']),IsSolid=bool(b.props['IsSolid']));assert 'B4_Ipk' in str(b.props['Current'])
    for name in list(app.setup_names):app.delete_setup(name)
    setup=app.create_setup('Binding3ms');setup.props['TimeIntegrationMethod']='RungeKutta';r['time_integration_method_requested']='RungeKutta';setup.props['StopTime']='0.003s';setup.props['TimeStep']='0.001s';setup.props['SaveFieldsType']='None';setup.props['OutputPerObjectSolidLoss']=True;assert setup.update();assert app.validate_simple()==1;app.save_project()
    begin=time.time();assert app.analyze_setup('Binding3ms',cores=1,tasks=1,blocking=False);time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        (ROOT/'evidence/rk3_preflight_progress.json').write_text(json.dumps(dict(elapsed_s=time.time()-begin)),encoding='utf-8')
        if time.time()-begin>300:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared excitation preflight timeout')
        time.sleep(2)
    r['solve_elapsed_s']=time.time()-begin;r['phase_current_checks']={}
    for ph,shift in zip('ABC',[0,-2*math.pi/3,2*math.pi/3]):
        expr=f'InputCurrent(Phase{ph})';data=app.post.get_solution_data(expressions=expr,setup_sweep_name='Binding3ms : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data
        t,i=data.get_expression_data(expr,convert_to_SI=True);t=np.asarray(t).ravel();i=np.asarray(i).ravel();expected=80*np.cos(2*math.pi*10*t+angle+shift)
        difference=float(abs(i-expected).max());assert t[-1]>=.003-1e-9 and difference<1e-5,(ph,difference)
        r['phase_current_checks'][ph]=dict(maximum_difference_A=difference,actual_A=i.tolist(),expected_A=expected.tolist())
    data=app.post.get_solution_data(expressions='StrandedLoss',setup_sweep_name='Binding3ms : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data
    t,v=data.get_expression_data('StrandedLoss',convert_to_SI=True);loss=float(np.mean(np.ravel(v)));r['FE_active_copper_loss_W']=loss;r['geometry_active_copper_loss_W']=1.5*Ra*80**2;r['active_R_relative_difference']=abs(loss/r['geometry_active_copper_loss_W']-1);assert r['active_R_relative_difference']<=.05
    data=app.post.get_solution_data(expressions='Moving1.Torque',setup_sweep_name='Binding3ms : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data
    _,v=data.get_expression_data('Moving1.Torque',convert_to_SI=True);r['torque_Nm']=np.asarray(v).ravel().tolist();assert max(abs(np.ravel(v)))>1
    r['status']='PASS_RK3_CURRENT_AND_RESISTANCE_PREFLIGHT'
except Exception as e:r.update(status='RK3_EXCITATION_PREFLIGHT_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception:pass
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception:pass
    r['elapsed_s']=time.time()-start;(ROOT/'em/rk3_preflight_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ['vendor_messages','traceback']},ensure_ascii=True,indent=2))
if r['status'].startswith('RK3_EXCITATION_'):raise SystemExit(1)
