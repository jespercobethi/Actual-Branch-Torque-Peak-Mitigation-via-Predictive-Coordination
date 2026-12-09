"""New G4 full-circle magnetostatic builder; all native output stays on E.

Algorithms derive from frozen G2 builders, with independent output/configuration.
No former executable entrypoint is imported or run.
"""
import math
import time
import re
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT, W34, read, sha, guard, event

HERE=Path(__file__).resolve().parent
MATERIALS=Path('E:/B_G2_em_20261113_v1/materials')


def setup_aedt():
    from ansys.aedt.core.generic.settings import settings
    settings.enable_error_handler=False
    settings.enable_global_log_file=False
    settings.enable_local_log_file=False
    from ansys.aedt.core import Maxwell2d
    return Maxwell2d


def geometry(config,angle_deg=0):
    from g4_geometry_snapshot import build_geometry
    g=build_geometry(config)
    a=math.radians(angle_deg);c,s=math.cos(a),math.sin(a)
    for magnet in g['magnets']:
        magnet['points']=[[c*p[0]-s*p[1],s*p[0]+c*p[1],0.] for p in magnet['points']]
        x,y,_=magnet['magnetization_direction'];magnet['magnetization_direction']=[c*x-s*y,s*x+c*y,0.]
    return g


def make_static(project,config,temperature,angle_deg=0):
    g=config['geometry'];geom=geometry(config,angle_deg)
    record=read(MATERIALS/f'N38AH_{temperature}C.json');steel_record=read(MATERIALS/'DW465_50_source.json')
    app=setup_aedt()(project=str(project),design='G4_Full_Static',solution_type='Magnetostatic',
                     version='2024.2',non_graphical=True,new_desktop=True)
    try:
        app.modeler.model_units='mm'
        vac=app.materials.add_material('vacuum');vac.permeability=1;vac.permittivity=1;vac.conductivity=0
        assert app.change_design_settings({'Background Material':'vacuum','ModelDepth':f"{g['stack_length_mm']}mm"})
        steel=app.materials.add_material('G4_DW465_50');steel.permeability=steel_record['BH_points']
        steel.mass_density=config['materials']['steel']['density_kg_m3'];steel.conductivity=0
        copper=app.materials.add_material('G4_Copper');copper.permeability=1
        copper.conductivity=config['materials']['copper']['conductivity_S_m']*config['winding']['fill_factor_assumed']/(1+.00393*(temperature-20))
        copper.mass_density=config['materials']['copper']['density_kg_m3']
        stator=app.modeler.create_circle([0,0,0],g['stator_outer_radius_mm'],name='Stator',material=steel.name)
        bore=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='StatorBore',material=vac.name)
        assert app.modeler.subtract(stator,bore,keep_originals=False)
        rotor=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='RotorSteel',material=steel.name)
        hole=app.modeler.create_circle([0,0,0],g['rotor_shaft_radius_mm'],name='ShaftHole',material=vac.name)
        assert app.modeler.subtract(rotor,hole,keep_originals=False)
        for item in geom['slots']:
            obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=vac.name)
            assert obj and app.modeler.subtract(stator,obj,keep_originals=False)
        names=['RotorSteel'];materials={}
        for item in geom['magnets']:
            mat=app.materials.add_material(f'G4_N38AH_{temperature}C_'+item['name'])
            mat.permeability=record['BH_points'];mat.mass_density=config['materials']['magnet']['density_kg_m3']
            mat.conductivity=config['materials']['magnet']['conductivity_axial_S_m']
            assert mat.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],*item['magnetization_direction'])
            obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=mat.name)
            assert obj;obj.solve_inside=True;obj.part_coordinate_system='Global'
            assert app.modeler.subtract(rotor,obj,keep_originals=True)
            names.append(obj.name);materials[obj.name]=mat.name
        winding={};coils={p:[] for p in 'ABC'}
        for ph in 'ABC':
            app['I_'+ph]='0A'
            winding[ph]=app.assign_winding(current='I_'+ph,is_solid=False,parallel_branches=1,name='Phase'+ph)
            assert winding[ph]
        for item in geom['coils']:
            obj=app.modeler.create_polyline(item['points'],cover_surface=True,close_surface=True,name=item['name'],material=copper.name)
            assert obj;obj.solve_inside=True
            coil=app.assign_coil([obj.name],conductors_number=item['turns'],
                                 polarity='Positive' if item['polarity']>0 else 'Negative',name='Exc_'+item['name'])
            assert coil;coils[item['phase']].append(coil.name)
        for ph in 'ABC':assert app.add_winding_coils(winding[ph].name,coils[ph])
        gap=app.modeler.create_circle([0,0,0],g['stator_bore_radius_mm'],name='AirGap',material=vac.name)
        inside=app.modeler.create_circle([0,0,0],g['rotor_outer_radius_mm'],name='GapInside',material=vac.name)
        assert app.modeler.subtract(gap,inside,keep_originals=False)
        air=app.modeler.create_circle([0,0,0],200,name='OuterAir',material=vac.name)
        assert app.modeler.subtract(air,[n for n in app.modeler.object_names if n!='OuterAir'],keep_originals=True)
        outer=[e.id for e in air.edges if e.length>1200];assert len(outer)==1
        assert app.assign_vector_potential(outer,0,'Outer_Az0')
        assert app.assign_torque(names,torque_name='RotorTorque')
        assert app.mesh.assign_length_mesh(names+['Stator'],inside_selection=True,maximum_length='5mm',maximum_elements=None,name='MotorLength')
        assert app.mesh.assign_length_mesh(['AirGap'],inside_selection=True,maximum_length='.5mm',maximum_elements=None,name='AirgapLength')
        app.modeler['Stator'].solve_inside=True;app.modeler['RotorSteel'].solve_inside=True
        assert len(app.modeler.object_names)==88
        app.save_project()
        return app,geom,dict(project=str(project),design_id=config['design_id'],temperature_C=temperature,
                             rotor_mechanical_angle_deg=angle_deg,objects=app.modeler.object_names,
                             PM_materials=materials,coil_counts={k:len(v) for k,v in coils.items()})
    except BaseException:
        try:app.save_project()
        except Exception:pass
        app.release_desktop(close_projects=True,close_desktop=True)
        raise


def current_frame(app,id_A,iq_A,axis,max_probe_A=83):
    ed=np.asarray(axis);eq=np.array([-ed[1],ed[0]]);ab=id_A*ed+iq_A*eq
    abc=[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]
    if math.hypot(id_A,iq_A)>max_probe_A:raise ValueError('Requested field probe exceeds its frozen coverage')
    for ph,value in zip('ABC',abc):app['I_'+ph]=f'{value:.16g}A'
    return dict(zip('ABC',map(float,abc)))


def solve_static(app,name,folder):
    setup=app.create_setup(name)
    setup.props['MaximumPasses']=16;setup.props['MinimumPasses']=2;setup.props['PercentError']=.1
    assert setup.update();assert app.validate_simple()==1
    app.save_project();begin=time.monotonic()
    assert app.analyze_setup(name,cores=4,tasks=1,blocking=False)
    time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        elapsed=time.monotonic()-begin
        if elapsed>900:
            app.desktop_class.stop_simulations(clean_stop=True)
            raise TimeoutError('G4 native point exceeded frozen 900s budget')
        event('g4_native','SOLVING',setup=name,elapsed_s=elapsed);time.sleep(5)
    path=folder/(name+'_convergence.txt')
    app.export_convergence(name,output_file=str(path))
    text=path.read_text(encoding='utf-8',errors='replace')
    m=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text)
    assert m,'Missing native adaptive convergence output'
    energy=[float(x.strip()) for x in m.groups()]
    assert all(x<=.1 for x in energy),('Native adaptive target not met',energy)
    return dict(solve_elapsed_s=time.monotonic()-begin,convergence=str(path),native_energy_criteria=energy,energy_converged=True)


def scalar_write(app,setup,path,variation):
    app.ofieldsreporter.CalculatorWrite(str(path),['Solution:=',setup+' : LastAdaptive'],variation)
    return float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())


def extract_static(app,setup,folder,axis,geom,config):
    f=app.ofieldsreporter;variation=[]
    for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
    phase={ph:0. for ph in 'ABC'};raw=[];length=config['geometry']['stack_length_mm']*.001
    for coil in geom['coils']:
        area=app.modeler[coil['name']].faces[0].area*1e-6
        f.CalcStack('clear');f.EnterQty('A');f.CalcOp('ScalarZ');f.EnterSurf(coil['name']);f.CalcOp('Integrate')
        path=folder/(setup+'_'+coil['name']+'.fld')
        integral=scalar_write(app,setup,path,variation)
        contribution=integral/area*length*coil['turns']*coil['polarity']
        phase[coil['phase']]+=contribution
        raw.append(dict(coil=coil['name'],area_m2=area,Az_integral=integral,phase_flux_contribution_Wb=contribution))
    abc=np.array([phase[p] for p in 'ABC'])
    ab=np.array([2/3*(abc[0]-.5*abc[1]-.5*abc[2]),(abc[1]-abc[2])/math.sqrt(3)])
    ed=np.asarray(axis);eq=np.array([-ed[1],ed[0]])
    data=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=setup+' : LastAdaptive')
    assert data
    _,values=data.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
    extrema=[]
    for magnet in geom['magnets']:
        f.CalcStack('clear');f.EnterQty('H');f.EnterVector(magnet['magnetization_direction'])
        f.CalcOp('Dot');f.EnterSurf(magnet['name']);f.CalcOp('Minimum')
        H=scalar_write(app,setup,folder/(setup+'_'+magnet['name']+'_Hparallel_min.fld'),variation)
        extrema.append(dict(object=magnet['name'],minimum_H_parallel_A_m=H))
    return dict(phase_flux_Wb=phase,flux_alpha_beta_Wb=ab.tolist(),lambda_dq_Wb=[float(ab@ed),float(ab@eq)],
                torque_Nm=float(np.ravel(values)[0]),raw_coil_integrals=raw,PM_H_parallel_minima=extrema,
                minimum_H_parallel_A_m=min(x['minimum_H_parallel_A_m'] for x in extrema),
                demag_postprocessing_complete=True)
