"""Create an actual conditional motor, solve and keep every failure receipt."""
from pathlib import Path
import sys,os,json,math,time,traceback,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).parent))
from motor_geometry import build_geometry
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
from ansys.aedt.core.generic.settings import settings
settings.enable_error_handler=False
WORK=Path('E:/B_remaining_20261108_v1/em')
WORK.mkdir(parents=True,exist_ok=True)
attempt=int(sys.argv[1]) if len(sys.argv)>1 else 1
project=WORK/f'H36P6_conditional_attempt{attempt:02}.aedt'
if project.exists(): raise FileExistsError('Refuse to replace an existing motor project')
c=json.loads((ROOT/'config/conditional_motor.json').read_text(encoding='utf-8'));geom=build_geometry(c)
r=dict(design_id=c['design_id'],scope=c['evidence'],solver_executed=False,field_solve_verified=False,full_G2_pass=False,project=str(project),stages=[])
app=None;started=time.time();stage='desktop'
def progress(s):
    global stage
    stage=s;r['stages'].append(s)
    (ROOT/'evidence/em_progress.json').write_text(json.dumps(dict(stage=s,elapsed_s=time.time()-started),indent=2),encoding='utf-8')
    print(s,flush=True)
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='Magnetostatic',version='2024.2',non_graphical=True,new_desktop=True,close_on_exit=True)
    app.modeler.model_units='mm'
    # The 2024.2 backend requires the named background material to exist first.
    vacuum=app.materials.add_material('vacuum');vacuum.permeability=1;vacuum.permittivity=1;vacuum.conductivity=0
    assert app.change_design_settings({'Background Material':'vacuum','ModelDepth':'180mm'})
    steel=app.materials.add_material('HYP_linear_steel_mu1000');steel.permeability=1000;steel.conductivity=0
    copper=app.materials.add_material('HYP_copper_20C');copper.conductivity=58000000;copper.permeability=1
    progress('stator_and_rotor')
    stator=app.modeler.create_circle([0,0,0],155,name='Stator',material=steel.name)
    bore=app.modeler.create_circle([0,0,0],105,name='StatorBore',material='vacuum')
    assert app.modeler.subtract(stator,bore,keep_originals=False)
    rotor=app.modeler.create_circle([0,0,0],104,name='RotorSteel',material=steel.name)
    hole=app.modeler.create_circle([0,0,0],37.5,name='ShaftHole',material='vacuum')
    assert app.modeler.subtract(rotor,hole,keep_originals=False)
    for item in geom['slots']:
        obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material='vacuum')
        assert obj and app.modeler.subtract(stator,obj,keep_originals=False)
    progress('twelve_oriented_magnets')
    rotor_names=[rotor.name]
    for item in geom['magnets']:
        material=app.materials.add_material('HYP_'+item['name']);material.permeability=1.05;material.conductivity=0
        Hc=1.22/(4e-7*math.pi*1.05)
        material.magnetic_coercivity=[-Hc,*item['magnetization_direction']]
        pm=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=material.name)
        pm.solve_inside=True
        assert pm and app.modeler.subtract(rotor,pm,keep_originals=True)
        rotor_names.append(pm.name)
    progress('seventy_two_coils_three_windings')
    winding={};current=80;phase_angle=math.pi/2
    # Fixed electrical load angle: a stated static operating point, not rated torque.
    for idx,ph in enumerate('ABC'):
        winding[ph]=app.assign_winding(current=current*math.cos(phase_angle-idx*2*math.pi/3),is_solid=False,parallel_branches=1,name='Phase'+ph)
        assert winding[ph]
    coils={ph:[] for ph in 'ABC'}
    for item in geom['coils']:
        obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=copper.name)
        # Magnetostatic stranded coils need an interior field mesh; the generic
        # PyAEDT conductor default was false and caused the saved solver failure.
        obj.solve_inside=True
        co=app.assign_coil([obj.name],conductors_number=item['turns'],polarity='Positive' if item['polarity']>0 else 'Negative',name='Exc_'+item['name'])
        assert co;coils[item['phase']].append(co.name)
    for ph in 'ABC':assert app.add_winding_coils(winding[ph].name,coils[ph])
    progress('boundary_mesh_setup')
    region=app.modeler.create_circle([0,0,0],200,name='OuterAir',material='vacuum')
    # Remove every material body from the air explicitly. A later encompassing
    # vacuum sheet can otherwise mask coil material and produce an unmeshed coil.
    material_names=[n for n in app.modeler.object_names if n!='OuterAir']
    assert app.modeler.subtract(region,material_names,keep_originals=True)
    outer_edges=[e.id for e in region.edges if e.length>1200]
    assert len(outer_edges)==1,'Outer boundary identification failed'
    assert app.assign_vector_potential(outer_edges,0,'Outer_Az0')
    torque=app.assign_torque(rotor_names,torque_name='RotorTorque');assert torque
    mesh=app.mesh.assign_length_mesh(rotor_names+['Stator'],inside_selection=True,maximum_length='5mm',maximum_elements=None,name='MotorLength')
    assert mesh
    setup=app.create_setup('MS_Coarse');setup.props['MaximumPasses']=8;setup.props['MinimumPasses']=2;setup.props['PercentError']=1;assert setup.update()
    assert app.save_project()
    r['objects']=list(app.modeler.object_names);r['windings']=list(winding);r['coil_boundaries']={p:len(v) for p,v in coils.items()};r['setup_names']=app.setup_names
    r['coil_solve_inside']={n:app.modeler[n].solve_inside for n in r['objects'] if n.startswith('Coil')}
    assert all(r['coil_solve_inside'].values())
    assert len(r['objects'])>=87 and sum(r['coil_boundaries'].values())==72
    progress('validate_design')
    r['validation_return']=app.validate_simple()
    progress('analyze_MS_Coarse');r['solver_executed']=True
    ok=app.analyze_setup('MS_Coarse',cores=2)
    r['analysis_return']=bool(ok)
    if not ok:raise RuntimeError('Maxwell analysis returned failure; inspect vendor messages')
    progress('read_nonzero_outputs')
    r['available_report_quantities']=app.post.available_report_quantities()
    q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name='MS_Coarse : LastAdaptive')
    if not q:raise RuntimeError('No field-solved torque output')
    r['torque_Nm']=q.data_real('RotorTorque.Torque')
    assert any(abs(x)>1e-8 for x in r['torque_Nm'])
    r['field_solve_verified']=True;r['status']='CONDITIONAL_MOTOR_FIRST_STATIC_SOLVE_PASS_G2_INCOMPLETE'
    app.save_project()
except Exception as exc:
    r['status']='FAILED_OR_BLOCKED';r['failed_stage']=stage;r['error']=str(exc);r['traceback']=traceback.format_exc()
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)]
        except Exception as e:r['message_error']=str(e)
        try:app.save_project()
        except Exception:pass
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    if project.is_file():r['project_sha256']=hashlib.sha256(project.read_bytes()).hexdigest();r['project_bytes']=project.stat().st_size
    r['elapsed_seconds']=time.time()-started
    (ROOT/f'em/em_run_receipt_attempt{attempt:02}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(json.dumps({k:r.get(k) for k in ['status','failed_stage','error','field_solve_verified','elapsed_seconds']},ensure_ascii=True),flush=True)
if r.get('status')=='FAILED_OR_BLOCKED':sys.exit(1)
