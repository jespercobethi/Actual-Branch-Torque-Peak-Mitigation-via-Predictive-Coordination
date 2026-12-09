"""Native nominal torque/inverse/full-H PI, original actor and public boundary."""
from g4_actor_port_v2 import *
import time
from h22_S_closedloop_ports_v1 import physical_prediction_angles, predict_contact


class FastH22ContactActor(NominalActorPort):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        lib=self.backend.lib
        prototypes={
            'g4_nominal_port_create':([ct.c_void_p]*3+[D],ct.c_void_p),
            'g4_nominal_port_destroy':([ct.c_void_p],None),
            'g4_nominal_port_reset':([ct.c_void_p],ct.c_int),
            'g4_nominal_port_stats':([ct.c_void_p,D],ct.c_int),
            'g4_nominal_prepare':([ct.c_void_p,D,D,D,D],ct.c_int),
            'g4_nominal_inverse3':([ct.c_void_p,D,D,D,D],ct.c_int),
            'g4_nominal_pi3':([ct.c_void_p,D,D,D,ct.c_double,ct.c_double,D,D],ct.c_int)}
        for name,(types,result) in prototypes.items():
            f=getattr(lib,name);f.argtypes=types;f.restype=result
        self.PI_gain_rule=getattr(self.spec,'PI_gain_rule','legacy_q_scalar')
        if self.PI_gain_rule not in ('legacy_q_scalar','full_H_nominal_current_state'):raise ValueError('UNKNOWN_PI_GAIN_RULE')
        wc=[self.spec.kp[j]/self.maps[j].evaluate(0,0,0,self.spec.PM_temperature_C).differential_H[1,1] for j in range(3)]
        config=array([self.spec.PM_temperature_C,self.spec.winding_temperature_C,*self.spec.N,
                      *self.spec.kp,*self.spec.ki,self.params[52],*wc,int(self.PI_gain_rule=='full_H_nominal_current_state')])
        self.native_handle=lib.g4_nominal_port_create(*[m.handle for m in self.maps],ptr(config))
        if not self.native_handle:raise ValueError(self.backend.error())
        self.native_current_callback=ct.cast(lib.g4_nominal_current_callback,CURRENT)
        self.outer_seconds=0.;self.prediction_seconds=0.;self.actor_seconds=0.
        self.port=dataclasses.replace(self.port,source_sha256=canonical_hash(dict(
            original_port_source=self.port.source_sha256,fast_adapter_sha256=sha(__file__),backend_sha256=self.backend.sha256,
            PI_gain_rule=self.PI_gain_rule)))

    def close(self):
        if getattr(self,'native_handle',None):self.backend.lib.g4_nominal_port_destroy(self.native_handle);self.native_handle=None

    def __del__(self):self.close()

    def reset_native(self):
        self.backend.check(self.backend.lib.g4_nominal_port_reset(self.native_handle))
        self.history.clear();self.outer_seconds=0.;self.prediction_seconds=0.;self.actor_seconds=0.

    def timings(self):
        stats=np.zeros(4);self.backend.check(self.backend.lib.g4_nominal_port_stats(self.native_handle,ptr(stats)))
        return dict(outer_callback_s=self.outer_seconds,nominal_prepare_native_s=float(stats[0]),
            nominal_inverse_native_s=float(stats[1]),nominal_PI_native_s=float(stats[2]),nominal_PI_calls=int(stats[3]),
            nominal_prediction_python_s=self.prediction_seconds,original_actor_including_prediction_s=self.actor_seconds)

    def outer(self,public,state):
        started=time.perf_counter()
        if set(public)!={'raw14','reference2','received3'}:raise ValueError('ORIGINAL_PUBLIC_CONTRACT_REQUIRED')
        raw=array(public['raw14'],(14,));ref=array(public['reference2'],(2,));received=array(public['received3'],(3,))
        torque=np.zeros(3);capacity=np.zeros(3)
        self.backend.check(self.backend.lib.g4_nominal_prepare(self.native_handle,ptr(raw),ptr(received),ptr(torque),ptr(capacity)))
        grouped=raw[[0,4,8,1,5,9,2,6,10,3,7,11,12,13]].copy()
        old=np.zeros(0) if state is None else array(state);iq=np.zeros(3);next_state=np.zeros(512);next_n=ct.c_int();diagnostic=np.zeros(80);errors=[]
        @PREDICTION
        def nominal_prediction(x0,estimated_load,at,av,context):
            before=time.perf_counter()
            try:
                x=np.ctypeslib.as_array(x0,(11,));z=np.zeros(20)
                N=np.asarray(self.spec.N)
                measured_deflection=raw[[0,4,8]]/N-raw[12]
                angles=physical_prediction_angles(x[:3],x[3],measured_deflection,
                                                    np.asarray(self.spec.contact_half_gap_rad))
                for j,m in enumerate(self.maps):
                    z[4*j]=N[j]*angles[j];z[4*j+1]=N[j]*x[4+j]
                    z[4*j+2:4*j+4]=raw[4*j+2:4*j+4]
                    R=m.python_model.Rs20*(1+m.python_model.alpha_R*(self.spec.winding_temperature_C-20))
                    z[14+2*j:16+2*j]=R*z[4*j+2:4*j+4]
                z[12]=x[3];z[13]=x[7]
                p=predict_contact(self.cache,z,np.zeros(3),estimated_load)
                np.ctypeslib.as_array(at,(15,))[:]=p['branch_torque_Nm'].ravel()
                np.ctypeslib.as_array(av,(15,))[:]=p['branch_velocity_rad_s'].ravel()
                return 0
            except Exception as exc:errors.append(str(exc));return 1
            finally:self.prediction_seconds+=time.perf_counter()-before
        before=time.perf_counter()
        code=self.lib.g4_actor_step(ptr(grouped),ptr(ref),ptr(received),ptr(self.params),ptr(self.model),ptr(old),len(old),
            ptr(torque),ptr(capacity),nominal_prediction,None,ptr(iq),ptr(next_state),ct.byref(next_n),ptr(diagnostic))
        self.actor_seconds+=time.perf_counter()-before
        if code:raise ValueError(errors[-1] if errors else self.lib.g4_actor_last_error().decode(errors='replace'))
        U=array(diagnostic[:3]);request=np.zeros(3)
        self.backend.check(self.backend.lib.g4_nominal_inverse3(self.native_handle,ptr(raw),ptr(U),ptr(received),ptr(request)))
        self.last_diagnostic=diagnostic.copy()
        if self.retain_history:self.history.append(dict(packet=diagnostic.copy(),requested_Iq=request.copy(),public=public))
        self.outer_seconds+=time.perf_counter()-started
        return request,next_state[:next_n.value].copy()

    def current(self,raw,reference,state,dt,bus):
        raw=array(raw,(14,));reference=array(reference,(3,));xi=np.zeros((3,2)) if state is None else array(state,(3,2))
        out=np.zeros((3,2));nextxi=np.zeros((3,2))
        self.backend.check(self.backend.lib.g4_nominal_pi3(self.native_handle,ptr(raw),ptr(reference),ptr(xi),dt,bus,ptr(out),ptr(nextxi)))
        return out,nextxi

    def provenance(self):
        return dict(super().provenance(),PI_gain_rule=self.PI_gain_rule,
            current_Hessian_cross_term_used=self.PI_gain_rule=='full_H_nominal_current_state',
            PI_current_callback_entirely_native=True,nominal_inverse_entirely_native=True,
            field_basis_current_powers_cached=True,one_trig_pair_per_distinct_harmonic=True,
            unilateral_contact_torque_prediction=True,contact_aware_local_state_transition=True,
            nominal_virtual_deflection_mapped_through_gear_clearance=True,
            Iq_requested_zero_order_hold_for_10_physical_steps=True)
