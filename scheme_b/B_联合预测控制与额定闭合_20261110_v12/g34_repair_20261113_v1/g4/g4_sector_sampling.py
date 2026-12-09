"""Parameterized zero-speed sector sampling with explicit native axes/variations."""
import csv
import hashlib
import math
import time
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import read,write,sha,event


def parameterize_zero(app,axis,steel_mm=5,gap_mm=.5):
    """Named variables keep previous solved variations independently addressable."""
    for old in list(app.setup_names):assert app.delete_setup(old)
    motions=[b for b in app.boundaries if 'Angular Velocity' in b.props]
    assert len(motions)==1
    app['G4_Id']='0A';app['G4_Iq']='80A';app['G4_Angle']='0deg'
    app['G4_Phi']=f'{math.atan2(axis[1],axis[0]):.17g}rad'
    motion=motions[0]
    motion.props['Angular Velocity']='0rpm';motion.props['InitPos']='G4_Angle';assert motion.update()
    for ph,shift in zip('ABC',['','-120deg','+120deg']):
        b=next(b for b in app.boundaries if b.name=='Phase'+ph)
        theta=f'(G4_Phi+3*G4_Angle{shift})'
        b.props['Type']='Current';b.props['IsSolid']=False
        b.props['Current']=f'G4_Id*cos({theta})-G4_Iq*sin({theta})'
        b.props['Resistance']='0ohm';b.props['Inductance']='0H';assert b.update()
    mesh={m.name:m for m in app.mesh.meshoperations}
    assert mesh['MotorLength'].update('MaxLength',f'{steel_mm}mm')
    assert mesh['AirgapLength'].update('MaxLength',f'{gap_mm}mm')
    app.save_project()
    return dict(motion=dict(motion.props),phase_bindings={b.name:dict(b.props) for b in app.boundaries if b.name.startswith('Phase')})


def point_variations(app,id_A,iq_A,angle):
    assert math.hypot(id_A,iq_A)<=83
    requested={'G4_Id':f'{id_A}A','G4_Iq':f'{iq_A}A','G4_Angle':f'{angle}deg'}
    for key,value in requested.items():app[key]=value
    return {key:[value] for key,value in requested.items()}


def solve_one_step(app,name,folder,timeout_s=900):
    setup=app.create_setup(name);setup.auto_update=False
    setup.props['NonlinearSolverResidual']='1e-7';setup.props['TimeIntegrationMethod']='BackwardEuler'
    setup.props['TimeStep']='.000125s';setup.props['StopTime']='.000125s'
    setup.props['OutputError']=True;setup.props['OutputPerObjectSolidLoss']=True
    setup.props['SaveFieldsType']='Every N Steps';setup.props['N Steps']='1'
    setup.props['Steps From']='0s';setup.props['Steps To']='.000125s'
    assert setup.update();setup.auto_update=True;assert app.validate_simple()==1
    app.save_project();begin=time.monotonic()
    assert app.analyze_setup(name,cores=4,tasks=1,blocking=False)
    time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        elapsed=time.monotonic()-begin
        if elapsed>timeout_s:
            app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Owned G4 one-step budget')
        event('g4_fast','SOLVING',setup=name,elapsed_s=elapsed);time.sleep(5)
    return time.monotonic()-begin


def extract(app,name,folder,axis,variations,id_A,iq_A,angle):
    begin=time.monotonic();sol=name+' : Transient'
    categories=app.post.available_quantities_categories(report_category='Transient',solution=sol)
    available=set(q for c in categories for q in app.post.available_report_quantities(report_category='Transient',solution=sol,quantities_category=c))
    position=next(q for q in available if q.endswith('.Position'))
    torque=next(q for q in available if q.endswith('.Torque') and not q.startswith('RotorTorque'))
    required=[position,torque,'SolidLoss','StrandedLoss']+[f'{q}(Phase{ph})' for q in ['InputCurrent','FluxLinkage'] for ph in 'ABC']
    times=None;values={};axes=[]
    for quantity in required:
        data=app.post.get_solution_data(expressions=quantity,setup_sweep_name=sol,report_category='Transient',
                                       primary_sweep_variable='Time',domain='Sweep',variations=variations)
        assert data,('Missing solved variation',name,quantity,variations)
        xx,yy=data.get_expression_data(quantity,convert_to_SI=True);xx=np.ravel(xx);yy=np.ravel(yy)
        assert len(xx)==len(yy)==2 and np.all(np.isfinite(xx)) and np.all(np.isfinite(yy)),(quantity,xx,yy)
        assert np.max(abs(xx-np.array([0,.000125])))<1e-12,(quantity,xx)
        if times is None:times=xx
        assert np.max(abs(times-xx))<1e-12
        axes.append(dict(quantity=quantity,first_s=float(xx[0]),last_s=float(xx[-1]),count=len(xx),
                         native_axis_sha256=hashlib.sha256(np.asarray(xx,dtype='<f8').tobytes()).hexdigest(),
                         native_values_sha256=hashlib.sha256(np.asarray(yy,dtype='<f8').tobytes()).hexdigest()))
        values[quantity]=yy
    theta=3*values[position]+math.atan2(axis[1],axis[0])
    def dq(abc):
        alpha=2/3*(abc[0]-.5*abc[1]-.5*abc[2]);beta=(abc[1]-abc[2])/math.sqrt(3)
        return np.array([alpha*np.cos(theta)+beta*np.sin(theta),-alpha*np.sin(theta)+beta*np.cos(theta)])
    current=dq(np.array([values[f'InputCurrent(Phase{p})'] for p in 'ABC']))
    flux=dq(np.array([values[f'FluxLinkage(Phase{p})'] for p in 'ABC']))
    values.update(id_A=current[0],iq_A=current[1],lambda_d_Wb=flux[0],lambda_q_Wb=flux[1])
    if folder is not None:
        folder.mkdir(parents=True,exist_ok=False)
        with (folder/'native_waveforms.csv').open('x',newline='',encoding='utf-8') as f:
            writer=csv.writer(f);writer.writerow(['time_s',*values]);writer.writerows(np.column_stack([times,*values.values()]))
        write(folder/'native_quantity_axes.json',axes)
    errors=dict(position=float(np.max(abs(values[position]-math.radians(angle)))),
                id_A=float(np.max(abs(current[0]-id_A))),iq_A=float(np.max(abs(current[1]-iq_A))))
    assert errors['position']<=1e-8 and errors['id_A']<=1e-3 and errors['iq_A']<=1e-3,errors
    return dict(setup=name,variations=variations,angle_deg=angle,id_A=id_A,iq_A=iq_A,
                native_axes=axes,lambda_dq_Wb=flux.T.tolist(),torque_Nm=values[torque].tolist(),
                position_rad=values[position].tolist(),current_dq_A=current.T.tolist(),
                PM_eddy_max_W=float(np.max(abs(values['SolidLoss']))),binding_errors=errors,
                initial_final_flux_relative=float(np.linalg.norm(flux[:,-1]-flux[:,0])/max(np.linalg.norm(flux[:,0]),1e-9)),
                initial_final_torque_relative=float(abs(values[torque][-1]-values[torque][0])/max(abs(values[torque][0]),1.)),
                field_export_elapsed_s=time.monotonic()-begin)
