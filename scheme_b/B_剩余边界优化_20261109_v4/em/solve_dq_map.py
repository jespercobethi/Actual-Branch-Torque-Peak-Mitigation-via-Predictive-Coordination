"""Fresh copied Maxwell project: nonlinear dq map and differential reciprocity audit."""
from pathlib import Path
import os,json,shutil,hashlib,time,traceback,math,re
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
PREV=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
import sys
sys.path.insert(0,str(PREV/'em'))
from motor_geometry import build_geometry
c=json.loads((PREV/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'))
geometry=build_geometry(c);lib=json.loads((PREV/'em/material_library_receipt.json').read_text(encoding='utf-8'))
source=Path('E:/B_remaining_20261108_v1/em/nonlinear_library/H36P6_conditional_attempt04.aedt')
folder=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map');folder.mkdir(parents=True,exist_ok=False)
project=folder/'B4_DQ_map.aedt';shutil.copy2(source,project);shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'))
points=[(d,q) for d in [-40,0,40] for q in [0,40,80]]+[(d,80) for d in [-2,-1,1,2]]+[(0,q) for q in [78,79,81,82]]
plan=dict(status='FIXED_BEFORE_DQ_SOLVES',points_phase_peak_A=points,finite_difference_steps_A=[2,1],mesh_steel_mm=2,mesh_airgap_mm=.2,
    original_design_id=c['design_id'],new_evidence_id='B4_DQ_MAP_20261109',material_source_sha256=lib['source_sha256'],
    target_differential_step_change=.03,target_cross_reciprocity=.05,temperature_C=20,conditional_material_only=True)
(ROOT/'config/dq_map_protocol.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
result=dict(status='RUNNING',project=str(project),plan=plan,points=[],source_project_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),full_G2_pass=False)
app=None;start=time.time();stage='open'
def progress(value):
    global stage
    stage=value;(ROOT/'evidence/dq_progress.json').write_text(json.dumps(dict(stage=stage,points=len(result['points']),elapsed_s=time.time()-start)),encoding='utf-8');print(stage,flush=True)
def extract_flux(setup,areas):
    phase=dict.fromkeys('ABC',0.);raw=[];fr=app.ofieldsreporter
    variation=[]
    for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
    for coil in geometry['coils']:
        fr.CalcStack('clear');fr.EnterQty('A');fr.CalcOp('ScalarZ');fr.EnterSurf(coil['name']);fr.CalcOp('Integrate')
        file=folder/f"{setup}_{coil['name']}.fld";fr.CalculatorWrite(str(file),['Solution:=',setup+' : LastAdaptive'],variation)
        value=float(file.read_text(encoding='utf-8-sig').splitlines()[-1].strip())
        contribution=value/areas[coil['name']]*.18*coil['turns']*coil['polarity'];phase[coil['phase']]+=contribution
        raw.append(dict(coil=coil['name'],Az_integral=value,contribution_Wb=contribution))
    p=np.array([phase[ph] for ph in 'ABC']);return np.array([2/3*(p[0]-.5*p[1]-.5*p[2]),(p[1]-p[2])/math.sqrt(3)]),p,raw
def solve(name,abc,areas):
    for ph,current in zip('ABC',abc):app['I_'+ph]=f'{current:.15g}A'
    setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update()
    app.save_project();assert app.analyze_setup(name,cores=2)
    conv=ROOT/f'em/{name}_convergence.txt';app.export_convergence(name,output_file=str(conv))
    q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=name+' : LastAdaptive')
    _,v=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
    flux,phase,raw=extract_flux(name,areas)
    text=conv.read_text(encoding='utf-8',errors='replace');match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text)
    return dict(setup=name,torque_Nm=float(np.ravel(v)[0]),flux_ab_Wb=flux.tolist(),phase_flux_Wb=phase.tolist(),raw_coil_integrals=raw,
        adaptive_energy_converged=bool(match and all(float(x.strip())<=.5 for x in match.groups())))
try:
    progress('opening_copied_project');app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    result['material_BH_readback']=app.materials['DW465_50_installed_library'].permeability.value
    assert np.allclose(result['material_BH_readback'],lib['BH_points'])
    result['material_units']=dict(H=app.materials['DW465_50_installed_library'].permeability.hunit,B=app.materials['DW465_50_installed_library'].permeability.bunit)
    areas={coil['name']:app.modeler[coil['name']].faces[0].area*1e-6 for coil in geometry['coils']}
    progress('open_circuit_axis');no=solve('B4_Open',[0,0,0],areas);result['open_circuit']=no
    psi=np.asarray(no['flux_ab_Wb']);ed=psi/np.linalg.norm(psi);eq=np.array([-ed[1],ed[0]]);result['axes']=dict(d=ed.tolist(),q=eq.tolist(),psi_Wb=float(np.linalg.norm(psi)))
    for i,(id_,iq) in enumerate(points):
        name=f'B4_DQ_{i:02}';progress(f'dq_point_{i+1}_of_{len(points)}')
        if id_==iq==0:point=dict(no)
        else:
            ab=id_*ed+iq*eq;point=solve(name,[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]],areas)
        flux=np.asarray(point['flux_ab_Wb']);point.update(id_A=id_,iq_A=iq,lambda_d_Wb=float(flux@ed),lambda_q_Wb=float(flux@eq))
        point['fundamental_dq_torque_Nm']=4.5*(point['lambda_d_Wb']*iq-point['lambda_q_Wb']*id_)
        result['points'].append(point)
        (ROOT/'em/dq_map_partial.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    lookup={(p['id_A'],p['iq_A']):p for p in result['points']};matrices={}
    for h in [2,1]:
        dd=np.array([(lookup[h,80][k]-lookup[-h,80][k])/(2*h) for k in ['lambda_d_Wb','lambda_q_Wb']])
        dq=np.array([(lookup[0,80+h][k]-lookup[0,80-h][k])/(2*h) for k in ['lambda_d_Wb','lambda_q_Wb']])
        matrices[str(h)]=np.column_stack([dd,dq]).tolist()
    a,b=np.asarray(matrices['2']),np.asarray(matrices['1']);reciprocity=abs(b[0,1]-b[1,0])/max(np.linalg.norm(b),1e-12)
    result.update(status='CONDITIONAL_NONLINEAR_DQ_MAP_AND_LOCAL_INCREMENTAL_MATRIX_SOLVED',incremental_dq_H=matrices,
        local_matrix_positive_definite=bool(np.linalg.eigvalsh((b+b.T)/2).min()>0),finite_difference_step_relative_change=float(np.linalg.norm(b-a)/max(np.linalg.norm(b),1e-12)),cross_reciprocity_relative_residual=float(reciprocity),
        all_adaptive_energy_converged=all(p['adaptive_energy_converged'] for p in result['points']),
        scope='One frozen rotor angle,20C source-library nonlinear steel. A local differential matrix and9-point grid do not close angle/transient/loss/temperature/physical-material gates.')
except Exception as e:
    result.update(status='FAILED_OR_PARTIAL',stage=stage,error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:result['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception as e:result['save_error']=str(e)
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:result['release_error']=str(e)
    result['elapsed_s']=time.time()-start
    (ROOT/'em/dq_map_receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k in ['status','stage','error','finite_difference_step_relative_change','cross_reciprocity_relative_residual']},ensure_ascii=True))
if result['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
