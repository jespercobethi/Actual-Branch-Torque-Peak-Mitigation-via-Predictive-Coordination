"""Serial signed-loss software runner; retain float64 raw samples and any partial failure."""
from pathlib import Path
import hashlib
import time
import numpy as np
from g4_backend import ct, D, OUTER, CURRENT, TaskABI, TraceABI, array, ptr, public_frame
from g4_cpp_common import WORK, canonical_hash, sha, write_new, utc
from g4_signed_loss_backend_v1 import SignedLossBackend, NativeSignedLossPlant


class SignedCycleBackend(SignedLossBackend):
    def __init__(self,dll):
        super().__init__(dll)
        self.lib.g4_loss_run_timed.argtypes=[ct.c_void_p,ct.POINTER(TaskABI),OUTER,CURRENT,ct.c_void_p,
                                            ct.POINTER(TraceABI),D,ct.c_int32]
        self.lib.g4_loss_run_timed.restype=ct.c_int


def run_software_pair_member(*, task, plant, actor, losses, backend, friction, substeps, out, use_timer=True):
    """Only for preflight; formal processing needs the native field/loss and task release receipts."""
    out=Path(out).resolve(); assert out.is_relative_to((WORK/'validation').resolve())
    n=task.validate()
    if (n-1)%10:raise ValueError('INCOMPLETE_OUTER_CYCLE')
    if actor.backend is not backend or actor.port.nominal_model_sha256!=plant.nominal_model_sha256 or actor.port.motor_design_id!=plant.motor_design_id:
        raise ValueError('ACTOR_MOTOR_BACKEND_BINDING_MISMATCH')
    if (not plant.actual_parameter_contract_sha256 or not plant.actual_realization_sha256 or
        any(v.physical_dynamic_map_accepted for v in losses)):
        raise ValueError('SOFTWARE_SCOPE_BINDING_FAILURE')
    ext={k:array(getattr(task,k)) for k in ('times','reference','reference_speed','noise','load','true_capacity',
        'received_capacity','temperatures_C','initial_state')}
    fr=array(friction,(n,3)); T=ext['temperatures_C']; ncycle=(n-1)//10
    states=np.empty((n,14)); diag=np.empty((n-1,27)); req=np.empty((n-1,3)); app=np.empty_like(req)
    voltage=np.empty((n-1,3,2)); times=np.full(ncycle,np.nan); packets=np.empty((ncycle,80)); packet_n=0
    trace=TraceABI(ptr(states),ptr(diag),ptr(req),ptr(app),ptr(voltage),0,0,-1)
    job=TaskABI(n,int(substeps),float(ext['times'][1]-ext['times'][0]),ptr(ext['reference']),ptr(ext['reference_speed']),
        ptr(ext['noise']),ptr(ext['load']),ptr(ext['true_capacity']),ptr(ext['received_capacity']),ptr(T),ptr(T),ptr(fr),ptr(ext['initial_state']))
    out.mkdir(parents=True,exist_ok=False)
    native=NativeSignedLossPlant(backend,plant,losses); s=None; callback_errors=[]
    actor.reset_native()
    @OUTER
    def update(y,r,c,request,_):
        nonlocal s,packet_n
        try:
            public=public_frame(np.ctypeslib.as_array(y,(14,)),np.ctypeslib.as_array(r,(2,)),np.ctypeslib.as_array(c,(3,)))
            u,s=actor.outer(public,s)
            np.ctypeslib.as_array(request,(3,))[:]=u
            packets[packet_n]=actor.last_diagnostic; packet_n+=1
            return 0
        except Exception as exc:
            callback_errors.append(repr(exc));return 1
    try:
        start=time.perf_counter()
        args=[native.handle,ct.byref(job),update,actor.native_current_callback,actor.native_handle,ct.byref(trace)]
        if use_timer:
            code=backend.lib.g4_loss_run_timed(*args,ptr(times),ncycle)
        else:
            code=backend.lib.g4_loss_run(*args)
        wall=time.perf_counter()-start
        ns=trace.completed_states; nk=trace.completed_steps; nf=trace.failure_index
        buffers=dict(state=states[:ns],ledger=diag[:nk],Iq_requested=req[:nk],Iq_applied=app[:nk],
                     voltage=voltage[:nk],outer_packet=packets[:packet_n])
        if use_timer:buffers['full_cycle_ms']=times[:nk//10]
        raw={}
        for k,v in buffers.items():
            target=out/(k+'.npy')
            with target.open('xb') as f:np.save(f,np.asarray(v,dtype='<f8'),allow_pickle=False)
            raw[k]=dict(path=str(target),sha256=sha(target),bytes=target.stat().st_size,shape=list(v.shape))
        use=times[:nk//10] if use_timer else np.empty(0)
        if use.size and (not np.isfinite(use).all() or (use<0).any()):raise ValueError('CYCLE_TIMER_OUTPUT_INCOMPLETE')
        ok=code==0 and ns==n and nk==n-1 and packet_n==ncycle and nf==-1
        fail=None if ok else dict(index=nf,reason=callback_errors[-1] if callback_errors else backend.error(),
            last_read_state=states[ns-1].tolist() if ns else None)
        result=dict(utc=utc(),scope='SOFTWARE_ONLY_NOT_G4_D_C_V_OR_S',task_id=task.task_id,
            task_sha256=task.content_sha256,physical_task_sha256=canonical_hash(dict(task=task.content_sha256,
            friction=hashlib.sha256(fr.astype('<f8',copy=False).tobytes(order='C')).hexdigest())),
            actor=actor.provenance(),backend_sha256=backend.sha256,
            motor_design=plant.motor_design_id,realization_sha256=plant.actual_realization_sha256,
            actual_field_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,
            signed_loss_hashes=[l.content_sha256 for l in native.losses],completed=ok,native_code=int(code),
            completed_states=ns,completed_steps=nk,failure=fail,updated_outer=packet_n,raw=raw,
            online_cycles=len(use),p99_ms=float(np.quantile(use,.99)) if len(use) else None,
            max_ms=float(use.max()) if len(use) else None,all_first_cycles_included=use_timer,
            physical_driver_wall_s=wall,physical_states_clamped=False,timing_for_formal_acceptance=False,
            source_sha256=sha(__file__),G4_pass=False)
        write_new(out/'result.json',result); return result
    finally:
        native.close()
