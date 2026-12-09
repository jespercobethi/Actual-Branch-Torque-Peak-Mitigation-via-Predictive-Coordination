from g2_common import *
import numpy as np,math,csv

def extract(app,name,T,I,stop,folder):
 solution=name+' : Transient';categories=app.post.available_quantities_categories(report_category='Transient',solution=solution)
 groups={c:app.post.available_report_quantities(report_category='Transient',solution=solution,quantities_category=c) for c in categories}
 available=sorted(set(q for v in groups.values() for q in v));position=next(q for q in available if q.endswith('.Position'))
 torque=next(q for q in available if q.endswith('.Torque') and not q.startswith('RotorTorque'))
 required=[torque,position,'CoreLoss','SolidLoss','StrandedLoss']+[f'{q}(Phase{ph})' for q in ['InputCurrent','FluxLinkage','InducedVoltage'] for ph in 'ABC']
 optional=[q for q in available if any(tag in q for tag in ['CoreLoss','SolidLoss']) and any(obj in q for obj in ['PM','Stator','RotorSteel'])]
 values={};t=None
 for q in list(dict.fromkeys(required+optional)):
  data=app.post.get_solution_data(expressions=q,setup_sweep_name=solution,report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
  if not data:
   assert q not in required,('Required native quantity missing',q)
   continue
  x,y=data.get_expression_data(q,convert_to_SI=True);x=np.ravel(x);y=np.ravel(y)
  if t is None:t=x
  values[q]=np.interp(t,x,y);assert np.isfinite(values[q]).all(),q
 assert t[-1]>=stop-1e-8
 axis=read(D2/'frozen_dq_axis_AH.json')['axis_d'];phi=math.atan2(axis[1],axis[0]);theta=3*values[position]+phi
 def dq(a):
  x=2/3*(a[0]-.5*a[1]-.5*a[2]);y=(a[1]-a[2])/math.sqrt(3);return x*np.cos(theta)+y*np.sin(theta),-x*np.sin(theta)+y*np.cos(theta)
 current=np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);flux=np.array([values[f'FluxLinkage(Phase{ph})'] for ph in 'ABC'])
 id_,iq=dq(current);ld,lq=dq(flux);mask=t>=max(.0005,stop-.05)-1e-9
 assert abs(id_[mask]).max()<1e-3 and abs(iq[mask]-I).max()<1e-3
 values.update(lambda_d_Wb=ld,lambda_q_Wb=lq,id_A=id_,iq_A=iq,dq_flux_torque_Nm=4.5*(ld*iq-lq*id_))
 def mean(v,begin,end):
  m=(t>=begin-1e-9)&(t<=end+1e-9);assert m.sum()>3
  return float(np.trapezoid(v[m],t[m])/(t[m][-1]-t[m][0]))
 # A complete electrical cycle, with two equal half-cycle repetitions checked.
 begin=stop-.1;window=t>=begin-1e-9;periodic={}
 tref=next(p['static_Q80_torque_Nm'] for p in read(P2/'AH_static_study.json')['conditional_exports'] if p['temperature_C']==T)
 for key in [torque,'CoreLoss','SolidLoss','StrandedLoss','lambda_d_Wb','lambda_q_Wb']:
  v=values[key];a=mean(v,stop-.1,stop-.05);b=mean(v,stop-.05,stop)
  floor=abs(tref) if key==torque else 1e-4
  periodic[key+'_mean_relative']=abs(a-b)/max(abs(a),abs(b),floor)
  if key in [torque,'lambda_d_Wb','lambda_q_Wb']:
   m=t>=stop-.05-1e-9;prior=np.interp(t[m]-.05,t,v);den=max(float(np.sqrt(np.mean(v[m]**2))),abs(tref) if key==torque else .001)
   periodic[key+'_wave_RMS_relative']=float(np.sqrt(np.mean((prior-v[m])**2))/den)
 R20=read(D2/'geometric_export_AH.json')['Rs_phase_20C_ohm'];R=R20*(1+.00393*(T-20));Ractive=R*(2*.18)/(2*.18+.35)
 torque_mean=mean(values[torque],begin,stop);core=mean(values['CoreLoss'],begin,stop);solid=mean(values['SolidLoss'],begin,stop);cu=mean(values['StrandedLoss'],begin,stop)
 # Native induction sign is a reporting convention, inferred without an amplitude fit.
 induced=np.array([values[f'InducedVoltage(Phase{ph})'] for ph in 'ABC']);back=np.diff(flux,axis=1)/np.diff(t)
 k=(t[1:]>=begin+max(np.diff(t))*2)&(t[1:]<=stop);positive=np.linalg.norm(induced[:,1:][:,k]-back[:,k]);negative=np.linalg.norm(-induced[:,1:][:,k]-back[:,k]);sign=1 if positive<=negative else -1
 e=sign*induced;voltage=e+R*current;va=2/3*(voltage[0]-.5*voltage[1]-.5*voltage[2]);vb=(voltage[1]-voltage[2])/math.sqrt(3)
 pin_field=mean(np.sum(e*current,axis=0),begin,stop);pmech=torque_mean*200*math.pi/30
 energy_rel=abs(pin_field-pmech-solid)/max(abs(pin_field),abs(pmech),1.)
 mean_cu=1.5*R*I*I;available_power=pmech-core-10
 tt=t[window];phaseE=e[0,window];phaseFlux=flux[0,window];duration=tt[-1]-tt[0];we=2*np.pi*10
 fundamental=lambda v:float(np.hypot(2*np.trapezoid(v*np.cos(we*tt),tt)/duration,2*np.trapezoid(v*np.sin(we*tt),tt)/duration))
 emf=fundamental(phaseE);psi_fund=fundamental(phaseFlux)
 row=dict(name=name,temperature_C=T,current_dq_A=I,stop_s=stop,saved_time_points=len(t),
   torque_average_Nm=torque_mean,torque_min_Nm=float(values[torque][window].min()),torque_max_Nm=float(values[torque][window].max()),
   core_auxiliary_W=core,PM_resolved_eddy_W=solid,copper_active_native_W=cu,copper_total_geometric_W=mean_cu,
   current_id_abs_max_A=float(abs(id_[mask]).max()),current_iq_error_max_A=float(abs(iq[mask]-I).max()),
   periodicity=periodic,periodicity_pass=all(v<=.01 for v in periodic.values()),
   mean_lambda_d_Wb=mean(ld,begin,stop),mean_lambda_q_Wb=mean(lq,begin,stop),mean_flux_dq_torque_Nm=mean(values['dq_flux_torque_Nm'],begin,stop),
   phase_R_atT_ohm=R,phase_R_active_atT_ohm=Ractive,induction_report_sign_to_dlambda=sign,
   induction_discrete_derivative_relative_error=float(min(positive,negative)/max(np.linalg.norm(back[:,k]),1e-9)),
   full_terminal_voltage_vector_peak_V=float(np.hypot(va[window],vb[window]).max()),voltage_limit_V=200/np.sqrt(3),
   field_electrical_power_W=pin_field,field_mechanical_power_W=pmech,field_power_balance_relative_error=energy_rel,
   field_power_balance_scope='Resolved EM balance:induction power = moving-body torque*speed + PM eddy + mean stored-energy change. Core loss is auxiliary and copper is added separately.',
   illustrative_available_power_W=available_power,illustrative_efficiency=(available_power/(pin_field+mean_cu) if pin_field+mean_cu>1 else None),
   assumed_mechanical_loss_W=10.,PM_eddy_not_subtracted_twice=True,
   phase_backEMF_fundamental_peak_V=emf,phase_flux_fundamental_Wb=psi_fund,
   emf_vs_flux_derivative_relative_error=abs(emf-we*psi_fund)/max(emf,1e-9),
   native_quantities=groups,torque_expression=torque,position_expression=position)
 if I:
  row['active_copper_R_relative_error']=abs(cu/(1.5*I*I)-Ractive)/Ractive
  row['mean_torque_flux_relative_error']=abs(row['mean_flux_dq_torque_Nm']-torque_mean)/max(abs(torque_mean),1.)
 else:
  psi_static=next(p['psi_OC_Wb'] for p in read(P2/'AH_static_study.json')['conditional_exports'] if p['temperature_C']==T)
  row['backEMF_vs_static_OC_flux_relative_error']=abs(emf-we*psi_static)/max(emf,1e-9)
 with (folder/(name+'_waveforms.csv')).open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f);keys=list(values);w.writerow(['time_s',*keys]);w.writerows(np.column_stack([t,*[values[q] for q in keys]]))
 return row
