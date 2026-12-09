from pathlib import Path
import sys,copy,math,csv,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
sys.path.insert(0,str(PREV/'em'));from motor_geometry import derive,build_geometry
from scipy.linalg import expm
from scipy.integrate import solve_ivp
field=read(OLD/'em/verified_joint_refinement_receipt.json');points={p['name']:p for p in field['points']};p=points['B8_Q80_dt0125_MeshFine'];objects=p['object_loss_average_W']
Ps=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'Stator' in k);Pr=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'RotorSteel' in k)+p['SolidLoss_last_cycle_W'];other=np.array([0.,Ps,Pr,10.])
thermal=read(PREV/'config/conditional_thermal_library_v2.json');base=read(PREV/'config/conditional_motor_library_v2.json');alpha=thermal['alpha_R_per_K'];Tamb=40.;target=115.;theta_limit=target-Tamb
M=np.array([[4+35,-4],[-4,4+3.]]);R=np.linalg.inv(M);reports=[];allrows=[]
write(ROOT/'config/thermal_pareto_details.json',dict(utc=utc(),Schur_formula='theta_w=(A_noncu+R_eff*P0)/(1-kappa*R_eff); R_eff=1/(Ga*cooling)+R11+1/Gw',
 target_constraint='a/Ga+b/Gw<=c with a=(sum(other)+Pc_at_limit)/cooling, b=Pc_at_limit, c=theta_limit-R11*(Ps+Pc_at_limit)-R12*Pr',
 dominance='Positive source/network: minimum cooling and maximum loss are worst; verify every one of the nine combinations numerically anyway',
 cost_proxy='Gw/18+Ga/12, units normalized; not identified manufacturing cost',nonlinear_program_replaced_with_separable_convex_constraint=True))
for fill in [.5,.6]:
 cfg=copy.deepcopy(base);cfg['winding']['fill_factor_assumed']=fill;d=derive(cfg,build_geometry(cfg));R20=d['Rs_phase_20C_ohm'];P0=1.5*R20*80**2*(1+alpha*(Tamb-20));kappa=1.5*R20*80**2*alpha;Pc=P0+kappa*theta_limit;worst=other*1.2
 a=(worst.sum()+Pc)/.5;b=Pc;c=theta_limit-R[0,0]*(worst[1]+Pc)-R[0,1]*worst[2];assert c>0
 factor=(math.sqrt(a/12)+math.sqrt(b/18))/c;candidates=[(math.sqrt(18*b)*factor,math.sqrt(12*a)*factor,'free_KKT')]
 for gw in [18.,36.]:
  if c-b/gw>0:candidates.append((gw,max(12.,a/(c-b/gw)),'fixed_Gw'))
 for ga in [12.,24.]:
  if c-a/ga>0:candidates.append((max(18.,b/(c-a/ga)),ga,'fixed_Ga'))
 feasible=[(gw,ga,label) for gw,ga,label in candidates if 18-1e-8<=gw<=36+1e-8 and 12-1e-8<=ga<=24+1e-8 and a/ga+b/gw<=c+1e-8]
 assert feasible;gw,ga,label=min(feasible,key=lambda v:v[0]/18+v[1]/12)
 def temperatures(gw,ga,cooling,scale):
  G=np.array([[gw,-gw,0,0],[-gw,gw+4+35,-4,-35],[0,-4,4+3,-3],[0,-35,-3,35+3+ga*cooling]],dtype=float);L=G.copy();L[0,0]-=kappa;P=other*scale;P[0]+=P0
  assert np.linalg.eigvalsh(L).min()>0;return Tamb+np.linalg.solve(L,P),L,P,G
 # KKT checks give a sufficient optimum certificate for the convex proxy model.
 interior=[i for i,(x,lo,hi) in enumerate([(gw,18,36),(ga,12,24)]) if lo+1e-6<x<hi-1e-6]
 ratios=[(1/18)*gw**2/b,(1/12)*ga**2/a];lam=float(np.mean([ratios[i] for i in interior])) if interior else max(ratios)
 grad=np.array([1/18-lam*b/gw**2,1/12-lam*a/ga**2]);residual=[]
 for i,(x,lo,hi) in enumerate([(gw,18,36),(ga,12,24)]):
  residual.append(max(0,-grad[i]) if x<=lo+1e-6 else max(0,grad[i]) if x>=hi-1e-6 else abs(grad[i]))
 assert max(residual)<1e-8
 designs=[('minimum_proxy',gw,ga)]
 if c-b/27>0:
  fixed_ga=a/(c-b/27)
  if 12<=fixed_ga<=24:designs.append(('keep_Gw27_reduce_ambient',27.,fixed_ga))
 for design,Gw,Ga in designs:
  rows=[]
  for cooling in [.5,1,2]:
   for scale in [.8,1,1.2]:
    T,L,P,G=temperatures(Gw,Ga,cooling,scale);theta=T-Tamb;schurA=other.sum()*scale/(Ga*cooling)+R[0,0]*other[1]*scale+R[0,1]*other[2]*scale;Reff=1/(Ga*cooling)+R[0,0]+1/Gw;analytic=(schurA+Reff*P0)/(1-kappa*Reff)
    assert abs(analytic-theta[0])<1e-8 and T.max()<=target+1e-7
    row=dict(fill=fill,design=design,Gw_W_K=Gw,Ga_W_K=Ga,cooling=cooling,noncu_multiplier=scale,maximum_C=float(T.max()),winding_C=float(T[0]),nominal_proxy_cost=Gw/18+Ga/12,Schur_difference_C=abs(analytic-theta[0]),steady_energy_residual_W=float(abs((G@theta).sum()-(P+kappa*theta[0]*np.array([1,0,0,0])) .sum())))
    assert row['steady_energy_residual_W']<1e-6;rows.append(row);allrows.append(row)
  # Independent graph-RHS transient convergence at the worst condition.
  C=np.array([d['copper_mass_kg']*385,d['stator_steel_mass_kg']*460,d['rotor_steel_mass_kg']*460+d['magnet_mass_kg']*450,12000.]);T,L,P,G=temperatures(Gw,Ga,.5,1.2)
  def rhs(t,x):
   q=other*1.2;q[0]+=1.5*R20*80**2*(1+alpha*(Tamb+x[0]-20))
   for i,j,g in [(0,1,Gw),(1,2,4),(1,3,35),(2,3,3)]:flow=g*(x[j]-x[i]);q[i]+=flow;q[j]-=flow
   q[3]-=Ga*.5*x[3];return q/C
  sol=solve_ivp(rhs,(0,200000),np.zeros(4),method='Radau',rtol=1e-9,atol=1e-9);assert sol.success;diff=float(abs(sol.y[:,-1]+Tamb-T).max());assert diff<1e-5
  reports.append(dict(fill=fill,design=design,Gw_W_K=Gw,Ga_W_K=Ga,copper_mass_kg=d['copper_mass_kg'],nominal_proxy_cost=Gw/18+Ga/12,worst_C=max(r['maximum_C'] for r in rows),nominal_C=next(r['maximum_C'] for r in rows if r['cooling']==r['noncu_multiplier']==1),KKT_stationarity_residual=max(residual) if design=='minimum_proxy' else None,KKT_lambda=lam if design=='minimum_proxy' else None,Radau_steady_difference_C=diff,grid_parent_Gw27_Ga24_proxy=3.5,proxy_reduction_vs_parent_percent=100*(1-(Gw/18+Ga/12)/3.5),ambient_requirement_reduction_vs_parent_percent=100*(1-Ga/24)))
with (ROOT/'reports/thermal_pareto_all_conditions.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(allrows[0]));w.writeheader();w.writerows(allrows)
write(ROOT/'reports/thermal_pareto_requirements.json',dict(status='CONDITIONAL_ANALYTICAL_PARETO_REQUIREMENTS_VERIFIED',utc=utc(),designs=reports,total_conditions=len(allrows),internal_target_C=115,original_assumed_limit_C=120,physical_cooling_cost_identified=False,thermal_material_duty_limits_measured=False,actual_rating_complete=False))
print('THERMAL_PARETO_COMPLETE '+json.dumps(reports,ensure_ascii=True),flush=True)
