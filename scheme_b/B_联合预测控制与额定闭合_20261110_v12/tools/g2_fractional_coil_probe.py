from g2_common import *
import traceback,numpy as np
folder=W2/'models/FractionalCoilProbe';folder.mkdir(exist_ok=False);project=folder/'FractionalCoilProbe.aedt'
app=None;report=dict(utc=utc(),status='RUNNING',purpose='Verify exact half-coil ampere-turn representation before60degree periodic motor reduction')
try:
 app=setup_aedt()(project=str(project),design='HalfCoil',solution_type='Magnetostatic',version='2024.2',non_graphical=True,new_desktop=True)
 app.modeler.model_units='mm';vac=app.materials.add_material('vacuum');vac.permeability=1;vac.permittivity=1;vac.conductivity=0
 app.change_design_settings({'Background Material':'vacuum','ModelDepth':'180mm'})
 cu=app.materials.add_material('Cu');cu.permeability=1;cu.conductivity=58e6
 winding=app.assign_winding(current=80,is_solid=False,parallel_branches=1,name='PhaseProbe');names=[]
 for name,x,polarity in [('Outgoing',-12,'Positive'),('Return',8,'Negative')]:
  obj=app.modeler.create_polyline([[x,-3,0],[x+4,-3,0],[x+4,3,0],[x,3,0]],cover_surface=True,close_surface=True,name=name,material=cu.name);obj.solve_inside=True
  coil=app.assign_coil([name],conductors_number=1.5,polarity=polarity,name='Exc_'+name);assert coil;names.append(coil.name)
 assert app.add_winding_coils(winding.name,names)
 air=app.modeler.create_circle([0,0,0],25,name='Air',material=vac.name);app.modeler.subtract(air,['Outgoing','Return'],keep_originals=True)
 assert app.assign_vector_potential([e.id for e in air.edges if e.length>140],0,'Az0')
 setup=app.create_setup('Probe');setup.props['MaximumPasses']=8;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;setup.update();app.save_project()
 report['native_validation']=app.validate_simple();report['native_coil_boundaries']=[dict(name=b.name,props=dict(b.props)) for b in app.boundaries if b.name.startswith('Exc_')]
 assert report['native_validation']==1
 assert app.analyze_setup('Probe',cores=1,tasks=1,blocking=False);begin=time.monotonic()
 while app.desktop_class.are_there_simulations_running:
  if time.monotonic()-begin>300:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Half-coil300s')
  time.sleep(3)
 values={};f=app.ofieldsreporter
 for name in ['Outgoing','Return']:
  f.CalcStack('clear');f.EnterQty('J');f.CalcOp('ScalarZ');f.EnterSurf(name);f.CalcOp('Integrate')
  path=folder/(name+'_ampere_turn.fld');f.CalculatorWrite(str(path),['Solution:=','Probe : LastAdaptive'],[])
  values[name]=float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())
 assert abs(abs(values['Outgoing'])-120)<1e-3 and abs(values['Outgoing']+values['Return'])<1e-3
 report.update(status='PASS_FRACTIONAL_COIL_EXACT_AMPERE_TURNS',integrated_J_A=values,expected_magnitude_A=120,turns=1.5,winding_current_A=80)
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'fractional_coil_probe.json',report)
if not report['status'].startswith('PASS'):raise SystemExit(1)
progress('HALF_COIL_AMPERE_TURNS_VERIFIED',ampere_turns=values)
