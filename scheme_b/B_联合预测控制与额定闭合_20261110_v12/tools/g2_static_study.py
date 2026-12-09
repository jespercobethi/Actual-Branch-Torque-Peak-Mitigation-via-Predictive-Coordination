from g2_native_builder import *
from g2_field_utils import *
import traceback
assert read(P2/'geometry_repair_audit.json')['status'].startswith('PASS')
assert read(P2/'material_coupon.json')['all_pass']
assert not (P2/'static_study.json').exists()
config=read(D2/'motor_definition.json');geometry=build_geometry(config)
core=[('OC',0,0),('Q80',0,80),('D60minus',-2,60),('D60plus',2,60),('Q60minus',0,58),('Q60plus',0,62)]
extra=[('Q60',0,60),('Q40',0,40),('Dneg40',-40,0),('Dneg80',-80,0),('Cross',-40,60),('Qneg80',0,-80)]
protocol=dict(utc=utc(),before_motor_outcomes=True,temperatures_C=[20,120],mesh_levels=[dict(steel_mm=5,gap_mm=.5),dict(steel_mm=3,gap_mm=.33),dict(steel_mm=2,gap_mm=.2)],
 core_points=core,extra_fine_points=extra,point_current_norm_max_A=80,dq_axis='First cold open-circuit flux fixes one axis for every later mesh and temperature',
 incremental_point_A=[0,60],central_difference_step_A=2,all_incremental_probes_stay_within_80A=True,
 adaptive_energy_target_percent=.1,max_passes=16,max_seconds_per_point=900,
 flux_and_torque_last_mesh_relative_limit=.02,inductance_last_mesh_relative_limit=.03,
 pass_definition='Verified numerical model and explicit operating-point capability; demag risks are reported and cannot be relabelled safe',
 new_design_Md_separate_from_G1_Mf=True)
write(D2/'static_study_protocol.json',protocol)
report=dict(utc=utc(),status='RUNNING',points=[],projects=[]);axis=None;app=None;started=time.monotonic()
try:
 for T in [20,120]:
  folder=W2/'models'/f'Static{T}C';folder.mkdir(exist_ok=False);project=folder/f'Static{T}C.aedt'
  progress('BUILDING_PARAMETRIC_MOTOR',temperature_C=T)
  app,model=make_static(project,T);write(E2/f'native_model_{T}C.json',model)
  mesh={m.name:m for m in app.mesh.meshoperations};source=read(W2/'materials'/f'N38UH_{T}C.json')
  for level,(steel,gap) in enumerate([(5,.5),(3,.33),(2,.2)],1):
   mesh['MotorLength'].props['MaxLength']=f'{steel}mm';assert mesh['MotorLength'].update()
   mesh['AirgapLength'].props['MaxLength']=f'{gap}mm';assert mesh['AirgapLength'].update()
   for name,id_,iq in core+(extra if level==3 else []):
    setup=f'M{level}_{name}';currents=current_frame(app,id_,iq,axis if axis is not None else [1.,0.])
    progress('STATIC_POINT',temperature_C=T,mesh_level=level,point=name,completed=len(report['points']),planned=48)
    conv=solve_static(app,setup,folder);fields=extract_static(app,setup,folder,axis if axis is not None else [1.,0.],geometry,config,with_demag=True)
    if axis is None:
     a=np.asarray(fields['flux_alpha_beta_Wb']);axis=(a/np.linalg.norm(a)).tolist();write(D2/'frozen_dq_axis.json',dict(utc=utc(),axis_d=axis,axis_q=[-axis[1],axis[0]],source_project=str(project),source_setup=setup,policy='Fixed from cold OC before loaded solves'))
     fields['lambda_dq_Wb']=[float(np.linalg.norm(a)),0.]
    row=dict(temperature_C=T,mesh_level=level,steel_mm=steel,gap_mm=gap,point=name,id_A=id_,iq_A=iq,phase_currents_A=currents,setup=setup,project=str(project),**conv,**fields)
    if row.get('demag_postprocessing_complete'):
     row['linearity_boundary_H_A_m']=source['linearity_boundary_1percent_Br_H_A_m'];row['minimum_recoil_linearity_margin_A_m']=row['minimum_H_parallel_A_m']-source['linearity_boundary_1percent_Br_H_A_m']
    report['points'].append(row);write(P2/'static_study_partial.json',report)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  app=setup_aedt()(project=str(project),design='H36P6_G2',version='2024.2',non_graphical=True,new_desktop=True)
  fields=extract_static(app,'M3_Qneg80',folder,axis,geometry,config,with_demag=False)
  last=report['points'][-1];assert abs(fields['torque_Nm']-last['torque_Nm'])<1e-4 and np.max(abs(np.asarray(fields['lambda_dq_Wb'])-last['lambda_dq_Wb']))<1e-7
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
  report['projects'].append(dict(project=str(project),sha256=digest,native_fields_reopened=True))
 checks=[];exports=[]
 for T in [20,120]:
  points=[p for p in report['points'] if p['temperature_C']==T]
  get=lambda level,name:next(p for p in points if p['mesh_level']==level and p['point']==name)
  matrices=[]
  for level in [1,2,3]:
   dd=(np.asarray(get(level,'D60plus')['lambda_dq_Wb'])-get(level,'D60minus')['lambda_dq_Wb'])/4
   dq=(np.asarray(get(level,'Q60plus')['lambda_dq_Wb'])-get(level,'Q60minus')['lambda_dq_Wb'])/4
   L=np.column_stack([dd,dq]);matrices.append(L)
  a,b=get(2,'Q80'),get(3,'Q80');flux=np.linalg.norm(np.asarray(a['lambda_dq_Wb'])-b['lambda_dq_Wb'])/np.linalg.norm(b['lambda_dq_Wb'])
  torque=abs(a['torque_Nm']-b['torque_Nm'])/abs(b['torque_Nm']);Ldiff=np.linalg.norm(matrices[-1]-matrices[-2])/np.linalg.norm(matrices[-1])
  reciprocity=abs(matrices[-1][0,1]-matrices[-1][1,0])/max(np.linalg.norm(matrices[-1]),1e-9)
  eig=np.linalg.eigvalsh((matrices[-1]+matrices[-1].T)/2)
  check=dict(T_C=T,flux_last_mesh_relative_change=float(flux),torque_last_mesh_relative_change=float(torque),L_last_mesh_relative_change=float(Ldiff),
      incremental_L_H=[m.tolist() for m in matrices],last_symmetric_L_eigenvalues_H=eig.tolist(),reciprocity_relative_difference=float(reciprocity),
      flux_mesh_pass=flux<=.02,torque_mesh_pass=torque<=.02,L_mesh_pass=Ldiff<=.03,L_positive_definite=bool(eig.min()>0))
  checks.append(check);oc=get(3,'OC');q=get(3,'Q80');d=get(3,'Dneg40')
  exports.append(dict(T_C=T,psi_OC_Wb=oc['lambda_dq_Wb'][0],Lq_apparent_Q80_H=(q['lambda_dq_Wb'][1]-oc['lambda_dq_Wb'][1])/80,
       Ld_apparent_Dneg40_H=(d['lambda_dq_Wb'][0]-oc['lambda_dq_Wb'][0])/-40,incremental_L_at_Id0_Iq60_H=matrices[-1].tolist(),
       static_Q80_torque_Nm=q['torque_Nm'],current_probes_within80A=True))
 report.update(status='STATIC_STUDY_COMPLETE',mesh_checks=checks,conditional_exports=exports,
   all_mesh_gates_pass=all(p['flux_mesh_pass'] and p['torque_mesh_pass'] and p['L_mesh_pass'] and p['L_positive_definite'] for p in checks),
   demag_postprocessing_complete=all(p.get('demag_postprocessing_complete',False) for p in report['points']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as exc:report['close_error']=str(exc)
 report.update(elapsed_s=time.monotonic()-started,G1_unchanged=guard_G1());write(P2/'static_study.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('STATIC_STUDY_COMPLETE',all_mesh_gates_pass=report['all_mesh_gates_pass'],demag_postprocessing_complete=report['demag_postprocessing_complete'])
