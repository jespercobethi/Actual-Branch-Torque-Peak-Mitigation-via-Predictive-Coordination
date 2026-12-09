from g2_common import *
import numpy as np,traceback
study=read(P2/'transient_study.json')
assert study['status']=='ROTATING_STUDY_COMPLETE' and study['all_original_numerical_gates_pass']
assert all(s['all_checks_pass'] for s in study['temperature_studies'])
assert not (P2/'native_reopen_audit.json').exists()
report=dict(utc=utc(),status='RUNNING',checks=[]);app=None
try:
 for project_record in study['projects']:
  project=Path(project_record['project']);digest=sha(project)
  app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=True)
  records={p['name']:p for p in study['points'] if p['project']==str(project)}
  for name,row in records.items():
   variables=dict(app.available_variations.nominal_values);variables['G2_Ipk']=f'{row["current_dq_A"]}A'
   expr=[row['torque_expression'],row['position_expression'],'CoreLoss','SolidLoss','StrandedLoss']
   expr += [f'{kind}(Phase{ph})' for kind in ['InputCurrent','FluxLinkage','InducedVoltage'] for ph in 'ABC']
   axes=[];traces={}
   for quantity in expr:
    data=app.post.get_solution_data(expressions=quantity,setup_sweep_name=name+' : Transient',variations=variables,
       report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data,quantity
    t,v=data.get_expression_data(quantity,convert_to_SI=True);t=np.ravel(t);v=np.ravel(v)
    assert len(t)==len(v)>2 and np.isfinite(t).all() and np.isfinite(v).all()
    assert np.all(np.diff(t)>0) and t[0]<=row['stop_s']-.1+1e-8 and t[-1]>=row['stop_s']-1e-8
    axes.append(dict(quantity=quantity,first_s=float(t[0]),last_s=float(t[-1]),count=len(t),complete_analysis_window=True))
    traces[quantity]=(t,v)
   def avg(q):
    t,v=traces[q];mask=t>=row['stop_s']-.1-1e-9;return float(np.trapezoid(v[mask],t[mask])/(t[mask][-1]-t[mask][0]))
   comparisons={row['torque_expression']:(avg(row['torque_expression']),row['torque_average_Nm']),
      'CoreLoss':(avg('CoreLoss'),row['core_auxiliary_W']),'SolidLoss':(avg('SolidLoss'),row['PM_resolved_eddy_W']),
      'StrandedLoss':(avg('StrandedLoss'),row['copper_active_native_W'])}
   assert all(abs(a-b)<=max(1e-6,1e-7*abs(b)) for a,b in comparisons.values())
   report['checks'].append(dict(project=str(project),setup=name,native_axes=axes,means_reproduced={q:dict(native=a,original=b) for q,(a,b) in comparisons.items()}))
   progress('NATIVE_REOPEN_AND_AXIS_COVERAGE',T_C=project_record['T_C'],setup=name,quantities=len(axes))
  app.release_desktop(close_projects=True,close_desktop=True);app=None
  assert sha(project)==digest
 report.update(status='PASS_NATIVE_REOPEN_MEANS_AND_ALL_REQUIRED_TIME_AXES',all_pass=True,
               no_incomplete_native_axis_hidden_by_interpolation=True)
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'native_reopen_audit.json',report)
if not report.get('all_pass'):raise SystemExit(1)
