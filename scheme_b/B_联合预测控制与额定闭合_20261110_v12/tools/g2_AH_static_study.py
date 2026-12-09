from g2_sector_builder_AH import *
import copy,traceback
helper=ROOT/'tools/g2_field_utils_sector4.py'
assert not helper.exists();helper.write_text((ROOT/'tools/g2_field_utils_v2.py').read_text(encoding='utf-8').replace('cores=1,tasks=1','cores=4,tasks=1'),encoding='utf-8')
from g2_field_utils_sector4 import current_frame,solve_static,extract_static
assert read(P2/'AH_anchor.json')['all_pass'];assert not (P2/'AH_static_study.json').exists()
c=read(D2/'motor_definition_v2_AH.json');axis=read(D2/'frozen_dq_axis_AH.json')['axis_d']
full=build_geometry(c);sector=copy.deepcopy(full);sector['coils']=[];sector['magnets']=[]
for item in full['coils']:
 pts=clipped(item['points'])
 if pts:
  frac=area(pts)/area(item['points']);frac=1. if abs(frac-1)<1e-7 else .5;sector['coils'].append(dict(item,points=pts,turns=item['turns']*frac))
for item in full['magnets']:
 pts=clipped(item['points'])
 if pts:sector['magnets'].append(dict(item,points=pts))
core=[('OC',0,0),('Q80',0,80),('D60minus',-2,60),('D60plus',2,60),('Q60minus',0,58),('Q60plus',0,62)]
extra=[('Q60',0,60),('Q40',0,40),('Dneg40',-40,0),('Dneg80',-80,0),('Cross',-40,60),('Qneg80',0,-80)]
middle=[('OC',0,0),('Q80',0,80),('Cross',-40,60),*core[2:]]
write(D2/'AH_static_protocol.json',dict(utc=utc(),before_remaining_AH_outcomes=True,design_id=c['design_id'],
 temperatures_C=[20,120],mesh_levels=[[5,.5],[3,.33],[2,.2]],core_points=core,extra_fine_points=extra,
 heldout_temperature_C=80,heldout_points=middle,temperature_prediction='Linear interpolation of20C/120C exports; no refit from80C',
 flux_torque_mesh_limit=.02,each_L_diagonal_mesh_limit=.03,incremental_matrix_reciprocity_limit=.05,
 temperature_holdout_relative_limit=.05,all_probe_norms_within80A=True,cores=4,
 material_curve_and_G1_unchanged=True))
def equivalent(fields):
 out=copy.deepcopy(fields);out['raw_sector_torque_Nm']=fields['torque_Nm'];out['torque_Nm']*=6
 for key in ['flux_alpha_beta_Wb','lambda_dq_Wb']:out[key]=(6*np.asarray(fields[key])).tolist()
 out['phase_flux_Wb']={k:6*v for k,v in fields['phase_flux_Wb'].items()};return out
report=dict(utc=utc(),status='RUNNING',points=[],projects=[]);app=None;started=time.monotonic()
try:
 for T in [20,120,80]:
  if T==20:
   project=W2/'models/AHAnchorSector/AHAnchorSector.aedt';folder=project.parent
   app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=True)
  else:
   folder=W2/'models'/f'AHStatic{T}C';folder.mkdir(exist_ok=False);project=folder/f'AHStatic{T}C.aedt';app,sector,_=make_sector(project,T)
  mesh={m.name:m for m in app.mesh.meshoperations};curve=read(W2/'materials'/f'N38AH_{T}C.json')
  for level,(steel,gap) in enumerate([(5,.5),(3,.33),(2,.2)],1):
   if T==80 and level!=3:continue
   mesh['MotorLength'].props['MaxLength']=f'{steel}mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f'{gap}mm';mesh['AirgapLength'].update()
   points=middle if T==80 else core+(extra if level==3 else [])
   for name,id_,iq in points:
    setup=f'AH{T}_M{level}_{name}';currents=current_frame(app,id_,iq,axis)
    if T==20 and level==1 and name in ['OC','Q80']:
     anchor=next(p for p in read(P2/'AH_anchor.json')['points'] if p['model']=='Sector' and p['point']==name)
     fields=equivalent(anchor['fields']);setup=name;conv=dict(reused_anchor=True,energy_converged=True)
    else:
     progress('AH_STATIC_POINT',T_C=T,level=level,point=name,completed=len(report['points']),planned=55)
     conv=solve_static(app,setup,folder);fields=equivalent(extract_static(app,setup,folder,axis,sector,c,with_demag=True))
    row=dict(design_id=c['design_id'],temperature_C=T,mesh_level=level,point=name,id_A=id_,iq_A=iq,phase_currents_A=currents,
       setup=setup,project=str(project),sector_multiplier=6,steel_mm=steel,gap_mm=gap,**conv,**fields)
    assert row['demag_postprocessing_complete'];row['linearity_boundary_H_A_m']=curve['linearity_boundary_1percent_Br_H_A_m']
    row['minimum_recoil_linearity_margin_A_m']=row['minimum_H_parallel_A_m']-row['linearity_boundary_H_A_m']
    report['points'].append(row);write(P2/'AH_static_partial.json',report)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  report['projects'].append(dict(temperature_C=T,project=str(project),sha256=digest))
  guard_G1()
 checks=[];exports=[]
 for T in [20,120,80]:
  get=lambda level,name:next(p for p in report['points'] if p['temperature_C']==T and p['mesh_level']==level and p['point']==name)
  matrices=[]
  for level in ([3] if T==80 else [1,2,3]):
   dd=(np.asarray(get(level,'D60plus')['lambda_dq_Wb'])-get(level,'D60minus')['lambda_dq_Wb'])/4
   dq=(np.asarray(get(level,'Q60plus')['lambda_dq_Wb'])-get(level,'Q60minus')['lambda_dq_Wb'])/4;matrices.append(np.column_stack([dd,dq]))
  L=matrices[-1];eig=np.linalg.eigvalsh((L+L.T)/2);rec=abs(L[0,1]-L[1,0])/np.linalg.norm(L)
  data=dict(temperature_C=T,L_incremental_H=L.tolist(),L_symmetric_eigenvalues_H=eig.tolist(),reciprocity_relative_error=float(rec),
       positive_definite=bool(eig.min()>0),reciprocity_pass=bool(rec<=.05))
  if T!=80:
   a,b=get(2,'Q80'),get(3,'Q80');aoc,boc=get(2,'OC'),get(3,'OC')
   fd=np.linalg.norm(np.asarray(a['lambda_dq_Wb'])-b['lambda_dq_Wb'])/np.linalg.norm(b['lambda_dq_Wb'])
   psid=np.linalg.norm(np.asarray(aoc['lambda_dq_Wb'])-boc['lambda_dq_Wb'])/np.linalg.norm(boc['lambda_dq_Wb'])
   td=abs(a['torque_Nm']-b['torque_Nm'])/abs(b['torque_Nm']);Ld=abs(np.diag(matrices[-1])-np.diag(matrices[-2]))/abs(np.diag(matrices[-1]))
   data.update(flux_last_mesh_relative_change=float(fd),OC_flux_last_mesh_relative_change=float(psid),torque_last_mesh_relative_change=float(td),
       each_L_diagonal_last_mesh_relative_change=Ld.tolist(),mesh_pass=bool(fd<=.02 and psid<=.02 and td<=.02 and Ld.max()<=.03))
  checks.append(data);oc=get(3,'OC');q=get(3,'Q80')
  exports.append(dict(temperature_C=T,psi_OC_Wb=oc['lambda_dq_Wb'][0],incremental_L_at_Id0_Iq60_H=L.tolist(),
       Lq_apparent_Q80_H=(q['lambda_dq_Wb'][1]-oc['lambda_dq_Wb'][1])/80,static_Q80_torque_Nm=q['torque_Nm']))
 holdouts=[]
 for name in ['OC','Q80','Cross']:
  get=lambda T:next(p for p in report['points'] if p['temperature_C']==T and p['mesh_level']==3 and p['point']==name)
  a,b,v=get(20),get(120),get(80);pred=.4*np.asarray(a['lambda_dq_Wb'])+.6*np.asarray(b['lambda_dq_Wb']);err=np.linalg.norm(pred-v['lambda_dq_Wb'])/np.linalg.norm(v['lambda_dq_Wb'])
  tp=.4*a['torque_Nm']+.6*b['torque_Nm'];terr=abs(tp-v['torque_Nm'])/max(abs(v['torque_Nm']),1.)
  holdouts.append(dict(point=name,flux_relative_error=float(err),torque_relative_error=float(terr),passed=bool(err<=.05 and abs(tp-v['torque_Nm'])<=max(.5,.05*abs(v['torque_Nm'])))))
 report.update(status='AH_STATIC_STUDY_COMPLETE',mesh_checks=checks,temperature_holdouts=holdouts,conditional_exports=exports,
    all_mesh_and_L_gates_pass=all(p.get('mesh_pass',True) and p['positive_definite'] and p['reciprocity_pass'] for p in checks),
    all_temperature_holdouts_pass=all(p['passed'] for p in holdouts),
    all_sampled_recoil_linearity_checks_pass=all(p['minimum_recoil_linearity_margin_A_m']>=0 for p in report['points']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(elapsed_s=time.monotonic()-started,G1_unchanged=guard_G1());write(P2/'AH_static_study.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('AH_STATIC_STUDY_COMPLETE',mesh_pass=report['all_mesh_and_L_gates_pass'],temperature_holdout_pass=report['all_temperature_holdouts_pass'],recoil_pass=report['all_sampled_recoil_linearity_checks_pass'])
