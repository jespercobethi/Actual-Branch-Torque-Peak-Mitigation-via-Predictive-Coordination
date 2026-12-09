from g2_common import *
import numpy as np,math,traceback
project=W2/'models/MotionAH20/MotionAH20.aedt';digest=sha(project);app=None;report=dict(utc=utc(),status='RUNNING')
try:
 app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=True)
 solution='BindingMotionProbe : Transient';categories=app.post.available_quantities_categories(report_category='Transient',solution=solution)
 groups={cat:app.post.available_report_quantities(report_category='Transient',solution=solution,quantities_category=cat) for cat in categories}
 quantities=sorted(set(q for values in groups.values() for q in values));write(E2/'motion_available_quantities.json',dict(categories=groups))
 position=next(q for q in quantities if q.endswith('.Position'));torque=next(q for q in quantities if q.endswith('.Torque') and not q.startswith('RotorTorque'))
 wanted=[f'{kind}(Phase{ph})' for kind in ['InputCurrent','FluxLinkage'] for ph in 'ABC']+[position,torque,'StrandedLoss']
 values={};times=None
 for name in wanted:
  data=app.post.get_solution_data(expressions=name,setup_sweep_name=solution,report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data,name
  t,v=data.get_expression_data(name,convert_to_SI=True);t=np.ravel(t);v=np.ravel(v)
  if times is None:times=t
  assert len(t)==len(times) and abs(t-times).max()<1e-12;values[name]=v
 I=np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);axis=read(D2/'frozen_dq_axis_AH.json')['axis_d']
 theta=3*values[position]+math.atan2(axis[1],axis[0]);a=2/3*(I[0]-.5*I[1]-.5*I[2]);b=(I[1]-I[2])/math.sqrt(3)
 id_=a*np.cos(theta)+b*np.sin(theta);iq=-a*np.sin(theta)+b*np.cos(theta);mask=times>0
 assert abs(id_[mask]).max()<1e-3 and abs(iq[mask]-80).max()<1e-3
 report.update(status='PASS_PARTIAL_MOTION_AND_ACTUAL80A_BINDING',actual_position_expression=position,actual_torque_expression=torque,
    symmetry_multiplier=app.symmetry_multiplier,max_id_abs_A=float(abs(id_[mask]).max()),max_iq_difference_A=float(abs(iq[mask]-80).max()),
    traces=[dict(time_s=float(t),**{name:float(v[k]) for name,v in values.items()}) for k,t in enumerate(times)],
    original_query_error_preserved=True,no_field_solve_repeated=True,scope='Short5ms source and motion compatibility only')
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(source_project_unchanged=sha(project)==digest,G1_unchanged=guard_G1());write(P2/'motion_preflight_v2.json',report)
if not report['status'].startswith('PASS'):raise SystemExit(1)
progress('PARTIAL_MOTION_ACTUAL_CURRENT_VERIFIED',max_iq_error_A=report['max_iq_difference_A'])
