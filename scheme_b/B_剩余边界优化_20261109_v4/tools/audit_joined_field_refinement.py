from pathlib import Path
import json,csv,hashlib,math,numpy as np
root=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((root/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
temporal=read('evidence/v7_temporal_points_retained_before_duplicate_stop.json');fine=read('em/long_fine_receipt_v8.json');dq=read('em/dq_map_receipt.json')
assert fine['status']=='VERIFIED_ACTUAL_CURRENT_LONG_FINE_POINT_COMPLETE' and read('evidence/long_fine_point_v8_process.json')['actual_exit_code']==0
assert read('evidence/v7_duplicate_clean_stop_requested.json')['stop_requested']=='stopped'
assert temporal['plan']['source_project_sha256']==fine['plan']['source_project_sha256']
points=[next(p for p in temporal['points'] if p['name']=='B4_NoLoad'),next(p for p in temporal['points'] if p['name']=='B7_Q80_dt0250'),next(p for p in temporal['points'] if p['name']=='B7_Q80_dt0125'),next(p for p in fine['points'] if p['name']=='B8_Q80_dt0125_MeshFine')]
assert points[1]['dt']==.00025 and points[2]['dt']==points[3]['dt']==.000125
reference=abs(next(p['torque_Nm'] for p in dq['points'] if p['id_A']==0 and p['iq_A']==80));checks=[];files=[]
for point in points[1:]:
    path=root/f"em/{point['name']}_verified_waveforms.csv";rows=list(csv.DictReader(path.open(encoding='utf-8')));values={k:np.array([float(r[k]) for r in rows]) for k in rows[0]};t=values['time_s'];end=point['stop_s'];last=t>=end-.1-1e-9
    assert abs(t[-1]-end)<1e-9 and len(t)==round(end/point['dt'])+1 and abs(np.diff(t)-point['dt']).max()<1e-10
    mean=lambda v:float(np.trapezoid(v[last],t[last])/(t[last][-1]-t[last][0]))
    row=dict(case=point['name'],points=len(t),current_errors_A={},reported_means_match=True)
    angle=temporal['plan']['excitation_q_angle_rad']
    for ph,shift in zip('ABC',[0,-2*math.pi/3,2*math.pi/3]):
        difference=float(abs(values[f'InputCurrent(Phase{ph})']-80*np.cos(2*math.pi*10*t+angle+shift)).max());assert difference<1e-5;row['current_errors_A'][ph]=difference
        derivative=np.diff(values[f'FluxLinkage(Phase{ph})'])/np.diff(t);error=float(abs(derivative-values[f'InducedVoltage(Phase{ph})'][1:]).max());assert error<1e-5;row[f'BE_flux_voltage_identity_{ph}_max_V']=error
    for signal,key in [('Moving1.Torque','last_cycle_average_torque_Nm'),('CoreLoss','CoreLoss_last_cycle_W'),('SolidLoss','SolidLoss_last_cycle_W'),('StrandedLoss','StrandedLoss_last_cycle_W')]:assert abs(mean(values[signal])-point[key])<1e-7
    expected_copper=1.5*temporal['plan']['phase_R20_active_ohm']*80**2;row['active_R_relative_difference']=abs(mean(values['StrandedLoss'])/expected_copper-1);assert row['active_R_relative_difference']<.05
    pm=sum((values[k] for k in values if k.startswith('SolidLoss(PM')),start=np.zeros_like(t));steel=sum((values[k] for k in values if k in ['CoreLoss(Stator)','CoreLoss(RotorSteel)']),start=np.zeros_like(t))
    assert abs(mean(pm)-mean(values['SolidLoss']))<1e-6 and abs(mean(steel)-mean(values['CoreLoss']))<1e-6
    row['per_object_loss_sums_match']=True
    torque=4.5*(values['verified_lambda_d_Wb']*values['verified_iq_A']-values['verified_lambda_q_Wb']*values['verified_id_A']);difference=abs(mean(torque)-point['last_cycle_average_torque_Nm'])/abs(point['last_cycle_average_torque_Nm']);assert difference<=.05;row['mean_flux_torque_relative_difference']=difference
    voltage=np.array([values[f'InducedVoltage(Phase{ph})']+temporal['plan']['phase_R20_total_ohm']*values[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);va=2/3*(voltage[0]-.5*voltage[1]-.5*voltage[2]);vb=(voltage[1]-voltage[2])/math.sqrt(3);vmax=float(np.hypot(va[last],vb[last]).max());assert abs(vmax-point['full_winding_voltage_vector_peak_V'])<1e-7;row['cold_voltage_vector_peak_V']=vmax
    a=(t>=end-.1-1e-9)&(t<=end-.05+1e-9);b=t>=end-.05-1e-9;metrics={}
    for key in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','verified_lambda_d_Wb','verified_lambda_q_Wb']:
        v=values[key];ma=np.trapezoid(v[a],t[a])/(t[a][-1]-t[a][0]);mb=np.trapezoid(v[b],t[b])/(t[b][-1]-t[b][0]);floor=reference if key=='Moving1.Torque' else 1e-4;metrics[key+'_mean']=float(abs(ma-mb)/max(abs(ma),abs(mb),floor))
        if key.startswith('verified_lambda') or key=='Moving1.Torque':
            ref=np.interp(t[b]-.05,t[a],v[a]);den=max(float(np.sqrt(np.mean(v[b]**2))),reference if key=='Moving1.Torque' else .001);metrics[key+'_wave']=float(np.sqrt(np.mean((ref-v[b])**2))/den)
    assert all(v<=.01 for v in metrics.values());row['independent_periodicity']=metrics;checks.append(row);files.append(dict(path=str(path.relative_to(root)),sha256=sha(path)))
q,e,f=points[1:]
change=lambda a,b,key:abs(a[key]-b[key])/max(abs(b[key]),1e-9)
loss={key:dict(time=change(q,e,key),mesh=change(e,f,key)) for key in ['CoreLoss_last_cycle_W','SolidLoss_last_cycle_W','StrandedLoss_last_cycle_W']}
time_t=change(q,e,'last_cycle_average_torque_Nm');mesh_t=change(e,f,'last_cycle_average_torque_Nm')
gates=dict(time_torque=time_t<=.02,mesh_torque=mesh_t<=.02,each_time_mesh_loss=all(v['time']<=.05 and v['mesh']<=.05 for v in loss.values()),
    local_dq_positive_definite=dq['local_matrix_positive_definite'],local_dq_step=dq['finite_difference_step_relative_change']<=.03,local_dq_reciprocity=dq['cross_reciprocity_relative_residual']<=.05,
    geometric_R=all(c['active_R_relative_difference']<=.05 for c in checks),flux_torque=all(c['mean_flux_torque_relative_difference']<=.05 for c in checks),assumed_200V_bus=all(c['cold_voltage_vector_peak_V']<=200/math.sqrt(3) for c in checks))
plan=dict(fine['plan']);plan['points']=[{k:p[k] for k in ['name','current','dt','steel','gap','band_segments','stop_s']} for p in points[1:]]
joined=dict(status='VERIFIED_CURRENT_CONDITIONAL_ROTATING_FIELD_STUDY_COMPLETE',plan=plan,points=points,time_torque_relative_change=time_t,mesh_torque_relative_change=mesh_t,loss_relative_changes=loss,
    conditional_EM_subgates=gates,all_listed_conditional_EM_subgates_pass=all(gates.values()),independent_CSV_checks=checks,raw_files=files,
    source_receipts=[dict(path=p,sha256=sha(root/p)) for p in ['evidence/v7_temporal_points_retained_before_duplicate_stop.json','em/long_fine_receipt_v8.json','evidence/v7_duplicate_clean_stop_requested.json']],
    temporal_whole_process_not_called_pass=True,duplicate_cancelled_point_not_used=True,original_failed_coarse_time_level_preserved=True,
    physical_G2_rating_complete=False,material_temperature_curves_or_real_machine_identified=False)
target=root/'em/verified_joint_refinement_receipt.json';assert not target.exists();target.write_text(json.dumps(joined,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:joined[k] for k in ['time_torque_relative_change','mesh_torque_relative_change','loss_relative_changes','conditional_EM_subgates','all_listed_conditional_EM_subgates_pass']},indent=2))
