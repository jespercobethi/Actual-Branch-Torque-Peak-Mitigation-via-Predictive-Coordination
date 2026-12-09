from pathlib import Path
import os,json,hashlib,csv,numpy as np,time
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
root=Path(__file__).resolve().parents[1];project=Path('E:/B_remaining_optimization_20261109_v4/em/transient_v8_long_fine/B4_rotating_loss.aedt');setup='B8_Q80_dt0125_MeshFine'
before=hashlib.sha256(project.read_bytes()).hexdigest();receipt=dict(status='READ_ONLY_NATIVE_PROJECT_REOPEN_RUNNING',project=str(project),sha256_before=before,checks={});start=time.time()
rows=list(csv.DictReader((root/f'em/{setup}_verified_waveforms.csv').open(encoding='utf-8')));expected={key:np.array([float(r[key]) for r in rows]) for key in rows[0]}
app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
try:
    names=app.modeler.object_names;receipt['object_count']=len(names);receipt['coil_count']=sum(n.startswith('Coil') for n in names);pm=[n for n in names if n.startswith('PM')];receipt['PM_body_frames']={n:app.modeler[n].part_coordinate_system for n in pm}
    assert len(names)==89 and receipt['coil_count']==72 and len(pm)==12 and all(v.startswith('B4_CS_PM') for v in receipt['PM_body_frames'].values())
    receipt['winding_bindings']={}
    for ph in 'ABC':
        b=next(b for b in app.boundaries if b.name=='Phase'+ph);props=dict(b.props);receipt['winding_bindings'][ph]=props
        assert str(props['Type'])=='Current' and 'B4_Ipk*cos' in str(props['Current']) and str(props['IsSolid']).lower() in ['false','0']
    receipt['inactive_resistance_field_interpretation']='SavedResistance1ohm is an inactive Current-type field, NOT the geometricmotorphaseR; see v242officialwindingtype table. TotalmotorR/loss/voltagecome from independentlycheckedgeometry.'
    receipt['official_winding_type_fields']='https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/AssigningaWindingSetupforaTransientSolver.htm'
    receipt['design_variables']={name:str(app.variable_manager[name].expression) for name in ['B4_Ipk','B4_fe','B4_BandN','B4_thetaq']}
    assert receipt['design_variables']['B4_Ipk']=='80A' and receipt['design_variables']['B4_BandN']=='1200'
    receipt['material_assignment']={n:app.modeler[n].material_name for n in ['Stator','RotorSteel',pm[0],'Coil00T']}
    steel=app.materials[receipt['material_assignment']['Stator']];receipt['embedded_steel_permeability']=steel.permeability.value
    receipt['native_setup_properties']=dict(app.get_setup(setup).props)
    for expression in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','InputCurrent(PhaseA)','FluxLinkage(PhaseA)','InducedVoltage(PhaseA)']:
        data=app.post.get_solution_data(expressions=expression,setup_sweep_name=setup+' : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data
        t,v=data.get_expression_data(expression,convert_to_SI=True);t=np.asarray(t).ravel();v=np.asarray(v).ravel();assert len(t)==1601
        difference=float(abs(v-expected[expression]).max());assert abs(t-expected['time_s']).max()<1e-10 and difference<1e-8;receipt['checks'][expression]=dict(points=len(t),maximum_difference=difference)
    receipt['status']='PASS_NATIVE_REOPEN_GEOMETRY_BINDINGS_AND_SOLVED_SCALAR_READBACK'
finally:app.release_desktop(close_projects=True,close_desktop=True)
receipt['sha256_after']=hashlib.sha256(project.read_bytes()).hexdigest();receipt['project_file_unchanged']=receipt['sha256_after']==before;assert receipt['project_file_unchanged']
receipt['elapsed_s']=time.time()-start;target=root/'em/native_fine_project_readback_v2.json';assert not target.exists();target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print(json.dumps({k:v for k,v in receipt.items() if k not in ['embedded_steel_permeability','native_setup_properties','winding_bindings','PM_body_frames']},indent=2))
