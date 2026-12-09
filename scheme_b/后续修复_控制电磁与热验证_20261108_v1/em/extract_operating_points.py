"""Open-circuit flux defines dq axes; extract grouped conditional FE parameters."""
from pathlib import Path
import os,json,math,time,shutil,traceback,hashlib
import numpy as np
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
geom=json.loads((ROOT/'em/geometry_readiness.json').read_text(encoding='utf-8'))
derived=json.loads((ROOT/'em/geometric_motor_export.json').read_text(encoding='utf-8'))
source=Path('E:/B_remaining_20261108_v1/em/verified_mesh/H36P6_conditional_attempt04.aedt')
folder=source.parent.parent/'working_points';folder.mkdir(exist_ok=False)
project=folder/source.name;shutil.copy2(source,project)
shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'))
r=dict(status='RUNNING',project=str(project),design_id=geom['design_id'],points=[],full_G2_pass=False,evidence='CONDITIONAL_LINEAR_MAGNETOSTATIC_MODEL',axis_definition='Open-circuit fundamental phase-flux Clarke vector; current is phase peak')
app=None;stage='open';started=time.time()
def progress(s):
    global stage
    stage=s;(ROOT/'evidence/em_working_point_progress.json').write_text(json.dumps(dict(stage=s,elapsed_s=time.time()-started,completed=len(r['points']))),encoding='utf-8');print(s,flush=True)
def clarke(v):return np.array([2/3*(v[0]-.5*v[1]-.5*v[2]),(v[1]-v[2])/math.sqrt(3)])
def phase_flux(setup):
    fr=app.ofieldsreporter;phase={p:0. for p in 'ABC'};raw=[]
    variation=[]
    for name in ['I_A','I_B','I_C']:variation.extend([name+':=',str(app[name])])
    for coil in geom['coils']:
        fr.CalcStack('clear');fr.EnterQty('A');fr.CalcOp('ScalarZ');fr.EnterSurf(coil['name']);fr.CalcOp('Integrate')
        target=folder/f"{setup}_{coil['name']}.fld"
        fr.CalculatorWrite(str(target),['Solution:=',setup+' : LastAdaptive'],variation)
        value=float(target.read_text().splitlines()[-1].strip())
        area=app.modeler[coil['name']].faces[0].area*1e-6
        contribution=value/area*.18*coil['turns']*coil['polarity']
        phase[coil['phase']]+=contribution
        raw.append(dict(coil=coil['name'],Az_area_integral_SI=value,area_m2=area,signed_phase_flux_contribution_Wb=contribution))
    return np.array([phase[p] for p in 'ABC']),raw
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    for ph in 'ABC':app['I_'+ph]='0A'
    for boundary in app.boundaries:
        if boundary.name.startswith('Phase'):
            boundary.props['Current']='I_'+boundary.name[-1];assert boundary.update()
    ed=None;eq=None
    for name,id_,iq_ in [('NoLoad',0,0),('D40',40,0),('D80',80,0),('Q40',0,40),('Q80',0,80)]:
        progress(name+'_solve')
        if name=='NoLoad':abc=np.zeros(3)
        else:
            ab=id_*ed+iq_*eq;abc=np.array([ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]])
        for ph,current in zip('ABC',abc):app['I_'+ph]=f'{current:.15g}A'
        setup=app.create_setup('Op_'+name);setup.props['MaximumPasses']=10;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;setup.update()
        app.save_project();assert app.analyze_setup(setup.name,cores=2)
        progress(name+'_flux_integrals')
        flux,raw=phase_flux(setup.name);abflux=clarke(flux)
        if name=='NoLoad':
            assert np.linalg.norm(abflux)>.001,'No-load fundamental flux is too small'
            ed=abflux/np.linalg.norm(abflux);eq=np.array([-ed[1],ed[0]])
            r['d_axis_alpha_beta']=ed.tolist();r['q_axis_alpha_beta']=eq.tolist()
            r['psi_pm_fundamental_Wb']=float(np.linalg.norm(abflux))
        q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=setup.name+' : LastAdaptive')
        _,yy=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
        fd=float(abflux@ed);fq=float(abflux@eq);torque=float(np.ravel(yy)[0])
        row=dict(name=name,id_phase_peak_A=id_,iq_phase_peak_A=iq_,phase_peak_currents_A=abc.tolist(),phase_flux_Wb=flux.tolist(),lambda_d_Wb=fd,lambda_q_Wb=fq,torque_Nm=torque,coenergy_dq_torque_Nm=4.5*(fd*iq_-fq*id_),coil_integrals=raw)
        r['points'].append(row)
        (ROOT/'em/working_point_progress_results.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
    points={p['name']:p for p in r['points']};psi=r['psi_pm_fundamental_Wb']
    Ld=(points['D80']['lambda_d_Wb']-points['D40']['lambda_d_Wb'])/40
    Lq=(points['Q80']['lambda_q_Wb']-points['Q40']['lambda_q_Wb'])/40
    r['Ld_incremental_H']=Ld;r['Lq_incremental_H']=Lq
    r['Ld_apparent_PM_subtracted_H']=(points['D80']['lambda_d_Wb']-psi)/80
    r['Lq_apparent_H']=points['Q80']['lambda_q_Wb']/80
    r['torque_flux_abs_relative_difference']=abs(abs(points['Q80']['torque_Nm'])-abs(points['Q80']['coenergy_dq_torque_Nm']))/max(abs(points['Q80']['torque_Nm']),1e-9)
    r['torque_sign_consistent']=points['Q80']['torque_Nm']*points['Q80']['coenergy_dq_torque_Nm']>0
    r['status']='CONDITIONAL_DQ_FIELD_EXTRACTION_COMPLETE_REQUIRES_CONVERGENCE_AND_INDEPENDENT_VALIDATION'
    export=dict(derived,psi_Wb=psi,Ld_H=Ld,Lq_H=Lq,source_project=str(project),source_working_points=['NoLoad','D40','D80','Q40','Q80'],evidence='CONDITIONAL_GEOMETRY_PLUS_LINEAR_STATIC_FE',eligible_for_controller_parameter_replacement=False,eligibility_reason='FE parameter mesh convergence, dynamic/loss/temperature validity and independent consistency gates remain open')
    (ROOT/'em/conditional_motor_grouped_export.json').write_text(json.dumps(export,indent=2),encoding='utf-8')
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
    (ROOT/'em/working_point_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:r.get(k) for k in ['status','failed_stage','error','psi_pm_fundamental_Wb','Ld_incremental_H','Lq_incremental_H','torque_flux_abs_relative_difference']},ensure_ascii=True))
if r['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
