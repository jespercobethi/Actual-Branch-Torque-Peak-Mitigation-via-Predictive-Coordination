from pathlib import Path
import sys,os,json,shutil,time,traceback,hashlib
import numpy as np
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
source=Path('E:/B_remaining_20261108_v1/em/H36P6_conditional_attempt04.aedt')
folder=source.parent/'verified_mesh';folder.mkdir(exist_ok=False)
project=folder/source.name;shutil.copy2(source,project)
shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'))
assert hashlib.sha256(source.read_bytes()).digest()==hashlib.sha256(project.read_bytes()).digest()
r=dict(status='RUNNING',original_completed_field_results_preserved=True,source_project=str(source),project=str(project),mesh_rows=[],full_G2_pass=False)
app=None;stage='reopen';started=time.time()
def progress(s):
    global stage
    stage=s;(ROOT/'evidence/em_refine_progress.json').write_text(json.dumps(dict(stage=s,elapsed_s=time.time()-started,mesh_completed=len(r['mesh_rows']))),encoding='utf-8');print(s,flush=True)
def read_quantities(setup):
    values={};categories=app.post.available_quantities_categories(solution=setup+' : LastAdaptive')
    for cat in categories:
        quantities=app.post.available_report_quantities(solution=setup+' : LastAdaptive',quantities_category=cat)
        if any(t in cat.lower() for t in ['torque','flux','induct','energy']):
            values[cat]={}
            for name in quantities:
                try:
                    q=app.post.get_solution_data(expressions=[name],setup_sweep_name=setup+' : LastAdaptive')
                    if q:
                        _,yy=q.get_expression_data(name,formula='real',convert_to_SI=True)
                        values[cat][name]=np.asarray(yy).tolist()
                except Exception as e:values[cat][name]={'read_error':str(e)}
    return values
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    r['reopened_coils']=len([n for n in app.modeler.object_names if n.startswith('Coil')]);assert r['reopened_coils']==72
    assert all(app.modeler[n].solve_inside for n in app.modeler.object_names if n.startswith('Coil'))
    r['initial_solved_quantities']=read_quantities('MS_Coarse')
    torque=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name='MS_Coarse : LastAdaptive')
    _,yy=torque.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
    r['initial_torque_Nm']=np.asarray(yy).tolist();assert np.max(np.abs(yy))>1e-8
    r['nonzero_field_solve_readback_verified']=True
    progress('create_explicit_airgap_mesh_domain')
    gap=app.modeler.create_circle([0,0,0],105,name='Airgap',material='vacuum')
    inner=app.modeler.create_circle([0,0,0],104,name='GapInnerCut',material='vacuum')
    assert app.modeler.subtract(gap,inner,keep_originals=False)
    gap.solve_inside=True;assert app.modeler.subtract('OuterAir',gap,keep_originals=True)
    gapmesh=app.mesh.assign_length_mesh(['Airgap'],inside_selection=True,maximum_length='0.5mm',maximum_elements=None,name='AirgapLength')
    mesh=app.mesh.meshoperations[0]
    for level,(steel_h,gap_h) in enumerate([(5,.5),(3,.33),(2,.2)],1):
        progress(f'mesh_{level}_solve')
        mesh.props['MaxLength']=f'{steel_h}mm';mesh.update()
        gapmesh.props['MaxLength']=f'{gap_h}mm';gapmesh.update()
        name=f'MeshL{level}'
        setup=app.create_setup(name);setup.props['MaximumPasses']=10;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;setup.update()
        app.save_project();assert app.analyze_setup(name,cores=2),f'Analysis failed {name}'
        row=dict(level=level,steel_max_mm=steel_h,airgap_max_mm=gap_h,setup=name,quantities=read_quantities(name))
        q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=name+' : LastAdaptive')
        _,yy=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True);row['torque_Nm']=float(np.ravel(yy)[0])
        app.export_mesh_stats(name,output_file=str(ROOT/f'em/mesh_L{level}_stats.txt'))
        app.export_convergence(name,output_file=str(ROOT/f'em/mesh_L{level}_convergence.txt'))
        r['mesh_rows'].append(row)
        (ROOT/'em/mesh_progress_results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    a,b=r['mesh_rows'][-2:];r['last_torque_relative_change']=abs(b['torque_Nm']-a['torque_Nm'])/max(abs(b['torque_Nm']),1e-12)
    r['torque_three_mesh_target_met']=r['last_torque_relative_change']<=.02
    r['status']='CONDITIONAL_MAGNETOSTATIC_MODEL_SOLVED_AND_MESH_STUDIED'
    r['remaining_G2']=['no nonlinear material B-H or PM temperature curves','dq apparent/incremental inductance map and working-point export pending','rotating transient time-step convergence pending','independent analytic consistency not yet verified','iron/PM loss maps unavailable']
except Exception as e:
    r['status']='FAILED_OR_PARTIAL';r['failed_stage']=stage;r['error']=str(e);r['traceback']=traceback.format_exc()
finally:
    if app:
        try:r['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception:pass
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    r['elapsed_s']=time.time()-started
    if project.is_file():r['project_sha256']=hashlib.sha256(project.read_bytes()).hexdigest()
    (ROOT/'em/verified_mesh_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:r.get(k) for k in ['status','initial_torque_Nm','mesh_rows','last_torque_relative_change','error']},ensure_ascii=True),flush=True)
if r['status']=='FAILED_OR_PARTIAL':sys.exit(1)
