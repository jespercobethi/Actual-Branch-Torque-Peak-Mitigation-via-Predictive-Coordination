from g2_common import *
import math,sys,numpy as np
sys.path.insert(0,str(D2))
from motor_geometry_v2 import build_geometry,derive

_CONSTRUCTING_APP=None

def _make_static(project,temperature):
 global _CONSTRUCTING_APP
 Maxwell2d=setup_aedt();c=read(D2/'motor_definition_v2_AH.json');g=c['geometry'];geom=build_geometry(c)
 record=read(W2/'materials'/f'N38AH_{temperature}C.json');steel_record=read(W2/'materials/DW465_50_source.json')
 app=Maxwell2d(project=str(project),design='H36P6_G2',solution_type='Magnetostatic',version='2024.2',non_graphical=True,new_desktop=True)
 _CONSTRUCTING_APP=app
 app.modeler.model_units='mm';vac=app.materials.add_material('vacuum');vac.permeability=1;vac.permittivity=1;vac.conductivity=0
 assert app.change_design_settings({'Background Material':'vacuum','ModelDepth':f"{g['stack_length_mm']}mm"})
 steel=app.materials.add_material('G2_DW465_50');steel.permeability=steel_record['BH_points'];steel.mass_density=c['materials']['steel']['density_kg_m3'];steel.conductivity=0
 copper=app.materials.add_material('G2_Copper20C');copper.permeability=1;copper.conductivity=c['materials']['copper']['conductivity_S_m'];copper.mass_density=c['materials']['copper']['density_kg_m3']
 stator=app.modeler.create_circle([0,0,0],g['stator_outer_radius_mm'],name='Stator',material=steel.name)
 bore=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='StatorBore',material=vac.name);assert app.modeler.subtract(stator,bore,keep_originals=False)
 rotor=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='RotorSteel',material=steel.name)
 hole=app.modeler.create_circle([0,0,0],g['rotor_shaft_radius_mm'],name='ShaftHole',material=vac.name);assert app.modeler.subtract(rotor,hole,keep_originals=False)
 for item in geom['slots']:
  obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=vac.name);assert obj and app.modeler.subtract(stator,obj,keep_originals=False)
 rotor_names=['RotorSteel'];materials={}
 for item in geom['magnets']:
  mat=app.materials.add_material(f'G2_N38AH_{temperature}C_'+item['name']);mat.permeability=record['BH_points'];mat.mass_density=c['materials']['magnet']['density_kg_m3'];mat.conductivity=c['materials']['magnet']['conductivity_axial_S_m']
  assert mat.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],*item['magnetization_direction'])
  obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=mat.name);assert obj
  obj.solve_inside=True;obj.part_coordinate_system='Global';assert app.modeler.subtract(rotor,obj,keep_originals=True)
  rotor_names.append(obj.name);materials[obj.name]=mat.name
 winding={};coils={p:[] for p in 'ABC'}
 for ph in 'ABC':
  app['I_'+ph]='0A';winding[ph]=app.assign_winding(current='I_'+ph,is_solid=False,parallel_branches=1,name='Phase'+ph);assert winding[ph]
 for item in geom['coils']:
  obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=copper.name);assert obj;obj.solve_inside=True
  coil=app.assign_coil([obj.name],conductors_number=item['turns'],polarity='Positive' if item['polarity']>0 else 'Negative',name='Exc_'+item['name']);assert coil
  coils[item['phase']].append(coil.name)
 for ph in 'ABC':assert app.add_winding_coils(winding[ph].name,coils[ph])
 gap=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='AirGap',material=vac.name)
 inside=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='GapInside',material=vac.name);assert app.modeler.subtract(gap,inside,keep_originals=False)
 air=app.modeler.create_circle([0,0,0],200,name='OuterAir',material=vac.name)
 names=[name for name in app.modeler.object_names if name!='OuterAir'];assert app.modeler.subtract(air,names,keep_originals=True)
 outer=[e.id for e in air.edges if e.length>1200];assert len(outer)==1;assert app.assign_vector_potential(outer,0,'Outer_Az0')
 assert app.assign_torque(rotor_names,torque_name='RotorTorque')
 assert app.mesh.assign_length_mesh(rotor_names+['Stator'],inside_selection=True,maximum_length='5mm',maximum_elements=None,name='MotorLength')
 assert app.mesh.assign_length_mesh(['AirGap'],inside_selection=True,maximum_length='.5mm',maximum_elements=None,name='AirgapLength')
 app.modeler['Stator'].solve_inside=True;app.modeler['RotorSteel'].solve_inside=True
 assert len(app.modeler.object_names)==88
 app.save_project()  # Full validation follows setup creation in solve_static.
 return app,dict(design_id=c['design_id'],temperature_C=temperature,objects=app.modeler.object_names,PM_materials=materials,
                  coil_boundaries={ph:len(v) for ph,v in coils.items()},stack_length_mm=g['stack_length_mm'],
                  geometry_sha256=sha(D2/'geometry.json'),material_curve_sha256=record['block_sha256'])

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
