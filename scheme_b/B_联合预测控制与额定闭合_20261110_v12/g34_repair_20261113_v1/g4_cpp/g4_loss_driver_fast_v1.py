"""Direct native current callback; same physical loop, domain checks and full states."""
from g4_loss_backend import *

def run_one_with_loss_fast(task,plant,controller,losses,*,backend,development_only=False,actual_gate=None,substeps=1,friction_profile=None):
    n=task.validate()
    if controller.nominal_model_sha256!=plant.nominal_model_sha256:raise ValueError('NOMINAL_MODEL_BINDING_MISMATCH')
    if controller.motor_design_id!=plant.motor_design_id:raise ValueError('DESIGN_BINDING_MISMATCH')
    if not plant.actual_realization_sha256 or not plant.actual_parameter_contract_sha256:raise ValueError('FROZEN_ACTUAL_REALIZATION_CONTRACT_REQUIRED')
    if actual_gate is None and not development_only:raise ValueError('Actual physical gates required')
    if not development_only and not all(l.physical_dynamic_map_accepted for l in losses):raise ValueError('NONCOPPER_LOSS_MAP_ACCEPTANCE_REQUIRED')
    frozen={name:array(getattr(task,name)) for name in ['times','reference','reference_speed','noise','load',
             'true_capacity','received_capacity','temperatures_C','initial_state']}
    dataclasses.replace(task,**frozen).validate();a=frozen
    friction=None if friction_profile is None else array(friction_profile,(n,3))
    friction_hash=None if friction is None else hashlib.sha256(friction.astype('<f8').tobytes(order='C')).hexdigest()
    native=NativeDissipativePlant(backend,plant,losses)
    state=np.zeros((n,14));diagnostic=np.zeros((n-1,27));requested=np.zeros((n-1,3));applied=np.zeros((n-1,3));voltage=np.zeros((n-1,3,2))
    job=TaskABI(n,int(substeps),float(a['times'][1]-a['times'][0]),ptr(a['reference']),ptr(a['reference_speed']),
        ptr(a['noise']),ptr(a['load']),ptr(a['true_capacity']),ptr(a['received_capacity']),ptr(a['temperatures_C']),
        ptr(a['temperatures_C']),ptr(friction),ptr(a['initial_state']))
    trace=TraceABI(ptr(state),ptr(diagnostic),ptr(requested),ptr(applied),ptr(voltage),0,0,-1)
    outerstate=None;currentstate=None;errors=[]
    @OUTER
    def outer(raw,ref,received,out,context):
        nonlocal outerstate
        try:
            public=public_frame(np.ctypeslib.as_array(raw,(14,)),np.ctypeslib.as_array(ref,(2,)),np.ctypeslib.as_array(received,(3,)))
            value,outerstate=controller.outer(public,outerstate)
            np.ctypeslib.as_array(out,(3,))[:]=array(value,(3,));return 0
        except Exception as exc:errors.append(str(exc));return 1
    @CURRENT
    def current(raw,reference,dt,bus,out,context):
        nonlocal currentstate
        try:
            value,currentstate=controller.current(np.ctypeslib.as_array(raw,(14,)).copy(),
                np.ctypeslib.as_array(reference,(3,)).copy(),currentstate,dt,bus)
            np.ctypeslib.as_array(out,(6,))[:]=array(value,(3,2)).ravel();return 0
        except Exception as exc:errors.append(str(exc));return 1
    import time
    owner=getattr(controller.current,'__self__',None);context=None
    if owner is not None and hasattr(owner,'native_current_callback'):
        owner.reset_native();current=owner.native_current_callback;context=owner.native_handle
    started=time.perf_counter()
    code=backend.lib.g4_loss_run(native.handle,ct.byref(job),outer,current,context,ct.byref(trace))
    native_run_elapsed_s=time.perf_counter()-started
    reason=errors[-1] if errors else backend.error();physical=state[:trace.completed_states].copy();rows=[]
    for k in range(trace.completed_steps):
        row=ledger(diagnostic[k]);row.update(time_s=float(a['times'][k]),requested_Iq_A=requested[k].tolist(),
            applied_Iq_A=applied[k].tolist(),voltage_V=voltage[k].tolist(),
            actual_dq_A=np.hypot(physical[k,[2,6,10]],physical[k,[3,7,11]]).tolist(),
            gate_result=actual_gate(physical[k],voltage[k],a['temperatures_C'][k]) if actual_gate else None)
        rows.append(row)
    failure=None if code==0 else dict(index=int(trace.failure_index),time_s=float(a['times'][max(0,trace.failure_index)]),
        reason=reason,actual_state=physical[-1].tolist() if len(physical) else None)
    currents=np.hypot(physical[:,[2,6,10]],physical[:,[3,7,11]])
    return dict(task_id=task.task_id,task_sha256=task.content_sha256,controller=controller.name,
        motor_model_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,
        actual_realization_sha256=plant.actual_realization_sha256,actual_parameter_contract_sha256=plant.actual_parameter_contract_sha256,
        motor_design_id=plant.motor_design_id,completed=code==0,failure=failure,state=physical,rows=rows,
        requested=requested[:trace.completed_steps].copy(),applied=applied[:trace.completed_steps].copy(),voltage=voltage[:trace.completed_steps].copy(),
        native_ledger=diagnostic[:trace.completed_steps].copy(),
        actual_Id_range_A=[float(physical[:,[2,6,10]].min()),float(physical[:,[2,6,10]].max())],
        actual_Iq_range_A=[float(physical[:,[3,7,11]].min()),float(physical[:,[3,7,11]].max())],
        actual_dq_peak_A=float(currents.max()),actual_current_clamped=False,all_final_states_in_current_metrics=True,
        final_gate_result=actual_gate(physical[-1],voltage[max(0,trace.completed_steps-1)],a['temperatures_C'][len(physical)-1]) if actual_gate and len(physical) else None,
        native_exit_code=int(code),compiled_plant_and_RK4=True,development_only=development_only,native_run_elapsed_s=native_run_elapsed_s,
        passive_loss_models_sha256=[l.content_sha256 for l in native.losses],
        loss_low_speed_assumption=losses[0].low_speed_law,MovingTorque_used_by_plant=False,
        friction_profile_sha256=friction_hash,
        physical_task_sha256=canonical_hash(dict(base_task=task.content_sha256,friction_profile=friction_hash)),
        additional_10W_mechanical_torque_added=False,backend_sha256=backend.sha256,formal_G4_tasks=0,G4_pass=False)
