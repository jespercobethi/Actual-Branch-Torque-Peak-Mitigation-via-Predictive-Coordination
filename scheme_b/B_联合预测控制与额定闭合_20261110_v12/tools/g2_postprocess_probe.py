from g2_common import *
import traceback
Maxwell2d=setup_aedt();project=W2/'models/MaterialCoupon20C/MaterialCoupon20C.aedt';digest=sha(project)
app=None;report=dict(utc=utc(),status='RUNNING',attempts=[])
try:
 app=Maxwell2d(project=str(project),design='Coupon',version='2024.2',non_graphical=True,new_desktop=True)
 f=app.ofieldsreporter
 for kind in ['vector_one_array','scalar_components']:
  try:
   f.CalcStack('clear');f.EnterQty('H')
   if kind=='vector_one_array':f.EnterVector([0.,1.,0.]);f.CalcOp('Dot')
   else:
    f.CalcOp('ScalarX');f.EnterScalar(0.);f.CalcOp('*');f.EnterQty('H');f.CalcOp('ScalarY');f.EnterScalar(1.);f.CalcOp('*');f.CalcOp('+')
   f.EnterSurf('PMcoupon');f.CalcOp('Minimum');path=W2/'raw'/('post_probe_'+kind+'.fld')
   f.CalculatorWrite(str(path),['Solution:=','B800 : LastAdaptive'],['AzRight:=','-0.008'])
   value=float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())
   expected=next(q['actual_mean_H_A_m'] for q in read(P2/'material_coupon.json')['points'] if q['temperature_C']==20 and q['imposed_B_T']==.8)
   assert abs(value-expected)<max(1.,abs(expected)*1e-4)
   report['attempts'].append(dict(method=kind,pass_=True,H_min_A_m=value,uniform_mean_H_A_m=expected))
  except Exception as exc:report['attempts'].append(dict(method=kind,pass_=False,error=str(exc)))
 report.update(status='POSTPROCESS_PROBE_COMPLETE',selected_method=next((q['method'] for q in report['attempts'] if q['pass_']),None))
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(project_unchanged=sha(project)==digest,G1_unchanged=guard_G1());write(P2/'postprocess_probe.json',report)
assert report.get('selected_method') and report['project_unchanged']
progress('H_PROJECTION_API_VERIFIED',selected=report['selected_method'])
