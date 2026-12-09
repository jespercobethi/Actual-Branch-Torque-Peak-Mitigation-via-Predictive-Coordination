"""Energy-consistent nonlinear dq motor interface, independent of frozen Mf.

F is the amplitude-invariant dq coenergy potential before the 3/2 factor.
lambda = grad_i F; physical coenergy = 1.5 F.
Coefficients may be fitted to field data, but software fitting alone grants no
field-map validity. Every call checks a caller-supplied frozen domain.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class FieldState:
    F_AWb: float
    lambda_dq_Wb: np.ndarray
    differential_H: np.ndarray
    F_theta_AWb: float
    lambda_theta_Wb: np.ndarray
    F_temperature_AWb_K: float
    lambda_temperature_Wb_K: np.ndarray


class CoenergyMap:
    """Sparse current polynomials times electric-angle Fourier harmonics.

    term=(id_power,iq_power,harmonic,kind); kind is cos/sin. T coefficients
    interpolate linearly between explicitly supplied temperature planes.
    The constant potential datum is required for temperature-energy exchange;
    flux-only fits cannot identify it and must retain that limitation.
    """
    def __init__(self, terms, coefficients, temperatures_C, current_center_A,
                 current_scale_A, domain, pole_pairs, Rs20_phase_ohm,
                 alpha_R_per_K=0.00393, metadata=None):
        self.terms=tuple(tuple(t) for t in terms)
        self.coefficients=np.array(coefficients,dtype=float,copy=True)
        self.temperatures=np.array(temperatures_C,dtype=float)
        self.center=np.array(current_center_A,dtype=float)
        self.scale=np.array(current_scale_A,dtype=float)
        self.domain=dict(domain);self.pole_pairs=float(pole_pairs)
        self.Rs20=float(Rs20_phase_ohm);self.alpha_R=float(alpha_R_per_K)
        self.metadata=dict(metadata or {})
        if self.coefficients.shape!=(len(self.temperatures),len(self.terms)):
            raise ValueError('Coefficient shape mismatch')
        if len(self.temperatures)<1 or np.any(np.diff(self.temperatures)<=0):
            raise ValueError('Ordered temperature planes required')
        if self.center.shape!=(2,) or self.scale.shape!=(2,) or np.any(self.scale<=0):
            raise ValueError('Current normalization invalid')
        if not np.all(np.isfinite(self.coefficients)) or self.pole_pairs<=0 or self.Rs20<=0:
            raise ValueError('Invalid field coefficients')
        for a,b,h,kind in self.terms:
            if a<0 or b<0 or h<0 or int(a)!=a or int(b)!=b or int(h)!=h or kind not in ('cos','sin'):
                raise ValueError('Invalid scalar-potential basis')
        for ar in (self.coefficients,self.temperatures,self.center,self.scale):ar.setflags(write=False)

    @staticmethod
    def _power(x,n,derivative):
        if n<derivative:return 0.
        factor=math.prod(range(n-derivative+1,n+1))
        return factor*x**(n-derivative)

    def basis(self,id_A,iq_A,theta_e,di=0,dq=0,dtheta=0):
        xd,xq=(np.array([id_A,iq_A])-self.center)/self.scale
        ans=[]
        for a,b,h,kind in self.terms:
            angular=(math.cos if kind=='cos' else math.sin)(h*theta_e+dtheta*math.pi/2)
            angular*=h**dtheta if dtheta else 1.
            ans.append(self._power(xd,a,di)*self._power(xq,b,dq)*angular/
                       (self.scale[0]**di*self.scale[1]**dq))
        return np.array(ans)

    def _temperature_coefficients(self,T):
        if T<self.temperatures[0] or T>self.temperatures[-1]:
            raise ValueError('FIELD_DOMAIN_TEMPERATURE')
        if len(self.temperatures)==1:
            if T!=self.temperatures[0]:raise ValueError('FIELD_DOMAIN_TEMPERATURE')
            return self.coefficients[0],np.zeros_like(self.coefficients[0])
        k=int(np.clip(np.searchsorted(self.temperatures,T,side='right')-1,0,len(self.temperatures)-2))
        span=self.temperatures[k+1]-self.temperatures[k]
        slope=(self.coefficients[k+1]-self.coefficients[k])/span
        return self.coefficients[k]+(T-self.temperatures[k])*slope,slope

    def evaluate(self,id_A,iq_A,theta_e,T_C,omega_rad_s=0):
        values=(id_A,iq_A,theta_e,T_C,omega_rad_s)
        if not all(math.isfinite(float(x)) for x in values):raise ValueError('NONFINITE_FIELD_STATE')
        for value,key in ((id_A,'id_A'),(iq_A,'iq_A'),(T_C,'temperature_C'),(omega_rad_s,'omega_rad_s')):
            lo,hi=self.domain[key]
            if value<lo or value>hi:raise ValueError(f'FIELD_DOMAIN_{key}: value={value:.17g}; allowed=[{lo},{hi}]')
        if math.hypot(id_A,iq_A)>self.domain['dq_norm_max_A']:
            raise ValueError('FIELD_DOMAIN_CURRENT_NORM')
        c,ct=self._temperature_coefficients(T_C)
        f=self.basis(id_A,iq_A,theta_e)
        fd=self.basis(id_A,iq_A,theta_e,di=1);fq=self.basis(id_A,iq_A,theta_e,dq=1)
        fdd=self.basis(id_A,iq_A,theta_e,di=2)
        fqq=self.basis(id_A,iq_A,theta_e,dq=2)
        fdq=self.basis(id_A,iq_A,theta_e,di=1,dq=1)
        H=np.array([[fdd@c,fdq@c],[fdq@c,fqq@c]])
        minimum=float(np.linalg.eigvalsh(H)[0])
        if minimum<=self.domain.get('minimum_differential_inductance_H',0):
            raise ValueError('NONPOSITIVE_DIFFERENTIAL_ENERGY_HESSIAN')
        return FieldState(float(f@c),np.array([fd@c,fq@c]),H,
                          float(self.basis(id_A,iq_A,theta_e,dtheta=1)@c),
                          np.array([self.basis(id_A,iq_A,theta_e,di=1,dtheta=1)@c,
                                    self.basis(id_A,iq_A,theta_e,dq=1,dtheta=1)@c]),
                          float(f@ct),np.array([fd@ct,fq@ct]))

    def electrical_rhs(self,current_A,voltage_V,theta_e,T_C,omega_rad_s,Tdot_C_s=0):
        i=np.asarray(current_A,dtype=float);v=np.asarray(voltage_V,dtype=float)
        if i.shape!=(2,) or v.shape!=(2,) or not np.all(np.isfinite(v)) or not math.isfinite(Tdot_C_s):
            raise ValueError('Invalid electrical input')
        f=self.evaluate(*i,theta_e,T_C,omega_rad_s)
        R=self.Rs20*(1+self.alpha_R*(T_C-20))
        if R<=0:raise ValueError('NONPOSITIVE_TEMPERATURE_RESISTANCE')
        we=self.pole_pairs*omega_rad_s
        Jlambda=np.array([-f.lambda_dq_Wb[1],f.lambda_dq_Wb[0]])
        rhs=v-R*i-we*Jlambda-we*f.lambda_theta_Wb-f.lambda_temperature_Wb_K*Tdot_C_s
        didt=np.linalg.solve(f.differential_H,rhs)
        torque=1.5*self.pole_pairs*(f.lambda_dq_Wb[0]*i[1]-f.lambda_dq_Wb[1]*i[0]+f.F_theta_AWb)
        energy=1.5*(i@f.lambda_dq_Wb-f.F_AWb)
        copper=1.5*R*(i@i)
        exchange=1.5*f.F_temperature_AWb_K*Tdot_C_s
        dflux=f.differential_H@didt+we*f.lambda_theta_Wb+f.lambda_temperature_Wb_K*Tdot_C_s
        denergy=1.5*(i@dflux-f.F_theta_AWb*we-f.F_temperature_AWb_K*Tdot_C_s)
        electrical=1.5*(i@v)
        residual=electrical-copper-torque*omega_rad_s-denergy-exchange
        return dict(dcurrent_A_s=didt,torque_Nm=float(torque),magnetic_energy_J=float(energy),
                    copper_W=float(copper),electrical_W=float(electrical),
                    magnetic_denergy_W=float(denergy),temperature_exchange_W=float(exchange),
                    energy_identity_residual_W=float(residual),field=f)


def fit_flux_potential(template, samples, temperature_C, potential_datum=None):
    """Linear fit of one coenergy plane using λ and optional Maxwell torque.

    samples: id_A,iq_A,theta_e_rad,lambda_d_Wb,lambda_q_Wb, optional torque_Nm.
    Each row may set flux_weight and torque_weight (explicit frozen units).
    The fitted potential datum must be specified externally; otherwise it is
    fixed to zero and temperature-dependent total energy is not identifiable.
    Returns residuals; does not accept the field map or adjust validity domain.
    """
    A=[];y=[];tags=[]
    for row in samples:
        id_A,iq_A,theta=row['id_A'],row['iq_A'],row['theta_e_rad']
        bd=template.basis(id_A,iq_A,theta,di=1)
        bq=template.basis(id_A,iq_A,theta,dq=1)
        weight=float(row.get('flux_weight',1.))
        for name,basis in [('lambda_d_Wb',bd),('lambda_q_Wb',bq)]:
            A.append(weight*basis);y.append(weight*row[name]);tags.append(name)
        if 'torque_Nm' in row:
            weight=float(row.get('torque_weight',1.))
            basis=1.5*template.pole_pairs*(iq_A*bd-id_A*bq+template.basis(id_A,iq_A,theta,dtheta=1))
            A.append(weight*basis);y.append(weight*row['torque_Nm']);tags.append('torque_Nm')
    if potential_datum is not None:
        A.append(template.basis(0,0,0));y.append(float(potential_datum));tags.append('potential_datum')
    A=np.asarray(A);y=np.asarray(y)
    coefficients,residual,rank,singular=np.linalg.lstsq(A,y,rcond=None)
    error=A@coefficients-y
    return dict(coefficients=coefficients.tolist(),rank=int(rank),basis_count=len(template.terms),
                max_weighted_residual=float(np.max(abs(error))),
                weighted_RMS_residual=float(np.sqrt(np.mean(error**2))),
                per_quantity_max_weighted_residual={t:float(np.max(abs(error[np.array(tags)==t]))) for t in set(tags)},
                potential_datum_supplied=potential_datum is not None,
                temperature_energy_gauge_identified=potential_datum is not None,
                field_map_accepted=False,temperature_C=temperature_C)
