"""MAT-compatible numerical arrays/diagnostics, without MATLAB struct serialization.
The controller diagnostics below are a direct translation of frozenformat_diag.m.
"""
from pathlib import Path
import json,csv,hashlib,numpy as np
from scipy.io import loadmat,savemat
from csim_binary import output
from independent_validation import raw_metrics
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4/csim');out=root/'results/csim_mat_v1';assert not out.exists();(out/'trajectories').mkdir(parents=True);(out/'windows').mkdir()
jobs=json.loads((root/'config/bounded_msvc4_protocol.json').read_text(encoding='utf-8'))['jobs'];layout=json.loads((root/'config/handoff_layout.json').read_text(encoding='utf-8'))['diagnostic_layout'];dg={f['name']:np.arange(f['start'],f['start']+f['count']) for f in layout}
def struct_array(items):
    names=list(items[0]);a=np.empty((1,len(items)),dtype=[(k,'O') for k in names])
    for i,d in enumerate(items):
        assert list(d)==names
        for k in names:a[k][0,i]=d[k]
    return a
def diag(z,c):
    v=lambda key:z[dg[key]];s=lambda key:float(v(key)[0]);b=lambda key:bool(s(key));zero=np.zeros((3,5));sat=b('SATISFIED')
    d=dict(U_requested=v('U'),estimated_branch_torque=v('TAUHAT'),vref=s('VREF'),request=s('REQUEST'),feasible=s('TOTAL'),rho=v('RHO'),shortfall=s('SHORTFALL'),fallback=False,failure='',slew_relaxed=v('SLEW_RELAXED').astype(bool),tau_prediction=v('TAU_TERMINAL')[:,None],sum_residual=s('SUM_RESIDUAL'),bound_violation=s('BOUND_VIOLATION'),solve_seconds=s('SOLVE_SECONDS'),beta_governed=s('BETA_G'),authority=s('AUTHORITY'),disturbance_accel=s('Z2'),b_node_predictions=v('PREDICTIONS').reshape((3,5),order='F'),b_output_infeasible=False,b_output_fallback=False,b_nominal_output_excess_Nm=s('NOMINAL_EXCESS'),b_output_limit_Nm=float(c['output_limit_Nm']),b_constraint_count=0,b_variant='blade_handoff',b_current_estimated_excess_Nm=s('CURRENT_EST_EXCESS'))
    d.update(w3_variant='blade_handoff',w3_margin_Nm=zero,w3_recovery_used=False,w3_governance_enabled=False,w3_governance_delta_Nm=0.,w3_base_total_Nm=s('TOTAL'),w3_minimum_uniform_slack_Nm=0.,w3_slack_budget_Nm=0.,w3_total_interval_Nm=np.array([np.nan,np.nan]),w3_interval_computed=False,w3_final_tight_hard_feasible=sat,w3_tightened_excess_Nm=s('NOMINAL_EXCESS'),w3_relaxed_residual_Nm=0.,w3_numeric_failure=False,w3_phase1_exit=0.)
    for name,key in [('w4_context','CONTEXT'),('w4_raw_error_deg','RAW_ERROR_DEG'),('w4_speed_deg_s','SPEED_DEG_S'),('w4_support_estimate_Nm','SLOW_SUPPORT'),('w4_support_capacity_Nm','CAPACITY_SUM'),('w4_support_utilization','SLOW_UTIL'),('w4_consistency_residual_Nm','CONSISTENCY'),('w4_reference_vg','VG'),('w4_reference_accel','ACCEL'),('w4_candidate_total_Nm','CANDIDATE_TOTAL'),('w4_base_total_Nm','BASE_TOTAL'),('w4_blend','ACTIVATION'),('w4_applied_total_change_Nm','DELTA_TOTAL'),('w4_execution_tightened_excess_Nm','NOMINAL_EXCESS'),('w4_checked_constraint_count','CHECKED_COUNT'),('w4_vector_delta_max_Nm','VECTOR_MAX')]:d[name]=s(key)
    d.update(w4_margin_Nm=zero,w4_candidate_slack_Nm=np.nan,w4_admitted=b('VECTOR_INTERVENED'),w4_task_block=False,w4_monitor_block=False,w4_velocity_budget_active=False,w4_candidate_numerical_failure=False,w4_allocator_limit_Nm=np.inf,w4_nominal_output_satisfied=sat,w4_tightened_output_satisfied=sat,w4_output_constraints_requested=False,w4_output_constraints_enforced=False,w4_constraint_mode='checked_not_enforced',w4_total_intervened=b('TOTAL_INTERVENED'),w4_vector_intervention_known=True,w4_vector_intervened=b('VECTOR_INTERVENED'),w4_vector_tolerance_Nm=float(c['vector_tolerance_Nm']),w4_total_tolerance_Nm=float(c['total_tolerance_Nm']),w4_diagnostic_schema='G1_native_v1')
    for name,key in [('g1_activation','ACTIVATION'),('g1_fast_load_estimate_Nm','FAST_SUPPORT'),('g1_base_request_Nm','BASE_REQUEST'),('g1_new_request_Nm','NEW_REQUEST'),('g1_shape_delay_s','SHAPE_DELAY_S'),('g1_shaped_total_Nm','SHAPED_TARGET'),('g1_credit_Nms','CREDIT'),('g1_raw_cap_total_Nm','RAW_CAP_TOTAL'),('g1_blade_accel_est_rad_s2','BLADE_ACCEL'),('g1_blade_load_est_Nm','BLADE_LOAD'),('g1_compensation_blend','COMP_BLEND'),('g1_predictor_load_Nm','PREDICTOR_LOAD')]:d[name]=s(key)
    d.update(g1_damping_Nm=v('DAMPING'),g1_vector_change_Nm=v('DELTA_U'),g1_credit_account_active=b('CREDIT_ACTIVE'));return d
summaries=[];manifest=[]
for number,job in enumerate(jobs,1):
    case=job['case_id'];a=output(work/'outputs'/(case+'.bin'));meta=loadmat(work/'inputs'/(case+'_metadata.mat'),simplify_cells=True);cfg=meta['cfg'];cache=meta['cache'];reference=root/('results/fresh_outer_interval_msvc' if job['outer_interval'] else 'results/fresh_monitor_msvc')/(case+'__blade_handoff.mat');base=loadmat(reference,simplify_cells=True)['r']
    r=dict(t=base['t'],x=a['x'],beta=a['x'][:,12],beta_dot=a['x'][:,13],beta_ref=base['beta_ref'],tau=a['tau'],Te=a['Te'],Ud=a['voltage'][:,[0,2,4]],Uq=a['voltage'][:,[1,3,5]],iq_ref=a['iq_applied'],voltage_saturated=a['saturated'].astype(bool),energy=a['energy'].ravel(),sampled_power=a['sampled_power'],cfg=cfg,capacity_true=base['capacity_true'],capacity_reported=base['capacity_reported'],iq_ref_requested=a['iq_requested'],ud_cmd=a['raw_voltage'][:,[0,2,4]],uq_cmd=a['raw_voltage'][:,[1,3,5]],measurements=a['measurements'],load=base['load'],event_log=cfg['scenario'],b_variant='blade_handoff',b_nodes_s=np.array([.001,.005,.01,.02,.03]),signal_timing='states/tau att; inputheldonfollowinginterval; finalstatehasnoinput',b_timing_scope='Cfullnumericperiodincludes10PI+plantRK4; preloadedcurrentreference; nohardwareWCET',capacity_semantics='Localdqreferencecurrentlimit; actualcurrentnotstateclipped',csim_full_numeric_period_ms=a['period_ms'].ravel())
    motion=[]
    for k,z in enumerate(a['packet']):
        d=diag(z,cache);d.update(t=float(base['t'][10*k]),g4_monitor_predictions=a['monitor'][k].reshape((3,5),order='F'),g4_monitor_correction=a['correction'][k].reshape((3,5),order='F'),g4_monitor_weight=1.,b_full_control_seconds=np.nan,csim_full_numeric_period_s=float(a['period_ms'][k,0]/1000))
        if job['outer_interval']:d.update(g4_outer_lower_Nm=a['outer_lower'][k].reshape((3,5),order='F'),g4_outer_upper_Nm=a['outer_upper'][k].reshape((3,5),order='F'))
        motion.append(d)
    r['motion']=motion;metrics,energy=raw_metrics(r);row=dict(case_id=case,variant='blade_handoff',monitor_cohort=job['cohort'],**metrics);summaries.append(row);r['motion']=struct_array(motion)
    file=out/'trajectories'/(case+'__blade_handoff.mat');savemat(file,dict(r=r,row=row,energy_audit=energy,provenance=dict(backend='closed_loop_C_96',new_statistical_units=0,outer_timing_not_separately_measured=True)),do_compression=True,long_field_names=True)
    windows=[]
    for i,start in enumerate(np.atleast_1d(meta['starts'])):
        mi=round(float(start)/.001);held=a['held_tau'][:,:,i];windows.append(dict(case_id=case,start_s=float(start),held_U_Nm=motion[mi]['U_requested'],predictions_Nm=motion[mi]['b_node_predictions'],actual_tau_Nm=held[[10,50,100,200,300]].T,held_tau_Nm=held))
    wf=out/'windows'/(case+'__blade_handoff.mat');savemat(wf,dict(windows=np.array(windows,dtype=object),current_reconstruction_error_V=a['held_current_check'],schema_note='Numericwindowrecords; useCSVorstruct2tableforpresentation; noMATLABtableclassserialization'),do_compression=True,long_field_names=True)
    manifest.extend(dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [file,wf])
    (root/'evidence/csim_python_materialization_progress.json').write_text(json.dumps(dict(completed=number,total=96,case_id=case)),encoding='utf-8');print('CSIM_COMPATIBLE_MAT',number,case,flush=True)
with (out/'summary.csv').open('w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fieldnames=list(summaries[0]));w.writeheader();w.writerows(summaries)
(root/'reports/csim_mat_materialization_manifest.json').write_text(json.dumps(dict(status='CSIM_ALL96_NUMERIC_MAT_RECORDS_MATERIALIZED',tasks=96,artifacts=manifest,source='csim_full_96_acceptance.json',new_statistical_units=0),indent=2),encoding='utf-8')
