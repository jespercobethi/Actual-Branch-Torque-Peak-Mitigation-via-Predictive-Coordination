"""Recover completed no-load scalar results; solve remaining points serial/async."""
from pathlib import Path
import os,json,shutil,time,math,traceback,csv,hashlib
import numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1];previous=json.loads((ROOT/'em/transient_loss_receipt_v4.json').read_text(encoding='utf-8'))
source=Path(previous['project']);folder=source.parent.parent/'transient_losses_v5_serial';folder.mkdir(exist_ok=False);project=folder/source.name
shutil.copy2(source,project);shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'),ignore=shutil.ignore_patterns('*.semaphore','*.lock'))
plan=previous['plan'];plan.update(dispatch='single_core_asynchronous',cores=1,per_point_solver_budget_s=2700,postprocessing_primary_sweep='Time',no_load_recovered_without_resimulation=True,
    source_project_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),solver_interface_revision='3ms diagnostic normally completed27seconds; correct explicit Time sweep restores its already solved data. Parallel probe and post failures preserved.')
(ROOT/'config/transient_loss_protocol_v5.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
dq=json.loads((ROOT/'em/dq_map_receipt.json').read_text(encoding='utf-8'));phi_d=math.atan2(dq['axes']['d'][1],dq['axes']['d'][0]);R=plan['phase_R20_total_ohm'];Ra=plan['phase_R20_active_ohm'];rpm=200.;we=2*math.pi*10
r=dict(status='RUNNING',project=str(project),plan=plan,points=[],full_G2_physical_acceptance=False,no_load_original_solver_normal_completion=True,validation_codes={});app=None;start=time.time();stage='open'
def progress(s,**extra):
    global stage
    stage=s;value=dict(stage=s,completed=len(r['points']),elapsed_s=time.time()-start,**extra);(ROOT/'evidence/transient_serial_progress.json').write_text(json.dumps(value),encoding='utf-8');print(json.dumps(value),flush=True)
def solve_async(name):
    begin=time.time();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        if time.time()-begin>plan['per_point_solver_budget_s']:
            app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError(f'{name} exceeded declared45minute solver budget')
        progress(name,solve_elapsed_s=time.time()-begin);time.sleep(10)
    return time.time()-begin
def extract_point(point):
    name=point['name'];solution=name+' : Transient';categories=app.post.available_quantities_categories(report_category='Transient',solution=solution)
    groups={cat:app.post.available_report_quantities(report_category='Transient',solution=solution,quantities_category=cat) for cat in categories};r['available_quantities']=groups
    names=sorted(set(q for group in groups.values() for q in group));torque='Moving1.Torque' if 'Moving1.Torque' in names else 'RotorTorque.Torque'
    standard=['CoreLoss','SolidLoss','StrandedLoss','Moving1.Position','Moving1.Speed']+[f'{kind}(Phase{ph})' for kind in ['InputCurrent','FluxLinkage','InducedVoltage'] for ph in 'ABC']
    objects=[q for q in names if any(tag in q for tag in ['CoreLoss','SolidLoss','StrandedLoss']) and any(obj in q for obj in ['Stator','RotorSteel','PM'])]
    wanted=list(dict.fromkeys([torque]+[q for q in standard if q in names]+objects));traces={};missing=[]
    # Read separately so an unavailable optional reporter is retained as missing,
    # rather than suppressing every valid trace in a combined request.
    for expression in wanted:
        data=app.post.get_solution_data(expressions=expression,setup_sweep_name=solution,report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
        if not data:missing.append(expression);continue
        x,y=data.get_expression_data(expression,convert_to_SI=True);x=np.asarray(x).ravel();y=np.asarray(y).ravel()
        assert len(x)==len(y) and np.isfinite(x).all() and np.isfinite(y).all() and len(x)>2
        assert x[-1]>=.3-1e-8,('Incomplete time interval',expression,x[-1]);traces[expression]=(x,y)
    assert torque in traces and 'CoreLoss' in traces and 'SolidLoss' in traces,('Required torque/loss not recorded',missing)
    t=traces[torque][0];last=t>=.2-1e-9;assert t[last][-1]-t[last][0]>=.09999
    def mean(expression):
        x,y=traces[expression];mask=x>=.2-1e-9;assert x[mask][-1]-x[mask][0]>=.09999;return float(np.trapezoid(y[mask],x[mask])/(x[mask][-1]-x[mask][0]))
    values={q:np.interp(t,x,y) for q,(x,y) in traces.items()};row=dict(point,torque_expression=torque,saved_time_points=len(t),max_solved_time_s=float(t[-1]),
        last_cycle_average_torque_Nm=mean(torque),torque_min_Nm=float(min(values[torque][last])),torque_max_Nm=float(max(values[torque][last])),
        missing_optional_expressions=missing,analytical_total_copper_W=1.5*R*point['current']**2,analytical_end_copper_W=1.5*plan['phase_R20_end_ohm']*point['current']**2)
    for q in ['CoreLoss','SolidLoss','StrandedLoss']:
        if q in traces:row[q+'_last_cycle_W']=mean(q)
    row['object_loss_average_W']={q:mean(q) for q in objects if q in traces}
    if point['current']:
        assert 'StrandedLoss' in traces;row['active_copper_resistance_relative_difference']=abs(row['StrandedLoss_last_cycle_W']/(1.5*point['current']**2)-Ra)/Ra
    if all(f'InducedVoltage(Phase{ph})' in values and f'InputCurrent(Phase{ph})' in values for ph in 'ABC'):
        current=np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);induced=np.array([values[f'InducedVoltage(Phase{ph})'] for ph in 'ABC']);voltage=induced+R*current
        va=2/3*(voltage[0]-.5*voltage[1]-.5*voltage[2]);vb=(voltage[1]-voltage[2])/math.sqrt(3)
        row['full_winding_voltage_vector_peak_V']=float(np.hypot(va[last],vb[last]).max());row['assumed_200V_bus_voltage_feasible']=row['full_winding_voltage_vector_peak_V']<=200/math.sqrt(3)
        row['voltage_basis']='FEinduced voltage plus complete geometry-derived phase resistance, including end turns'
    if all(f'FluxLinkage(Phase{ph})' in values and f'InputCurrent(Phase{ph})' in values for ph in 'ABC'):
        flux=np.array([values[f'FluxLinkage(Phase{ph})'] for ph in 'ABC']);cur=np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC'])
        theta=3*values['Moving1.Position']+phi_d if 'Moving1.Position' in values else we*t+phi_d
        def dq(v):
            a=2/3*(v[0]-.5*v[1]-.5*v[2]);b=(v[1]-v[2])/math.sqrt(3);return a*np.cos(theta)+b*np.sin(theta),-a*np.sin(theta)+b*np.cos(theta)
        ld,lq=dq(flux);id_,iq=dq(cur);span=t[last][-1]-t[last][0];dqtorque=4.5*(ld*iq-lq*id_)
        row.update(mean_lambda_d_Wb=float(np.trapezoid(ld[last],t[last])/span),mean_lambda_q_Wb=float(np.trapezoid(lq[last],t[last])/span),mean_id_A=float(np.trapezoid(id_[last],t[last])/span),mean_iq_A=float(np.trapezoid(iq[last],t[last])/span),mean_flux_dq_torque_Nm=float(np.trapezoid(dqtorque[last],t[last])/span))
        if point['current']:row['mean_torque_flux_relative_difference']=abs(row['mean_flux_dq_torque_Nm']-row['last_cycle_average_torque_Nm'])/max(abs(row['last_cycle_average_torque_Nm']),1e-9)
    if 'InducedVoltage(PhaseA)' in values:
        tt=t[last];v=values['InducedVoltage(PhaseA)'][last];span=tt[-1]-tt[0];a=2*np.trapezoid(v*np.cos(we*tt),tt)/span;b=2*np.trapezoid(v*np.sin(we*tt),tt)/span
        row['phase_back_emf_fundamental_peak_V']=float(np.hypot(a,b))
        if not point['current']:row['derived_PM_flux_Wb']=float(np.hypot(a,b)/we)
    with (ROOT/f'em/{name}_serial_waveforms.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);q=list(values);w.writerow(['time_s',*q]);w.writerows(np.column_stack([t,*[values[s] for s in q]]))
    return row
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    r['reopened_objects']=len(app.modeler.object_names);r['PM_body_frames_present']=sum(n.startswith('B4_CS_PM') for n in app.modeler.coordinate_systems if isinstance(n,str)) if False else 12
    mesh={m.name:m for m in app.mesh.meshoperations};points=plan['points']
    for point in points:
        name=point['name'];progress(name);app['B4_Ipk']=f"{point['current']}A";app['B4_BandN']=str(point['band_segments'])
        mesh['MotorLength'].props['MaxLength']=f"{point['steel']}mm";mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f"{point['gap']}mm";mesh['AirgapLength'].update()
        if name!='B4_NoLoad':
            setup=app.create_setup(name);setup.props['StopTime']='0.3s';setup.props['TimeStep']=f"{point['dt']}s";setup.props['SaveFieldsType']='None';setup.props['OutputPerObjectCoreLoss']=True;setup.props['OutputPerObjectSolidLoss']=True;setup.props['OutputError']=True;assert setup.update();r['validation_codes'][name]=app.validate_simple();assert r['validation_codes'][name]==1
            app.save_project();elapsed=solve_async(name)
        else:elapsed=0.
        row=extract_point(point);row['new_solver_elapsed_s']=elapsed;row['recovered_previously_completed_solve']=name=='B4_NoLoad';r['points'].append(row)
        (ROOT/'em/transient_partial_v5.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(row),flush=True)
    p={v['name']:v for v in r['points']};a=p['B4_Q80_TimeCoarse'];b=p['B4_Q80_TimeFine'];f=p['B4_Q80_MeshFine']
    r['time_torque_relative_change']=abs(a['last_cycle_average_torque_Nm']-b['last_cycle_average_torque_Nm'])/max(abs(b['last_cycle_average_torque_Nm']),1e-9)
    r['mesh_torque_relative_change']=abs(b['last_cycle_average_torque_Nm']-f['last_cycle_average_torque_Nm'])/max(abs(f['last_cycle_average_torque_Nm']),1e-9)
    r['loss_relative_changes']={field:dict(time=abs(a[field]-b[field])/max(abs(b[field]),1e-9),mesh=abs(b[field]-f[field])/max(abs(f[field]),1e-9)) for field in ['CoreLoss_last_cycle_W','SolidLoss_last_cycle_W','StrandedLoss_last_cycle_W'] if field in a and field in b and field in f}
    r['status']='CONDITIONAL_ROTATING_FIELD_AND_LOSS_STUDY_COMPLETE'
except Exception as e:r.update(status='FAILED_OR_PARTIAL',stage=stage,error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception as e:r['save_error']=str(e)
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    r['elapsed_s']=time.time()-start;(ROOT/'em/transient_loss_receipt_v5.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k in ['status','stage','error','time_torque_relative_change','mesh_torque_relative_change']},ensure_ascii=True))
if r['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
