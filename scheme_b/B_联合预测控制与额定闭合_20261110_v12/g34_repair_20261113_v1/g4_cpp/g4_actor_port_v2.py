"""Original policies connected to new frozen nominal fields and cache.

All quantities in this module are nominal or come from the unchanged public
frame. No actual Plant, actual model handle, future task array or seed accepted.
The predictor is an explicit 20-state local tangent; the initial PI integral is
estimated from the current nominal resistive voltage, not read from the plant.
"""
from g4_nominal_cache import *
from g4_fourway_driver_v2 import ControllerPort

PREDICTION=ct.CFUNCTYPE(ct.c_int,D,ct.c_double,D,D,ct.c_void_p)


def nominal_params(spec,backend,template=None,gain_scale=1.):
    from scipy.io import loadmat
    if template is None:
        source=ROOT/'evidence/g1_reverse_repair_20261112_v36/nominal_cache.mat'
        template=np.asarray(loadmat(source,simplify_cells=True)['cache']['params']).ravel()
    p=array(template,(81,));old=p.copy();maps=[NativeMap(backend,m) for m in spec.motors]
    for start,value in [(0,spec.N),(3,spec.rotor_J),(6,spec.k),(9,spec.c),(12,spec.b)]:p[start:start+3]=value
    for j,m in enumerate(maps):
        f=m.evaluate(0,0,0,spec.PM_temperature_C)
        h=1e-4;kt=(m.electrical_rhs([0,h],[0,0],0,spec.PM_temperature_C,0)['torque_Nm']-
                    m.electrical_rhs([0,-h],[0,0],0,spec.PM_temperature_C,0)['torque_Nm'])/(2*h)
        if kt<=0:raise ValueError('NOMINAL_POSITIVE_LOCAL_TORQUE_GAIN_REQUIRED')
        p[15+j]=f.lambda_dq_Wb[0];p[18+j]=f.differential_H[0,0];p[21+j]=f.differential_H[1,1];p[24+j]=kt
        p[53+j]=spec.kp[j];p[56+j]=spec.ki[j]
    p[33]=spec.Jbeta;p[34]=spec.bbeta;p[50]=spec.motors[0].pole_pairs;p[51]=spec.bus_V
    if any(m.pole_pairs!=p[50] for m in spec.motors):raise ValueError('EQUAL_NOMINAL_POLE_PAIRS_REQUIRED')
    if gain_scale not in (.8,1.,1.2):raise ValueError('GAIN_SCALE_NOT_IN_PREDECLARED_CANDIDATES')
    # Proposal: same outer-gain scaling for both policies; selection remains D-only.
    p[[35,36,37,38,40]]=old[[35,36,37,38,40]]*gain_scale
    p[60]=spec.Jbeta+sum(J*N*N for J,N in zip(spec.rotor_J,spec.N))
    p[61]=max(1,max(p[j]*p[24+j]*p[27+j] for j in range(3)))
    p[62]=math.exp(-p[37]*p[59]);p[63]=-math.expm1(-p[37]*p[59])/p[59]
    mm=sum(J*N*N for J,N in zip(spec.rotor_J,spec.N));wn=math.sqrt(sum(spec.k)*(1/mm+1/spec.Jbeta))
    zeta=sum(spec.c)*(1/mm+1/spec.Jbeta)/(2*wn)
    if zeta>=1:raise ValueError('ORIGINAL_SHAPER_REQUIRES_UNDERDAMPED_NOMINAL_MECHANICS')
    p[66]=max(1,round(math.pi/(wn*math.sqrt(1-zeta*zeta))/p[59]));p[67]=math.exp(-zeta*math.pi/math.sqrt(1-zeta*zeta))
    # Preserve original reserve-speed convention through updated nominal inertia.
    p[68]=old[68]*p[60]/old[60]
    return p


def matched_pi_gains(motors,backend,Tpm=20.,Tw=20.,template=None):
    """Same bandwidth rule for every design: kp=wc*Hqq, ki=wc*Rnom(Tw)."""
    from scipy.io import loadmat
    if template is None:
        template=np.asarray(loadmat(ROOT/'evidence/g1_reverse_repair_20261112_v36/nominal_cache.mat',simplify_cells=True)['cache']['params']).ravel()
    wc=np.asarray(template[53:56])/np.asarray(template[21:24]);kp=[];ki=[]
    for j,m in enumerate(motors):
        f=NativeMap(backend,m).evaluate(0,0,0,Tpm)
        kp.append(float(wc[j]*f.differential_H[1,1]));ki.append(float(wc[j]*m.Rs20*(1+m.alpha_R*(Tw-20))))
    return tuple(kp),tuple(ki),tuple(map(float,wc))


class NominalActorPort:
    def __init__(self,spec,cache,backend,actor_dll,policy,*,gain_scale=1.,tuning_budget_sha256,retain_history=True,nominal_losses=None):
        if 'passive_loss_specs' in cache:
            from g4_nominal_loss_cache import verify_nominal_loss_cache
            if nominal_losses is None:raise ValueError('NOMINAL_LOSS_CACHE_REQUIRES_EXPLICIT_NOMINAL_LOSS_SPECS')
            verify_nominal_loss_cache(cache,spec,nominal_losses,backend)
        else:verify_cache_binding(cache,spec,backend)
        self.spec=spec;self.cache=cache;self.backend=backend;self.policy=policy
        self.maps=[NativeMap(backend,m) for m in spec.motors]
        self.params=nominal_params(spec,backend,gain_scale=gain_scale)
        self.dll_path=Path(actor_dll);self.dll_sha256=sha(self.dll_path);self.lib=ct.CDLL(str(self.dll_path))
        self.lib.g4_actor_step.argtypes=[D,D,D,D,D,D,ct.c_int,D,D,PREDICTION,ct.c_void_p,D,D,ct.POINTER(ct.c_int),D]
        self.lib.g4_actor_step.restype=ct.c_int
        self.lib.g4_actor_last_error.argtypes=[];self.lib.g4_actor_last_error.restype=ct.c_char_p
        self.history=[];self.retain_history=retain_history;self.last_diagnostic=None;self.last_prediction_error=None
        self.model=np.zeros(450);self.Ct=np.asarray(cache['Ct']);self.Cv=np.asarray(cache['Cv'])
        for j in range(5):
            B=np.asarray(cache['Gamma_iqref'][j])
            for k in range(3):
                divisor=self.params[k]*self.params[24+k]
                self.model[360+9*j+3*k:363+9*j+3*k]=self.Ct@B[:,k]/divisor
                self.model[405+9*j+3*k:408+9*j+3*k]=self.Cv@B[:,k]/divisor
        self.port=ControllerPort(policy,self.outer,self.current,canonical_hash(dict(
            adapter_sha256=sha(__file__),actor_sha256=self.dll_sha256,cache_content_sha256=cache['content_sha256'],
            nominal_params=self.params.tolist(),gain_scale=gain_scale)),cache['nominal_model_sha256'],
            tuning_budget_sha256,spec.motor_design_id)

    def torque(self,j,id_A,iq_A,theta,w):
        m=self.maps[j]
        return m.electrical_rhs([id_A,iq_A],[0,0],m.pole_pairs*theta,self.spec.PM_temperature_C,w,
                                Twinding_C=self.spec.winding_temperature_C)['torque_Nm']

    def current_bounds(self,j,reported):
        d=self.maps[j].python_model.domain
        lo=max(-reported,float(d['iq_A'][0]));hi=min(reported,float(d['iq_A'][1]))
        # Domain truncation must not silently reduce the prescribed resource.
        if lo!=-reported or hi!=reported:raise ValueError('NOMINAL_MAP_MUST_COVER_FULL_RECEIVED_CURRENT_RESOURCE')
        return lo,hi

    def inverse_torque(self,j,target,theta,w,reported):
        lo,hi=self.current_bounds(j,reported)
        if reported==0:return 0.
        flo=self.torque(j,0,lo,theta,w);fhi=self.torque(j,0,hi,theta,w)
        if flo>target+1e-8 or fhi<target-1e-8 or fhi<=flo:raise ValueError('NOMINAL_TORQUE_INVERSE_NOT_BRACKETED')
        # Endpoint/order monotonicity is checked at 17 fixed nodes, not inferred
        # from positive differential H (which alone does not prove torque slope).
        probes=np.linspace(lo,hi,17);values=[self.torque(j,0,q,theta,w) for q in probes]
        if any(b<=a for a,b in zip(values,values[1:])):raise ValueError('NOMINAL_TORQUE_INVERSE_NONMONOTONE')
        for _ in range(42):
            mid=(lo+hi)/2
            if self.torque(j,0,mid,theta,w)<target:lo=mid
            else:hi=mid
        return (lo+hi)/2

    def outer(self,public,state):
        if set(public)!={'raw14','reference2','received3'}:raise ValueError('ORIGINAL_PUBLIC_CONTRACT_REQUIRED')
        raw=array(public['raw14'],(14,));ref=array(public['reference2'],(2,));received=array(public['received3'],(3,))
        if np.any(received<0):raise ValueError('NEGATIVE_RECEIVED_CAPACITY')
        torque=np.zeros(3);capacity=np.zeros(3)
        for j in range(3):
            th,w,id_A,iq_A=raw[4*j:4*j+4];torque[j]=self.spec.N[j]*self.torque(j,id_A,iq_A,th,w)
            lo,hi=self.current_bounds(j,received[j])
            capacity[j]=self.spec.N[j]*max(0,min(self.torque(j,0,hi,th,w),-self.torque(j,0,lo,th,w)))
        order=[0,4,8,1,5,9,2,6,10,3,7,11,12,13];grouped=raw[order].copy()
        old=np.zeros(0) if state is None else array(state)
        if old.ndim!=1:raise ValueError('INVALID_ACTOR_STATE')
        iq=np.zeros(3);next_state=np.zeros(512);next_n=ct.c_int();diagnostic=np.zeros(80);errors=[]
        @PREDICTION
        def nominal_prediction(x0,estimated_load,at,av,context):
            try:
                x=np.ctypeslib.as_array(x0,(11,));z=np.zeros(20)
                for j,m in enumerate(self.maps):
                    z[4*j]=self.spec.N[j]*x[j];z[4*j+1]=self.spec.N[j]*x[4+j]
                    z[4*j+2:4*j+4]=raw[4*j+2:4*j+4]
                    R=m.python_model.Rs20*(1+m.python_model.alpha_R*(self.spec.winding_temperature_C-20))
                    z[14+2*j:16+2*j]=R*z[4*j+2:4*j+4]
                z[12]=x[3];z[13]=x[7]
                p=predict(self.cache,z,np.zeros(3),estimated_load)
                np.ctypeslib.as_array(at,(15,))[:]=p['branch_torque_Nm'].ravel()
                np.ctypeslib.as_array(av,(15,))[:]=p['branch_velocity_rad_s'].ravel()
                return 0
            except Exception as exc:errors.append(str(exc));return 1
        code=self.lib.g4_actor_step(ptr(grouped),ptr(ref),ptr(received),ptr(self.params),ptr(self.model),ptr(old),len(old),
                                   ptr(torque),ptr(capacity),nominal_prediction,None,ptr(iq),ptr(next_state),ct.byref(next_n),ptr(diagnostic))
        if code:raise ValueError(errors[-1] if errors else self.lib.g4_actor_last_error().decode(errors='replace'))
        # Use full nominal inverse, replacing the old return U/(N*Kt).
        request=np.array([self.inverse_torque(j,diagnostic[j]/self.spec.N[j],raw[4*j],raw[4*j+1],received[j]) for j in range(3)])
        self.last_diagnostic=diagnostic.copy()
        if self.retain_history:self.history.append(dict(packet=diagnostic.copy(),requested_Iq=request.copy(),public=public))
        return request,next_state[:next_n.value].copy()

    def current(self,raw,reference,state,dt,bus):
        raw=array(raw,(14,));reference=array(reference,(3,));xi=np.zeros((3,2)) if state is None else array(state,(3,2))
        voltage=np.zeros((3,2));newxi=np.zeros((3,2))
        for j,m in enumerate(self.maps):
            theta,w,id_A,iq_A=raw[4*j:4*j+4]
            f=m.evaluate(id_A,iq_A,m.pole_pairs*theta,self.spec.PM_temperature_C,w)
            error=np.array([-id_A,reference[j]-iq_A]);integral=xi[j]+dt*self.spec.ki[j]*error
            decoupling=m.pole_pairs*w*(np.array([-f.lambda_dq_Wb[1],f.lambda_dq_Wb[0]])+f.lambda_theta_Wb)
            unsaturated=self.spec.kp[j]*error+integral+decoupling
            factor=min(1.,(bus/math.sqrt(3))/max(float(np.linalg.norm(unsaturated)),np.finfo(float).eps))
            voltage[j]=factor*unsaturated;newxi[j]=integral+dt*self.params[52]*(voltage[j]-unsaturated)
        return voltage,newxi

    def provenance(self):
        return dict(policy=self.policy,nominal_model_sha256=self.cache['nominal_model_sha256'],
            nominal_cache_content_sha256=self.cache['content_sha256'],actor_dll_sha256=self.dll_sha256,
            controller_source_sha256=self.port.source_sha256,information_contract=['raw14','reference2','received3'],
            measured_torque_uses_full_nominal_coenergy=True,current_feedforward_uses_nominal_lambda_and_lambda_theta=True,
            inverse_current_uses_full_nominal_torque=True,old_450_cache_reused=False,
            old_actor_logic_preserved=True,nominal_PI_integral_initialization='Rnom(Tw)*current measured Id/Iq',
            prediction_scope='full20 local nominal tangent at frozen state, no saturation in predictor',
            symmetric_torque_cap='N*max(0,min(Te(0,+received),-Te(0,-received))) at current measured angle/speed',
            torque_inverse_monotonicity='17 fixed Iq samples per request; full domain proof remains map acceptance requirement',
            passive_losses_in_nominal_predictor=self.cache.get('passive_losses_enter_nominal_prediction',False),
            formal_G4_accepted=False)
