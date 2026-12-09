from g2_common import *
assert read(ROOT/'evidence/g2_close_owned_builder_session_process.json')['actual_exit_code']==0
path=ROOT/'tools/g2_native_builder.py';text=path.read_text(encoding='utf-8');before=sha(path)
(D2/'g2_native_builder_before_setup_order_fix.py').write_text(text,encoding='utf-8')
text=text.replace('def make_static(project,temperature):','_CONSTRUCTING_APP=None\n\ndef _make_static(project,temperature):\n global _CONSTRUCTING_APP')
anchor=" app.modeler.model_units='mm';"
assert text.count(anchor)==1;text=text.replace(anchor," _CONSTRUCTING_APP=app\n"+anchor)
old='app.save_project();assert app.validate_simple()==1'
assert text.count(old)==1;text=text.replace(old,"app.save_project()  # Full validation follows setup creation in solve_static.")
text+='''
def make_static(project,temperature):
 global _CONSTRUCTING_APP
 _CONSTRUCTING_APP=None
 try:
  result=_make_static(project,temperature)
  _CONSTRUCTING_APP=None
  return result
 except Exception:
  if _CONSTRUCTING_APP:
   try:_CONSTRUCTING_APP.save_project()
   except Exception:pass
   try:_CONSTRUCTING_APP.release_desktop(close_projects=True,close_desktop=True)
   except Exception:pass
  _CONSTRUCTING_APP=None
  raise
'''
path.write_text(text,encoding='utf-8');compile(text,str(path),'exec')
write(E2/'builder_order_fix.json',dict(utc=utc(),before_sha256=before,after_sha256=sha(path),
       failed_receipt_sha256=sha(ROOT/'evidence/g2_static_study_process.json'),
       change='Run native full validation only after an actual solve setup exists; close only owned builder sessions if construction fails',
       geometry_material_or_gate_changed=False,first_failed_project_preserved=True))
progress('BUILDER_VALIDATION_ORDER_FIXED')
