from g4_native import *
from g4_geometry_snapshot import build_geometry
W2=MATERIALS.parent

def area(points):
 return abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(points,points[1:]+points[:1])))/2 if len(points)>=3 else 0.

def clipped(points):
 p=[list(q) for q in points]
 for fn in [lambda q:q[1],lambda q:math.sqrt(3)/2*q[0]-.5*q[1]]:
  out=[]
  if not p:return []
  for a,b in zip(p,p[1:]+p[:1]):
   fa,fb=fn(a),fn(b);ia,ib=fa>=-1e-9,fb>=-1e-9
   if ia:out.append(a)
   if ia!=ib:
    t=fa/(fa-fb);out.append([a[i]+t*(b[i]-a[i]) for i in range(3)])
  p=[]
  for a in out:
   if not p or np.linalg.norm(np.asarray(a)-p[-1])>1e-8:p.append(a)
  if len(p)>1 and np.linalg.norm(np.asarray(p[0])-p[-1])<1e-8:p.pop()
 return p if area(p)>1e-7 else []

def make_sector_static(project,T,c):
 # Fractional-turn interface was verified in frozen G2; new source outputs are independent.
 app=setup_aedt()(project=str(project),design='G2Sector',solution_type='Magnetostatic',version='2024.2',non_graphical=True,new_desktop=True)
 g=c['geometry'];geometry=build_geometry(c);record=read(W2/'materials'/f'N38AH_{T}C.json')
 app.modeler.model_units='mm';vac=app.materials.add_material('vacuum');vac.permeability=1;vac.permittivity=1;vac.conductivity=0
 app.change_design_settings({'Background Material':'vacuum','ModelDepth':f"{g['stack_length_mm']}mm"})
 steel=app.materials.add_material('G2_DW465');steel.permeability=read(W2/'materials/DW465_50_source.json')['BH_points'];steel.mass_density=7700;steel.conductivity=0
 cu=app.materials.add_material('G2_Cu');cu.permeability=1;cu.conductivity=58e6
 def crop(obj):
  tool=app.modeler.create_polyline([[0,0,0],[1000,0,0],[500,500*math.sqrt(3),0]],cover_surface=True,close_surface=True,name='Crop_'+obj.name,material=vac.name)
  assert app.modeler.intersect([obj.name,tool.name],keep_originals=False)
  return app.modeler[obj.name]
 stator=app.modeler.create_circle([0,0,0],g['stator_outer_radius_mm'],name='Stator',material=steel.name)
 bore=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='Bore',material=vac.name);assert app.modeler.subtract(stator,bore,keep_originals=False);stator=crop(stator)
 for item in geometry['slots']:
  pts=clipped(item['points'])
  if not pts:continue
  obj=app.modeler.create_polyline(pts,cover_surface=True,close_surface=True,name=item['name'],material=vac.name);assert obj and app.modeler.subtract(stator,obj,keep_originals=False)
 rotor=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='RotorSteel',material=steel.name)
 hole=app.modeler.create_circle([0,0,0],g['rotor_shaft_radius_mm'],name='Hole',material=vac.name);assert app.modeler.subtract(rotor,hole,keep_originals=False);rotor=crop(rotor)
 rotor_names=['RotorSteel'];magnets=[]
 for item in geometry['magnets']:
  pts=clipped(item['points'])
  if not pts:continue
  assert abs(area(pts)/area(item['points'])-1)<1e-7,'PM conductor must not be cut by the sector boundary'
  mat=app.materials.add_material(f'G2_N38AH_{T}_'+item['name']);mat.permeability=record['BH_points'];mat.conductivity=c['materials']['magnet']['conductivity_axial_S_m'];mat.mass_density=c['materials']['magnet']['density_kg_m3']
  mat.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],*item['magnetization_direction'])
  obj=app.modeler.create_polyline(pts,cover_surface=True,close_surface=True,name=item['name'],material=mat.name);obj.solve_inside=True
  assert app.modeler.subtract(rotor,obj,keep_originals=True);rotor_names.append(obj.name);magnets.append(dict(item,points=pts))
 assert len(magnets)==2
 winds={};coils=[];links={ph:[] for ph in 'ABC'}
 for ph in 'ABC':app['I_'+ph]='0A';winds[ph]=app.assign_winding(current='I_'+ph,is_solid=False,parallel_branches=1,name='Phase'+ph)
 for item in geometry['coils']:
  pts=clipped(item['points'])
  if not pts:continue
  ratio=area(pts)/area(item['points']);ratio=1. if abs(ratio-1)<1e-7 else .5 if abs(ratio-.5)<1e-7 else ratio
  assert ratio in [1.,.5]
  obj=app.modeler.create_polyline(pts,cover_surface=True,close_surface=True,name=item['name'],material=cu.name);obj.solve_inside=True
  coil=app.assign_coil([obj.name],conductors_number=item['turns']*ratio,polarity='Positive' if item['polarity']>0 else 'Negative',name='Exc_'+item['name']);assert coil
  links[item['phase']].append(coil.name);coils.append(dict(item,points=pts,turns=item['turns']*ratio,area_fraction=ratio))
 for ph in 'ABC':assert app.add_winding_coils(winds[ph].name,links[ph]);assert abs(sum(q['turns'] for q in coils if q['phase']==ph)-12)<1e-8
 gap=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='AirGap',material=vac.name);hole=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='GapInner',material=vac.name);app.modeler.subtract(gap,hole,keep_originals=False);gap=crop(gap)
 air=app.modeler.create_circle([0,0,0],200,name='OuterAir',material=vac.name);air=crop(air)
 assert app.modeler.subtract(air,[n for n in app.modeler.object_names if n!='OuterAir'],keep_originals=True)
 outer=[e.id for e in air.edges if abs(math.hypot(*e.midpoint[:2])-200)<1e-5 and e.length>100];assert len(outer)==1;assert app.assign_vector_potential(outer,0,'Outer_Az0')
 sides=[{},{}]
 for name in app.modeler.object_names:
  for edge in app.modeler[name].edges:
   p=edge.midpoint;verts=[v.position for v in edge.vertices]
   if len(verts)!=2:continue
   for side,ang in enumerate([0.,math.pi/3]):
    ex,ey=math.cos(ang),math.sin(ang)
    if all(abs(ex*v[1]-ey*v[0])<1e-5 and ex*v[0]+ey*v[1]>=-1e-6 for v in verts):
     radii=[math.hypot(*v[:2]) for v in verts];key=tuple(round(x,5) for x in sorted(radii))
     if radii[0]!=radii[1]:sides[side].setdefault(key,dict(id=edge.id,r=sorted(radii),reverse=radii[0]>radii[1]))
 assert set(sides[0])==set(sides[1]),(list(sides[0]),list(sides[1]))
 pairs=[]
 for i,key in enumerate(sorted(sides[0])):
  a,b=sides[0][key],sides[1][key];bound=app.assign_master_slave(a['id'],b['id'],reverse_master=a['reverse'],reverse_slave=b['reverse'],same_as_master=False,boundary=f'AP{i:02d}');assert bound
  pairs.append(dict(radial_interval_mm=key,independent=a,dependent=b,anti_periodic=True))
 assert app.assign_torque(rotor_names,torque_name='RotorTorque')
 assert app.mesh.assign_length_mesh(rotor_names+['Stator'],inside_selection=True,maximum_length='5mm',maximum_elements=None,name='MotorLength')
 assert app.mesh.assign_length_mesh(['AirGap'],inside_selection=True,maximum_length='.5mm',maximum_elements=None,name='AirgapLength')
 app.modeler['Stator'].solve_inside=True;app.modeler['RotorSteel'].solve_inside=True
 app.save_project()
 return app,dict(geometry,coils=coils,magnets=magnets,sector_multiplier=6,sector_angle_deg=60),dict(objects=app.modeler.object_names,periodic_pairs=pairs,coils=coils,magnets=magnets,
      physical_turns_per_full_coil=3,half_region_equivalent_turns=1.5,magnet_conductors_uncut=True,static_report_manual_multiplier=6)
