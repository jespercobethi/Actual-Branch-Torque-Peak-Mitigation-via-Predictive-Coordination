"""Auditable conditional LPTN: exact affine propagation and independent ODE check.

All thermal boundaries, specific heats, non-copper losses and temperature limits
are named assumptions. This is not a measured motor rating or full G3 closure.
"""
from pathlib import Path
import json,csv,math,hashlib,argparse
import numpy as np
from scipy.linalg import expm
from scipy.integrate import solve_ivp
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--config',default='config/conditional_thermal.json');parser.add_argument('--motor-export',default='em/geometric_motor_export.json');parser.add_argument('--output-dir',default='thermal');args=parser.parse_args()
OUTDIR=ROOT/args.output_dir;OUTDIR.mkdir(parents=True,exist_ok=True)
c=json.loads((ROOT/args.config).read_text(encoding='utf-8'))
d=json.loads((ROOT/args.motor_export).read_text(encoding='utf-8'))
assert c['design_id']==d['design_id']
Tamb=c['ambient_C'];R20=d['Rs_phase_20C_ohm'];alpha=c['alpha_R_per_K']
# Geometry-derived masses; heat capacities are explicit textbook-scale assumptions.
cp=dict(copper=385,steel=460,magnet=450)
C=np.array([d['copper_mass_kg']*cp['copper'],d['stator_steel_mass_kg']*cp['steel'],d['rotor_steel_mass_kg']*cp['steel']+d['magnet_mass_kg']*cp['magnet'],c['thermal_capacitance_J_K'][3]])
G0=np.zeros((4,4))
for i,j,g in c['conductance_edges_W_K']:
    i,j=int(i),int(j);G0[i,i]+=g;G0[j,j]+=g;G0[i,j]-=g;G0[j,i]-=g
ga0=np.array(c['ambient_conductance_W_K'],dtype=float)
Pother=np.array(c['other_losses_W'],dtype=float)
def matrices(current,cooling=1.):
    ga=ga0*cooling;G=G0+np.diag(ga)
    K=np.zeros((4,4));K[0,0]=1.5*R20*current**2*alpha
    P=Pother.copy();P[0]+=1.5*R20*current**2*(1+alpha*(Tamb-20))
    A=(-G+K)/C[:,None];f=P/C
    return A,f,K,P,ga
def transition(current,h,cooling=1.):
    A,f,K,P,ga=matrices(current,cooling)
    # [theta(4), affine 1, integrated heat in, integrated heat out].
    M=np.zeros((7,7));M[:4,:4]=A;M[:4,4]=f
    M[5,:4]=K.sum(axis=0);M[5,4]=P.sum();M[6,:4]=ga
    return expm(M*h)
def steady(current,cooling=1.):
    A,f,*_=matrices(current,cooling)
    stable=bool(np.max(np.linalg.eigvals(A).real)<0)
    theta=np.linalg.solve(-A,f) if stable else np.full(4,np.inf)
    return theta+Tamb,stable
def simulate(h=1.,hot=0.,cooling=1.):
    duty=c['duty'];period=duty['period_s'];on=duty['on_s'];cycles=duty['cycles'];N=round(period*cycles/h)
    assert abs(N*h-period*cycles)<1e-8 and abs(on/h-round(on/h))<1e-8
    z=np.r_[np.full(4,hot),1.,0.,0.];records=[np.r_[0,z[:4]+Tamb,z[5:]]]
    maps={i:transition(i,h,cooling) for i in [duty['on_phase_peak_A'],duty['off_phase_peak_A']]}
    for k in range(N):
        current=duty['on_phase_peak_A'] if (k*h)%period<on else duty['off_phase_peak_A']
        z=maps[current]@z
        records.append(np.r_[(k+1)*h,z[:4]+Tamb,z[5:]])
    return np.array(records),z
data,z=simulate(1.)
half,zh=simulate(.5)
hot,zhot=simulate(1.,hot=30.)
assert np.max(np.abs(data[:,1:5]-half[::2,1:5]))<1e-8
energy_error=abs(float(C@(z[:4])-z[5]+z[6]))
assert energy_error<max(1e-5,1e-10*abs(z[5]))
# Independent solver and independent RHS expression, over switched on/off stages.
theta=np.zeros(4);independent_time=600.;duty=c['duty'];G=G0+np.diag(ga0)
for start in range(0,int(independent_time),int(duty['period_s'])):
    for seconds,current in [(duty['on_s'],duty['on_phase_peak_A']),(duty['period_s']-duty['on_s'],duty['off_phase_peak_A'])]:
        def rhs(t,x):
            power=Pother.copy();power[0]+=1.5*R20*current**2*(1+alpha*(x[0]+Tamb-20))
            return (power-G@x)/C
        sol=solve_ivp(rhs,(0,seconds),theta,method='Radau',rtol=1e-10,atol=1e-10)
        assert sol.success;theta=sol.y[:,-1]
independent_difference=float(np.max(np.abs(theta+Tamb-data[int(independent_time),1:5])))
assert independent_difference<1e-5
with (OUTDIR/'duty_temperature.csv').open('w',newline='',encoding='utf-8') as f:
    wr=csv.writer(f);wr.writerow(['t_s',*[x+'_C' for x in c['nodes']],'heat_input_J','heat_rejected_J']);wr.writerows(data)
rows=[]
for cooling in c['cooling_multipliers']:
    for current in c['continuous_phase_peak_A']:
        T,stable=steady(current,cooling)
        rows.append(dict(cooling_multiplier=cooling,phase_peak_A=current,phase_RMS_A=current/math.sqrt(2),stable=stable,**{n+'_C':float(v) for n,v in zip(c['nodes'],T)},assumed_limit_satisfied=bool(stable and max(T)<=c['conditional_winding_limit_C'])))
with (OUTDIR/'conditional_continuous_sensitivity.csv').open('w',newline='',encoding='utf-8') as f:
    wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
limits=[]
for cooling in c['cooling_multipliers']:
    lo,hi=0.,200.
    for _ in range(60):
        mid=(lo+hi)/2;T,stable=steady(mid,cooling)
        if stable and max(T)<=c['conditional_winding_limit_C']:lo=mid
        else:hi=mid
    limits.append(dict(cooling_multiplier=cooling,conditional_phase_peak_A=lo,conditional_phase_RMS_A=lo/math.sqrt(2),limit_C=c['conditional_winding_limit_C'],basis='ASSUMED_STEADY_BOUNDARIES_AND_NON_COPPER_LOSSES'))
last_cycle_delta=float(np.max(np.abs(data[-61:,1:5]-data[-121:-60,1:5])))
# Solve the exact periodic fixed point rather than mislabel a finite 120-cycle
# transient as converged. Retain the observed finite-cycle nonconvergence.
monodromy=transition(duty['off_phase_peak_A'],duty['period_s']-duty['on_s'])@transition(duty['on_phase_peak_A'],duty['on_s'])
rho=float(max(abs(np.linalg.eigvals(monodromy[:4,:4]))));assert rho<1
periodic_theta=np.linalg.solve(np.eye(4)-monodromy[:4,:4],monodromy[:4,4])
zp=np.r_[periodic_theta,1.,0.,0.];periodic_records=[np.r_[0,zp[:4]+Tamb]]
for k in range(int(duty['period_s'])):
    ii=duty['on_phase_peak_A'] if k<duty['on_s'] else duty['off_phase_peak_A']
    zp=transition(ii,1)@zp;periodic_records.append(np.r_[k+1,zp[:4]+Tamb])
periodic_records=np.array(periodic_records)
periodic_residual=float(max(abs(zp[:4]-periodic_theta)));assert periodic_residual<1e-9
assert abs(float(C@(zp[:4]-periodic_theta)-zp[5]+zp[6]))<1e-5
with (OUTDIR/'periodic_steady_temperature.csv').open('w',newline='',encoding='utf-8') as f:
    wr=csv.writer(f);wr.writerow(['t_s',*[x+'_C' for x in c['nodes']]]);wr.writerows(periodic_records)
report=dict(status='CONDITIONAL_THERMAL_NUMERICS_VERIFIED_REAL_RATING_OPEN',design_id=d['design_id'],specific_heat_assumptions_J_kg_K=cp,derived_capacitance_J_K=C.tolist(),Rs_20C_phase_ohm=R20,Rs_temperature_feedback_enabled=True,geometry_mass_linked=True,energy_balance_residual_J=energy_error,temperature_step_refinement_max_C=float(np.max(np.abs(data[:,1:5]-half[::2,1:5]))),independent_Radau_comparison_max_C=independent_difference,periodic_last_cycle_delta_C=last_cycle_delta,periodic_converged=last_cycle_delta<.01,cold_duty_max_C=np.max(data[:,1:5],axis=0).tolist(),hot_duty_max_C=np.max(hot[:,1:5],axis=0).tolist(),continuous_conditional_limits=limits,conditional_limit_C=c['conditional_winding_limit_C'],conditional_limit_evidence=c['temperature_limit_evidence'],non_copper_losses_evidence='ASSUMED_NOT_MEASURED_OR_FE_EXTRACTED',full_G3_numerical_rating_pass=False,experimental_thermal_validation_complete=False,checks_passed=5,remaining=c['missing'])
(OUTDIR/'thermal_checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
report.update(periodic_exact_fixed_point_verified=True,periodic_fixed_point_closure_C=periodic_residual,periodic_transition_spectral_radius=rho,periodic_steady_max_C=periodic_records[:,1:5].max(axis=0).tolist(),finite_120_cycle_converged=report['periodic_converged'],checks_passed=7,source_hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in [args.config,args.motor_export,'thermal/run_conditional_thermal.py']})
(OUTDIR/'thermal_checks_with_periodic.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
