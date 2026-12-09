import math,csv
import numpy as np
def extract_point(app,point,root,plan,axis_d):
    ROOT=root;R=plan["phase_R20_total_ohm"];Ra=plan["phase_R20_active_ohm"];phi_d=math.atan2(axis_d[1],axis_d[0]);we=2*math.pi*10;r={}
    end=point["stop_s"];begin=end-.1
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
        assert x[-1]>=end-1e-8,('Incomplete time interval',expression,x[-1]);traces[expression]=(x,y)
    assert torque in traces and 'CoreLoss' in traces and 'SolidLoss' in traces,('Required torque/loss not recorded',missing)
    t=traces[torque][0];last=t>=begin-1e-9;assert t[last][-1]-t[last][0]>=.09999
    def mean(expression):
        x,y=traces[expression];mask=x>=begin-1e-9;assert x[mask][-1]-x[mask][0]>=.09999;return float(np.trapezoid(y[mask],x[mask])/(x[mask][-1]-x[mask][0]))
    values={q:np.interp(t,x,y) for q,(x,y) in traces.items()};row=dict(point,torque_expression=torque,saved_time_points=len(t),max_solved_time_s=float(t[-1]),
        last_cycle_average_torque_Nm=mean(torque),torque_min_Nm=float(min(values[torque][last])),torque_max_Nm=float(max(values[torque][last])),
        missing_optional_expressions=missing,analytical_total_copper_W=1.5*R*point['current']**2,analytical_end_copper_W=1.5*plan['phase_R20_end_ohm']*point['current']**2)
    for q in ['CoreLoss','SolidLoss','StrandedLoss']:
        if q in traces:row[q+'_last_cycle_W']=mean(q)
    row['object_loss_average_W']={q:mean(q) for q in objects if q in traces}
    angle=plan['excitation_q_angle_rad'];current_errors={}
    for ph,shift in zip('ABC',[0,-2*math.pi/3,2*math.pi/3]):
        key=f'InputCurrent(Phase{ph})';assert key in values,'Actual winding current trace is required'
        expected=point['current']*np.cos(we*t+angle+shift);error=float(abs(values[key]-expected).max());assert error<1e-5,(ph,error)
        current_errors[ph]=error
    row['actual_current_reference_max_difference_A']=current_errors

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
        values['verified_lambda_d_Wb']=ld;values['verified_lambda_q_Wb']=lq;values['verified_id_A']=id_;values['verified_iq_A']=iq;values['verified_flux_torque_Nm']=dqtorque
        if point['current']:row['mean_torque_flux_relative_difference']=abs(row['mean_flux_dq_torque_Nm']-row['last_cycle_average_torque_Nm'])/max(abs(row['last_cycle_average_torque_Nm']),1e-9)
    if 'InducedVoltage(PhaseA)' in values:
        tt=t[last];v=values['InducedVoltage(PhaseA)'][last];span=tt[-1]-tt[0];a=2*np.trapezoid(v*np.cos(we*tt),tt)/span;b=2*np.trapezoid(v*np.sin(we*tt),tt)/span
        row['phase_back_emf_fundamental_peak_V']=float(np.hypot(a,b))
        if not point['current']:row['derived_PM_flux_Wb']=float(np.hypot(a,b)/we)
    with (ROOT/f'em/{name}_verified_waveforms.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);q=list(values);w.writerow(['time_s',*q]);w.writerows(np.column_stack([t,*[values[s] for s in q]]))
    return row
