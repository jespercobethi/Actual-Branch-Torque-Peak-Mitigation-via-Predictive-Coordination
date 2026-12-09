"""New native zero-speed sector / full-circle same-angle method comparison.

Every point owns its own project and native result. No old project is opened.
"""
import csv
import math
from pathlib import Path
import shutil
import sys
import time
import traceback
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,D34,R34,E34,W34,read,write,sha,guard,event,utc
HERE=Path(__file__).resolve().parent
APP=None


def sector_point(angle,folder,axis,source):
    global APP
    project=folder/'SectorZero.aedt';shutil.copyfile(source,project)
    from g4_native import setup_aedt
    APP=setup_aedt()(project=str(project),design='G2Sector',solution_type='TransientXY',
                     version='2024.2',non_graphical=True,new_desktop=True)
    app=APP
    for old in list(app.setup_names):assert app.delete_setup(old)
    assert app.symmetry_multiplier==6
    motions=[b for b in app.boundaries if 'Angular Velocity' in b.props]
    assert len(motions)==1,[(b.name,list(b.props)) for b in app.boundaries]
    motion=motions[0]
    motion.props['Angular Velocity']='0rpm';motion.props['InitPos']=f'{angle}deg'
    assert motion.update()
    phi=math.atan2(axis[1],axis[0])+3*math.radians(angle)
    phase=[80*math.cos(phi+math.pi/2+shift) for shift in [0,-2*math.pi/3,2*math.pi/3]]
    for ph,value in zip('ABC',phase):
        boundary=next(b for b in app.boundaries if b.name=='Phase'+ph)
        boundary.props['Type']='Current';boundary.props['IsSolid']=False
        boundary.props['Current']=f'{value:.16g}A'
        boundary.props['Resistance']='0ohm';boundary.props['Inductance']='0H'
        assert boundary.update()
    mesh={m.name:m for m in app.mesh.meshoperations}
    assert mesh['MotorLength'].update('MaxLength','5mm')
    assert mesh['AirgapLength'].update('MaxLength','.5mm')
    setup=app.create_setup('G4ZeroSpeed')
    setup.auto_update=False
    setup.props['NonlinearSolverResidual']='1e-7'
    setup.props['TimeIntegrationMethod']='BackwardEuler'
    setup.props['TimeStep']='.000125s';setup.props['StopTime']='.0005s'
    setup.props['OutputError']=True;setup.props['OutputPerObjectSolidLoss']=True
    setup.props['SaveFieldsType']='Every N Steps';setup.props['N Steps']='1'
    setup.props['Steps From']='0s';setup.props['Steps To']='.0005s'
    assert setup.update();setup.auto_update=True
    assert app.validate_simple()==1;app.save_project()
    native=project.read_text(encoding='utf-8',errors='replace')
    assert "'Angular Velocity'='0rpm'" in native
    assert f"InitPos='{angle}deg'" in native
    event('g4_method','SECTOR_SOLVING',angle_deg=angle,project=str(project))
    begin=time.monotonic();assert app.analyze_setup('G4ZeroSpeed',cores=4,tasks=1,blocking=False)
    time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        if time.monotonic()-begin>900:
            app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('G4 sector900s')
        event('g4_method','SECTOR_RUNNING',angle_deg=angle,elapsed_s=time.monotonic()-begin);time.sleep(5)
    sol='G4ZeroSpeed : Transient'
    categories=app.post.available_quantities_categories(report_category='Transient',solution=sol)
    groups={c:app.post.available_report_quantities(report_category='Transient',solution=sol,quantities_category=c) for c in categories}
    available=sorted(set(q for v in groups.values() for q in v))
    position=next(q for q in available if q.endswith('.Position'))
    torque=next(q for q in available if q.endswith('.Torque') and not q.startswith('RotorTorque'))
    required=[position,torque,'SolidLoss','StrandedLoss']+[f'{q}(Phase{ph})' for q in ['InputCurrent','FluxLinkage'] for ph in 'ABC']
    times=None;values={};axes=[]
    for quantity in required:
        data=app.post.get_solution_data(expressions=quantity,setup_sweep_name=sol,report_category='Transient',
                                       primary_sweep_variable='Time',domain='Sweep')
        assert data,quantity
        xx,yy=data.get_expression_data(quantity,convert_to_SI=True);xx=np.ravel(xx);yy=np.ravel(yy)
        assert len(xx)==len(yy)==5 and np.all(np.isfinite(xx)) and np.all(np.isfinite(yy)),quantity
        assert np.max(abs(xx-np.arange(5)*.000125))<1e-12,(quantity,xx.tolist())
        if times is None:times=xx
        assert np.max(abs(times-xx))<1e-12
        axes.append(dict(quantity=quantity,count=len(xx),first_s=float(xx[0]),last_s=float(xx[-1]),complete=True))
        values[quantity]=yy
    theta=3*values[position]+math.atan2(axis[1],axis[0])
    def dq(abc):
        alpha=2/3*(abc[0]-.5*abc[1]-.5*abc[2]);beta=(abc[1]-abc[2])/math.sqrt(3)
        return np.array([alpha*np.cos(theta)+beta*np.sin(theta),-alpha*np.sin(theta)+beta*np.cos(theta)])
    currents=dq(np.array([values[f'InputCurrent(Phase{p})'] for p in 'ABC']))
    flux=dq(np.array([values[f'FluxLinkage(Phase{p})'] for p in 'ABC']))
    values['lambda_d_Wb']=flux[0];values['lambda_q_Wb']=flux[1]
    values['id_A']=currents[0];values['iq_A']=currents[1]
    path=folder/'native_waveforms.csv'
    with path.open('x',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['time_s',*values])
        writer.writerows(np.column_stack([times,*values.values()]))
    write(folder/'native_quantity_axes.json',axes)
    row=dict(method='SECTOR_ZERO_SPEED',angle_deg=angle,project=str(project),waveforms=str(path),waveforms_sha256=sha(path),
             point_elapsed_s=time.monotonic()-begin,
             native_position_rad=values[position].tolist(),native_torque_Nm=values[torque].tolist(),
             native_lambda_dq_Wb=flux.T.tolist(),native_idiq_A=currents.T.tolist(),
             PM_eddy_max_W=float(np.max(abs(values['SolidLoss']))),
             max_position_error_rad=float(np.max(abs(values[position]-math.radians(angle)))),
             max_id_error_A=float(np.max(abs(currents[0]))),max_iq_error_A=float(np.max(abs(currents[1]-80))),
             initial_final_flux_relative=float(np.linalg.norm(flux[:,-1]-flux[:,0])/max(np.linalg.norm(flux[:,0]),1e-9)),
             initial_final_torque_relative=float(abs(values[torque][-1]-values[torque][0])/max(abs(values[torque][0]),1)),
             native_axes=axes,motion_readback=dict(motion.props),
             PM_frames={n:app.modeler[n].part_coordinate_system for n in app.modeler.object_names if n.startswith('PM')})
    app.save_project();app.release_desktop(close_projects=True,close_desktop=True);APP=None
    row['project_sha256']=sha(project)
    return row


def main(report):
    global APP
    guard()
    source=Path('E:/B_G2_em_20261113_v1/models/MotionAH20/MotionAH20.aedt')
    frozen_geometry=ROOT/'g2_em_repair_20261113_v1/motor_geometry_v2.py'
    snapshot=HERE/'g4_geometry_snapshot.py'
    if not snapshot.exists():snapshot.write_bytes(frozen_geometry.read_bytes())
    assert sha(snapshot)==sha(frozen_geometry)
    from g4_native import geometry,make_static,current_frame,solve_static,extract_static
    config=read(ROOT/'g2_em_repair_20261113_v1/motor_definition_v2_AH.json')
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    angles=[0,2.5,5]
    protocol=dict(utc=utc(),status='FROZEN_BEFORE_NEW_METHOD_OUTCOMES',same_AH_physical_motor=True,
                  source_project=str(source),source_sha256=sha(source),
                  mechanical_angles_deg=angles,Id_A=0,Iq_A=80,temperature_C=20,
                  sector_speed_rpm=0,transient_dt_s=.000125,transient_stop_s=.0005,expected_times=5,
                  nonlinear_residual=1e-7,steel_mesh_mm=5,airgap_mesh_mm=.5,
                  acceptance=dict(full_sector_flux_relative_max=.02,full_sector_torque_relative_max=.02,
                                  initial_final_flux_relative_max=.02,initial_final_torque_relative_max=.02,
                                  position_error_rad_max=1e-8,current_dq_error_A_max=1e-3,PM_eddy_absolute_W_max=.01),
                  outputs='Independentnative projects and every original quantity axis per point',
                  scope='Methodcompatibility test only; does not replace G2/G3 on new motor or release G4')
    ppath=HERE/'g4_zero_speed_method_protocol_v1.json';assert not ppath.exists();write(ppath,protocol)
    report['protocol']=protocol
    folder=W34/'g4/native/zero_speed_method_v1';folder.mkdir(parents=True,exist_ok=False)
    for angle in angles:
        sub=folder/('A'+str(angle).replace('.','p'));sub.mkdir()
        se=sub/'sector';se.mkdir()
        sr=sector_point(angle,se,axis,source)
        report['points'].append(sr);write(R34/'g4_zero_speed_method_v1_partial.json',report)
        full=sub/'full';full.mkdir();project=full/'FullStatic.aedt'
        event('g4_method','FULL_BUILDING',angle_deg=angle,project=str(project))
        APP,geom,receipt=make_static(project,config,20,angle)
        phi=3*math.radians(angle);c,s=math.cos(phi),math.sin(phi)
        rotated=[c*axis[0]-s*axis[1],s*axis[0]+c*axis[1]]
        currents=current_frame(APP,0,80,rotated)
        conv=solve_static(APP,'Q80',full)
        fields=extract_static(APP,'Q80',full,rotated,geom,config)
        APP.save_project();APP.release_desktop(close_projects=True,close_desktop=True);APP=None
        fr=dict(method='FULL_MAGNETOSTATIC',angle_deg=angle,project=str(project),project_sha256=sha(project),
                phase_currents_A=currents,**conv,**fields)
        report['points'].append(fr)
        flux_error=float(np.linalg.norm(np.asarray(sr['native_lambda_dq_Wb'][-1])-fr['lambda_dq_Wb'])/np.linalg.norm(fr['lambda_dq_Wb']))
        torque_error=abs(sr['native_torque_Nm'][-1]-fr['torque_Nm'])/max(abs(fr['torque_Nm']),1.)
        checks=dict(flux=flux_error<=.02,torque=torque_error<=.02,
                    flux_initial_final=sr['initial_final_flux_relative']<=.02,
                    torque_initial_final=sr['initial_final_torque_relative']<=.02,
                    position=sr['max_position_error_rad']<=1e-8,
                    current=sr['max_id_error_A']<=1e-3 and sr['max_iq_error_A']<=1e-3,
                    PM_eddy=sr['PM_eddy_max_W']<=.01)
        comparison=dict(angle_deg=angle,flux_relative_error=flux_error,torque_relative_error=torque_error,checks=checks,passed=all(checks.values()))
        report['comparisons'].append(comparison)
        write(R34/'g4_zero_speed_method_v1_partial.json',report)
        event('g4_method','COMPARISON',**comparison)
        guard()
    report.update(status='COMPLETE_METHOD_PROBE',all_pass=all(p['passed'] for p in report['comparisons']),
                  old_source_unchanged=sha(source)==protocol['source_sha256'],G4_pass=False)


if __name__=='__main__':
    report=dict(utc=utc(),status='RUNNING',points=[],comparisons=[],G4_pass=False)
    start=time.monotonic()
    try:main(report)
    except BaseException as exc:
        report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc(),all_pass=False)
    finally:
        if APP:
            try:APP.save_project()
            except Exception:pass
            APP.release_desktop(close_projects=True,close_desktop=True)
        report['elapsed_s']=time.monotonic()-start
        result=R34/'g4_zero_speed_method_v1.json';assert not result.exists();write(result,report);guard()
    event('g4_method','FINISHED',status=report['status'],all_pass=report.get('all_pass'),elapsed_s=report['elapsed_s'])
    if not report.get('all_pass'):raise SystemExit(1)
