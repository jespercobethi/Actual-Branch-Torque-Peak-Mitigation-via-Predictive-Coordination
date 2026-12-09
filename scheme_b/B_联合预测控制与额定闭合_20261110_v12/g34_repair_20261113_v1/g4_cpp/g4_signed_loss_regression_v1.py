"""Independent signed analytic fixture and three-shaft conservation / RK4 checks."""
from g4_cpp_common import EVIDENCE, REPORTS, guard, read, sha, utc, write_new
from g4_signed_loss_backend_v1 import SignedLossSpec, SignedLossBackend, NativeSignedLoss, NativeSignedLossPlant
from g4_cpp_validate_v1 import synthetic, plant
from dataclasses import replace
from pathlib import Path
from scipy.interpolate import RegularGridInterpolator
import argparse
import numpy as np


def fixture():
    axes=((20.,120.),(-2.,0.,2.),(-82.,0.,82.),(-55.,-21.,23.,55.))
    values=np.zeros(tuple(map(len,axes))+(3,)); coefficients=np.zeros(values.shape[:3]+(2,3,2))
    for ind in np.ndindex(values.shape[:3]):
        T,id_,iq=[axes[a][k] for a,k in enumerate(ind)]
        scale=(1+.002*(T-20)+.014*id_+.001*iq)
        # Deliberately unequal signed loss curves and nonzero current cross-dependence.
        coefficients[ind]=np.array([[[0,.014],[1.4,.032],[.25,.013]],
                                    [[0,.007],[1.1,.019],[.18,.010]]])*scale
        for j,w in enumerate(axes[3]):
            c=coefficients[ind][int(w>0)]
            values[ind][j]=c@np.array([abs(w),w*w])
    return SignedLossSpec(*axes,values,2.5,dict(scope='ANALYTIC_SOFTWARE_ONLY')),coefficients


def main(tag,receipt):
    guard(); r=read(receipt)
    assert r['actual_exit_code']==0 and r['dll_sha256']==sha(r['dll'])
    assert all(sha(p)==h for p,h in r['sources'].items())
    backend=SignedLossBackend(r['dll']); spec,coefs=fixture(); reg=spec.regularization_rad_s
    loss=NativeSignedLoss(backend,spec); output=REPORTS/(tag+'.json')
    assert not output.exists(); checks=[]
    def check(name,ok,**data):
        checks.append(dict(name=name,passed=bool(ok),**data))
        if not ok:
            write_new(output,dict(utc=utc(),status='FAIL',checks=checks,G4_pass=False))
            raise AssertionError(name)
    axis=(spec.temperatures_C,spec.id_A,spec.iq_A)
    alt=RegularGridInterpolator(axis,coefs)
    q0=RegularGridInterpolator(axis,np.min(coefs@np.array([reg,reg*reg]),axis=-2)/reg**2)
    data=RegularGridInterpolator((*axis,spec.omega_rad_s),spec.values_W)
    def reference(T,id_,iq,w):
        v=abs(w)
        if w==0: return np.zeros(4)
        if (w<0 and v>=21.) or w>=23.:
            P=data([[T,id_,iq,w]])[0]
        else:
            c=alt([[T,id_,iq]])[0,int(w>0)]
            P=c@np.array([v,v*v])
            if v<reg:
                z=v/reg; blend=3*z*z-2*z*z*z
                P=blend*P+(1-blend)*q0([[T,id_,iq]])[0]*v*v
        return np.r_[P,P.sum()/w]
    e=[]; min_power=float('inf'); max_drag_identity=0.
    for T in (20.,73.,120.):
        for id_ in (-2.,.33,2.):
            for iq in (-82.,-31.,0.,29.,82.):
                for w in (-55.,-38.,-21.,-13.3,-reg,-.7,-1e-8,0.,1e-8,1.3,reg,15.3,23.,39.,55.):
                    sol=loss.evaluate(T,id_,iq,w); expect=reference(T,id_,iq,w)
                    e.append(float(abs(sol-expect).max())); min_power=min(min_power,float(sol[:3].min()))
                    max_drag_identity=max(max_drag_identity,abs(float(sol[3]*w-sol[:3].sum())))
    check('signed_grid_and_regularization_match_independent_equations',max(e)<1e-10,points=len(e),max_error=max(e))
    check('passive_power_and_drag_identity',min_power>=0 and max_drag_identity<1e-10,
          smallest_component_W=min_power,maximum_identity_W=max_drag_identity)
    asym=loss.evaluate(73,0,29,-30)[:3]-loss.evaluate(73,0,29,30)[:3]
    check('direction_changes_loss_not_only_force_sign',np.all(abs(asym)>1.),reverse_minus_forward_W=asym.tolist())
    for edge in (-reg,0.,reg):
        h=1e-6
        left,center,right=[loss.evaluate(80,.2,11,edge+k*h)[3] for k in (-1,0,1)]
        check('continuous_drag_derivative_at_'+str(edge),abs((right-center)/h-(center-left)/h)<1e-5)
    bad=spec.values_W.copy();bad[0,0,0,0,1]=1.
    tests=[('positive_speed_domain',lambda:loss.evaluate(80,0,0,55.1)),
           ('negative_speed_domain',lambda:loss.evaluate(80,0,0,-55.1)),
           ('negative_current_domain',lambda:loss.evaluate(80,0,-82.1,0.)),
           ('temperature_domain',lambda:loss.evaluate(120.1,0,1,2.)),
           ('negative_core_coefficients',lambda:NativeSignedLoss(backend,replace(spec,values_W=bad))),
           ('single_speed_each_side',lambda:NativeSignedLoss(backend,replace(spec,omega_rad_s=(-55.,55.),values_W=spec.values_W[:,:,:,[0,3],:]))),
           ('unverified_formal_map',lambda:NativeSignedLoss(backend,replace(spec,physical_dynamic_map_accepted=True)))]
    for name,op in tests:
        try: op()
        except ValueError as exc: check('refused_'+name,True,reason=str(exc))
        else: check('refused_'+name,False)
    motor=synthetic(); m=plant(motor); signed=NativeSignedLossPlant(backend,m,[spec]*3)
    x=np.array([.01,30.,.1,5., .012,-31.,-.4,-4., -.008,.3,.5,3.,0.,.01]); u=np.array([[.1,6],[.2,5],[-.1,4]])
    dt=.0001; T=[73.]*3; load=200.; conservative=signed.base
    def rhs(z):
        dx,_=conservative.rhs(z,u,load,T)
        for k,b in enumerate(z[:12].reshape(3,4)):
            dx[4*k+1] -= reference(T[k],b[2],b[3],b[1])[3]/m.rotor_J[k]
        return dx
    dx,d=signed.rhs(x,u,load,T)
    dr=float(abs(dx-rhs(x)).max())
    check('three_rotors_get_own_signed_drag_once',dr<1e-10,max_rhs_abs_delta=dr)
    k1=rhs(x);k2=rhs(x+.5*dt*k1);k3=rhs(x+.5*dt*k2);k4=rhs(x+dt*k3)
    next_=x+dt*(k1+2*k2+2*k3+k4)/6
    ds=float(abs(next_-signed.step(x,u,load,T)).max())
    check('signed_complete_rk4_step_matches_separate_reconstruction',ds<1e-10,max_state_abs_delta=ds)
    h=1e-8
    def energy(z): return signed.rhs(z,u,load,T)[1]['energy_J']
    numerical=(energy(x+h*dx)-energy(x-h*dx))/(2*h)
    algebra=d['electrical_W']-d['copper_W']-d['viscous_W']-d['load_power_W']-d['total_noncopper_W']
    check('directional_total_energy_ledger',abs(numerical-algebra)<3e-5,fd_W=numerical,ledger_W=algebra)
    write_new(output,dict(utc=utc(),status='SIGNED_KERNEL_SOFTWARE_PASS',checks=checks,
        source_sha256=sha(__file__),compile_receipt=dict(path=str(receipt),sha256=sha(receipt)),dll_sha256=r['dll_sha256'],
        signed_actual_loss_fixture=True,native_Maxwell_full_domain_validated=False,formal_G4_trajectories=0,G4_pass=False))
    guard(); print(f'G4_SIGNED_LOSS_REGRESSION_PASS {len(checks)} checks, {len(e)} points',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);p.add_argument('--build-tag',required=True);a=p.parse_args()
    assert all(t.isascii() and t.replace('_','').isalnum() for t in (a.tag,a.build_tag))
    main(a.tag,EVIDENCE/(a.build_tag+'_compile_receipt.json'))
