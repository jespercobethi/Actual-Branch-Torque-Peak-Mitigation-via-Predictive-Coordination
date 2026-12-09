from g2_common import *
from g2_field_utils_v2 import scalar_write
import copy,numpy as np,traceback
source=read(P2/'static_study_v2.json');assert source['status']=='STATIC_STUDY_COMPLETE'
assert read(P2/'postprocess_probe_v2.json')['status'].startswith('PASS')
assert not (P2/'static_study_complete.json').exists()
geometry=read(D2/'geometry.json');report=copy.deepcopy(source);app=None;started=time.monotonic()
try:
 for T in [20,120]:
  project=next(Path(q['project']) for q in source['projects'] if f'Static{T}C' in q['project']);digest=sha(project)
  app=setup_aedt()(project=str(project),design='H36P6_G2',version='2024.2',non_graphical=True,new_desktop=True)
  fieldsource=read(W2/'materials'/f'N38UH_{T}C.json');knee=fieldsource['linearity_boundary_1percent_Br_H_A_m']
  folder=W2/'raw'/f'demag_{T}C';folder.mkdir(exist_ok=False)
  for row in report['points']:
   if row['temperature_C']!=T:continue
   variation=[]
   for ph in 'ABC':variation += ['I_'+ph+':=',f'{row["phase_currents_A"][ph]:.16g}A']
   extrema=[];f=app.ofieldsreporter
   for magnet in geometry['magnets']:
    f.CalcStack('clear');f.EnterQty('H');f.EnterVector(magnet['magnetization_direction']);f.CalcOp('Dot');f.EnterSurf(magnet['name']);f.CalcOp('Minimum')
    H=scalar_write(app,row['setup'],folder/(row['setup']+'_'+magnet['name']+'_Hmin.fld'),variation)
    extrema.append(dict(object=magnet['name'],minimum_H_parallel_A_m=H))
   row.update(PM_H_parallel_minima=extrema,minimum_H_parallel_A_m=min(p['minimum_H_parallel_A_m'] for p in extrema),
       linearity_boundary_H_A_m=knee,minimum_recoil_linearity_margin_A_m=min(p['minimum_H_parallel_A_m'] for p in extrema)-knee,
       demag_postprocessing_complete=True,demag_postprocess_v1_error_preserved=row.get('demag_postprocessing_error'))
   progress('RECOVER_STORED_DEMAG_FIELDS',T_C=T,setup=row['setup'],margin_A_m=row['minimum_recoil_linearity_margin_A_m'])
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
 report.update(status='STATIC_STUDY_AND_DEMAG_POSTPROCESS_COMPLETE',demag_postprocessing_complete=True,
    irreversible_demagnetization_history_not_modelled=True,screening_scope='Minimum projected H versus1% departure from selected-curve recoil line; finite static points, not a real-batch safety guarantee',
    all_static_recoil_linearity_checks_pass=all(p['minimum_recoil_linearity_margin_A_m']>=0 for p in report['points']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(postprocess_elapsed_s=time.monotonic()-started,G1_unchanged=guard_G1());write(P2/'static_study_complete.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('STATIC_DEMAG_RECOVERED',all_linearity_checks_pass=report['all_static_recoil_linearity_checks_pass'])
