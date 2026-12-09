"""Same hypothetical geometry, independently registered library B-H material.

Open-circuit flux fixes dq orientation; three loaded mesh levels then test
flux/torque convergence. No steel or magnet grade is identified from a real unit.
"""
from pathlib import Path
import os,sys,json,math,time,shutil,traceback,hashlib,re
import numpy as np
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
from motor_geometry import build_geometry,derive
ROOT=Path(__file__).resolve().parents[1]
c=json.loads((ROOT/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'))
lib=json.loads((ROOT/'em/material_library_receipt.json').read_text(encoding='utf-8'));geom=build_geometry(c)
assert hashlib.sha256(Path(lib['source']).read_bytes()).hexdigest()==lib['source_sha256']
source=Path('E:/B_remaining_20261108_v1/em/verified_mesh/H36P6_conditional_attempt04.aedt')
folder=source.parent.parent/'nonlinear_library';folder.mkdir(exist_ok=False)
project=folder/source.name;shutil.copy2(source,project)
shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'))
r=dict(status='RUNNING',design_id=c['design_id'],evidence='HYPOTHETICAL_GEOMETRY_LIBRARY_BH_UNIDENTIFIED_REAL_MATERIAL',project=str(project),steel_library=lib,mesh_points=[],full_G2_pass=False,source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'config/conditional_motor_library_v2.json',ROOT/'em/motor_geometry.py',ROOT/'em/material_library_receipt.json']})
app=None;started=time.time();stage='initialize'
def progress(s):
    global stage
    stage=s;(ROOT/'evidence/em_nonlinear_progress.json').write_text(json.dumps(dict(stage=s,elapsed_s=time.time()-started,loaded_meshes=len(r['mesh_points']))),encoding='utf-8');print(s,flush=True)
def flux(setup):
    fr=app.ofieldsreporter;phase={ph:0. for ph in 'ABC'};raw=[];variation=[]
    for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
    for coil in geom['coils']:
        fr.CalcStack('clear');fr.EnterQty('A');fr.CalcOp('ScalarZ');fr.EnterSurf(coil['name']);fr.CalcOp('Integrate')
        p=folder/(setup+'_'+coil['name']+'.fld');fr.CalculatorWrite(str(p),['Solution:=',setup+' : LastAdaptive'],variation)
        value=float(p.read_text().splitlines()[-1].strip());area=app.modeler[coil['name']].faces[0].area*1e-6
        contribution=value/area*(c['geometry']['stack_length_mm']/1000)*coil['turns']*coil['polarity']
        phase[coil['phase']]+=contribution;raw.append(dict(coil=coil['name'],Az_integral_SI=value,area_m2=area,contribution_Wb=contribution))
    vv=np.array([phase[p] for p in 'ABC']);ab=np.array([2/3*(vv[0]-.5*vv[1]-.5*vv[2]),(vv[1]-vv[2])/math.sqrt(3)])
    return ab,vv,raw
def solve(name):
    setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;setup.update()
    app.save_project();assert app.analyze_setup(name,cores=2),name
    conv=ROOT/('em/'+name+'_convergence.txt');stats=ROOT/('em/'+name+'_mesh.txt')
    app.export_convergence(name,output_file=str(conv));app.export_mesh_stats(name,output_file=str(stats))
    text=conv.read_text(errors='replace');criterion=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text)
    energy_converged=bool(criterion and all(float(v.strip())<=.5 for v in criterion.groups()))
    q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=name+' : LastAdaptive')
    _,yy=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
    ab,vv,raw=flux(name)
    return dict(setup=name,torque_Nm=float(np.ravel(yy)[0]),flux_alpha_beta_Wb=ab.tolist(),phase_flux_Wb=vv.tolist(),raw_flux_integrals=raw,energy_criterion_converged=energy_converged)
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    steel=app.materials.add_material('DW465_50_installed_library');steel.permeability=lib['BH_points'];steel.mass_density=7700;steel.conductivity=0
    assert app.assign_material(['Stator','RotorSteel'],steel.name)
    app.modeler['Stator'].solve_inside=True;app.modeler['RotorSteel'].solve_inside=True
    r['material_readback_BH']=steel.permeability.value
    assert np.allclose(np.asarray(r['material_readback_BH'],dtype=float),lib['BH_points'])
    for ph in 'ABC':app['I_'+ph]='0A'
    for b in app.boundaries:
        if b.name.startswith('Phase'):b.props['Current']='I_'+b.name[-1];b.update()
    progress('nonlinear_open_circuit')
    no=solve('NL_NoLoad');r['open_circuit']=no
    psi=np.array(no['flux_alpha_beta_Wb']);mag=float(np.linalg.norm(psi));assert mag>.001
    ed=psi/mag;eq=np.array([-ed[1],ed[0]]);r['psi_no_load_Wb']=mag;r['d_axis']=ed.tolist();r['q_axis']=eq.tolist()
    current=80*eq;abc=[current[0],-.5*current[0]+math.sqrt(3)/2*current[1],-.5*current[0]-math.sqrt(3)/2*current[1]]
    for ph,amp in zip('ABC',abc):app['I_'+ph]=f'{amp:.15g}A'
    mesh={m.name:m for m in app.mesh.meshoperations}
    for level,(hs,hg) in enumerate([(5,.5),(3,.33),(2,.2)],1):
        progress(f'nonlinear_q80_mesh_{level}')
        mesh['MotorLength'].props['MaxLength']=f'{hs}mm';mesh['MotorLength'].update()
        mesh['AirgapLength'].props['MaxLength']=f'{hg}mm';mesh['AirgapLength'].update()
        point=solve(f'NL_Q80_L{level}');point.update(level=level,steel_mesh_mm=hs,airgap_mesh_mm=hg)
        lam=np.array(point['flux_alpha_beta_Wb']);point['lambda_d_Wb']=float(lam@ed);point['lambda_q_Wb']=float(lam@eq)
        point['dq_flux_torque_Nm']=4.5*point['lambda_d_Wb']*80
        r['mesh_points'].append(point)
        (ROOT/'em/nonlinear_progress_results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    a,b=r['mesh_points'][-2:]
    r['last_torque_relative_change']=abs(a['torque_Nm']-b['torque_Nm'])/max(abs(b['torque_Nm']),1e-9)
    r['last_flux_vector_relative_change']=float(np.linalg.norm(np.array(a['flux_alpha_beta_Wb'])-b['flux_alpha_beta_Wb'])/max(np.linalg.norm(b['flux_alpha_beta_Wb']),1e-9))
    r['torque_flux_abs_relative_difference']=abs(abs(b['torque_Nm'])-abs(b['dq_flux_torque_Nm']))/max(abs(b['torque_Nm']),1e-9)
    r['torque_sign_consistent']=b['torque_Nm']*b['dq_flux_torque_Nm']>0
    r['conditional_static_flux_torque_mesh_target_met']=bool(r['last_torque_relative_change']<=.02 and r['last_flux_vector_relative_change']<=.02 and all(p['energy_criterion_converged'] for p in r['mesh_points']))
    r['status']='CONDITIONAL_NONLINEAR_STATIC_MOTOR_COMPLETE_FULL_G2_PENDING'
    export=derive(c,geom);export.update(psi_no_load_Wb=mag,Lq_apparent_Q80_H=b['lambda_q_Wb']/80,full_design_parameter_export_complete=False,evidence='CONDITIONAL_NONLINEAR_STATIC_FE',Ld_H=None,incremental_Ld_H=None,incremental_Lq_H=None)
    (ROOT/'em/nonlinear_conditional_export.json').write_text(json.dumps(export,indent=2),encoding='utf-8')
except Exception as e:
    r['status']='FAILED_OR_PARTIAL';r['failed_stage']=stage;r['error']=str(e);r['traceback']=traceback.format_exc()
finally:
    if app:
        try:r['vendor_messages']=[str(v) for v in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception:pass
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    r['elapsed_s']=time.time()-started
    if project.exists():r['project_sha256']=hashlib.sha256(project.read_bytes()).hexdigest()
    (ROOT/'em/nonlinear_library_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:r.get(k) for k in ['status','failed_stage','error','psi_no_load_Wb','last_torque_relative_change','last_flux_vector_relative_change']},ensure_ascii=True))
if r['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
