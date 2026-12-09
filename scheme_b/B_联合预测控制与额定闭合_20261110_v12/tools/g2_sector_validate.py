from g2_sector_builder import *
from g2_field_utils_v2 import current_frame,solve_static,extract_static
import traceback
assert not (P2/'sector_validation.json').exists();guard_G1()
reference=read(P2/'static_study_v2_partial.json');config=read(D2/'motor_definition.json');axis=read(D2/'frozen_dq_axis.json')['axis_d']
refs=[p for p in reference['points'] if p['temperature_C']==20 and p['point'] in ['OC','Q80']];assert len(refs)==6
write(D2/'sector_validation_protocol.json',dict(utc=utc(),before_sector_outcomes=True,angle_deg=60,multiplier=6,anti_periodic=True,
        comparison_points='OC and Q80 at all3full-model mesh levels',flux_vector_relative_tolerance=.02,torque_relative_tolerance=.02,
        low_torque_absolute_tolerance_Nm=.5,coil_equivalence_probe=str(P2/'fractional_coil_probe.json'),
        cores=4,physical_parameters_and_full_model_unchanged=True))
folder=W2/'models/Sector20C';folder.mkdir(exist_ok=False);project=folder/'Sector20C.aedt';app=None
report=dict(utc=utc(),status='RUNNING',points=[])
try:
 app,geometry,model=make_sector(project,20);write(E2/'sector_native_model.json',model)
 mesh={m.name:m for m in app.mesh.meshoperations}
 for level,(steel,gap) in enumerate([(5,.5),(3,.33),(2,.2)],1):
  mesh['MotorLength'].props['MaxLength']=f'{steel}mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f'{gap}mm';mesh['AirgapLength'].update()
  for name,iq in [('OC',0.),('Q80',80.)]:
   setup=f'S{level}_{name}';current_frame(app,0,iq,axis);progress('SECTOR_REFERENCE_SOLVE',level=level,point=name)
   # Keep the original numerical convergence target; use the available4cores.
   s=app.create_setup(setup);s.props['MaximumPasses']=16;s.props['MinimumPasses']=2;s.props['PercentError']=.1;s.update();assert app.validate_simple()==1;app.save_project()
   begin=time.monotonic();assert app.analyze_setup(setup,cores=4,tasks=1,blocking=False);time.sleep(2)
   while app.desktop_class.are_there_simulations_running:
    if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Sector900s')
    progress('SECTOR_SOLVING',level=level,point=name,elapsed_s=time.monotonic()-begin);time.sleep(5)
   fields=extract_static(app,setup,folder,axis,geometry,config,with_demag=True)
   full=next(p for p in refs if p['mesh_level']==level and p['point']==name)
   flux=6*np.asarray(fields['flux_alpha_beta_Wb']);torque=6*fields['torque_Nm']
   ferr=float(np.linalg.norm(flux-full['flux_alpha_beta_Wb'])/np.linalg.norm(full['flux_alpha_beta_Wb']));terr=abs(torque-full['torque_Nm'])/max(abs(full['torque_Nm']),1.)
   point=dict(level=level,point=name,flux_alpha_beta_full_equivalent_Wb=flux.tolist(),torque_full_equivalent_Nm=torque,
       flux_relative_error=ferr,torque_relative_error=terr,flux_pass=ferr<=.02,
       torque_pass=abs(torque-full['torque_Nm'])<=max(.5,.02*abs(full['torque_Nm'])),solve_elapsed_s=time.monotonic()-begin,
       sector_fields=fields,full_reference_torque_Nm=full['torque_Nm'])
   report['points'].append(point);write(P2/'sector_validation_partial.json',report);print(json.dumps({k:v for k,v in point.items() if k!='sector_fields'}),flush=True)
 report.update(status='SECTOR_REFERENCE_COMPARISON_COMPLETE',all_pass=all(p['flux_pass'] and p['torque_pass'] for p in report['points']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'sector_validation.json',report)
if not report.get('all_pass'):raise SystemExit(1)
progress('SECTOR_FULL_MODEL_EQUIVALENCE_PASS',points=len(report['points']))
