from common import *
import ast,re
old=(ROOT/'em/solve_br_sensitivity.py').read_text(encoding='utf-8')
text=old.replace("folder=WORK/'em/br_sensitivity'","folder=WORK/'em/br_sensitivity_v2'").replace("'B6_Br_sensitivity.aedt'","'B6_Br_sensitivity_v2.aedt'").replace("f'B6_Br{","f'B6v2_Br{").replace('br_sensitivity_protocol.json','br_sensitivity_protocol_v2.json').replace('br_sensitivity_progress.json','br_sensitivity_progress_v2.json').replace('em/br_partial.json','em/br_partial_v2.json').replace('em/br_sensitivity_receipt.json','em/br_sensitivity_receipt_v2.json')
helper='''
def native_coercivity(path,material):
 text=Path(path).read_text(encoding='utf-8',errors='strict')
 block=re.search(r"\\$begin\\s+'"+re.escape(material)+r"'(.+?)\\$end\\s+'"+re.escape(material)+r"'",text,re.S|re.I)
 assert block,material
 mag=re.search(r"Magnitude='([^']+)'",block.group(1));assert mag
 literal=mag.group(1);assert literal.endswith('A_per_meter'),literal
 value=float(literal[:-len('A_per_meter')])
 directions=[float(re.search(r"DirComp"+str(i)+r"='([^']+)'",block.group(1)).group(1)) for i in range(1,4)]
 return [value,*directions]
'''
text=text.replace("try:\n app=Maxwell2d",helper+"\ntry:\n app=Maxwell2d",1)
a="""  material=app.modeler[name].material_name;v=app.materials[material].magnetic_coercivity.value
  assert len(v)==4;initial[material]=[number(v[0]),*v[1:]]"""
b="""  material=app.modeler[name].material_name;v=native_coercivity(project,material)
  assert -1e6<v[0]<-8e5,(material,v)
  initial[material]=v
 result['original_native_coercivity_SI']=initial"""
assert a in text;text=text.replace(a,b)
a="""   app.materials[material].magnetic_coercivity=[fraction*v[0],*v[1:]]
   actual=app.materials[material].magnetic_coercivity.value;assert abs(number(actual[0])-fraction*v[0])<max(1e-6,abs(v[0])*1e-9)"""
b="""   assert app.materials[material].set_magnetic_coercivity(fraction*v[0],*v[1:])
  app.save_project()
  actual_native={material:native_coercivity(project,material) for material in initial}
  for material,v in initial.items():
   assert np.allclose(actual_native[material],[fraction*v[0],*v[1:]],rtol=1e-10,atol=1e-8),(material,actual_native[material],v)"""
assert a in text;text=text.replace(a,b)
anchor="  row=dict(setup=name,Br_multiplier=fraction,torque_Nm=float(np.ravel(torque)[0]),"
assert anchor in text
guard="""  scalar_torque=float(np.ravel(torque)[0]);reference_torque=next(p['torque_Nm'] for p in dq['points'] if p['id_A']==0 and p['iq_A']==80)
  assert np.isfinite(scalar_torque) and scalar_torque*reference_torque>0 and abs(scalar_torque)<1.2*abs(reference_torque),(scalar_torque,reference_torque)
  if fraction==1:assert abs(scalar_torque-reference_torque)/abs(reference_torque)<.01,'Baseline did not reproduce original dq80 torque within preregistered1percent'
  result['last_native_material_SI_readback']=actual_native
"""
text=text.replace(anchor,guard+anchor)
text=text.replace("temperature_C_mapping_unavailable=True,","temperature_C_mapping_unavailable=True,native_SI_saved_project_readback_required=True,baseline_torque_relative_tolerance=.01,")
ast.parse(text);target=ROOT/'em/solve_br_sensitivity_v2.py';assert not target.exists();target.write_text(text,encoding='utf-8')
write(ROOT/'reports/br_v1_rejection.json',dict(status='REJECT_ALL_V1_BR_SENSITIVITY_RESULTS',utc=utc(),v1_process_actual_exit=0,
 reason='Native saved coercivity was positive about1e15A/m instead of negative about9e5A/m; cached high-level property readback did not preserve native signed decimal magnitude. Torque about1e12Nm invalid despite energy convergence and normal exit.',
 v1_receipt_preserved=True,v1_model_excluded_from_design_and_ratings=True,original_v4_project_untouched=True,
 v2_fix='Read exact signed SI magnitude/direction from native saved project; direct set_magnetic_coercivity; verify saved native properties before EVERY solve; original80A torque reproduction gate before later points',
 no_real_temperature_curve_invented=True))
print('BR_V2_PREPARED_NATIVE_SI_GATE')
