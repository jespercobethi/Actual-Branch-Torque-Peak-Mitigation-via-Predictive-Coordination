from pathlib import Path
import sys,numpy as np,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
sys.path.insert(0,str(PREV/'em'));from motor_geometry import derive,build_geometry
from scipy.linalg import expm
from scipy.integrate import solve_ivp
field=read(OLD/'em/verified_joint_refinement_receipt.json');lookup={p['name']:p for p in field['points']}
def other(p):
 v=p['object_loss_average_W'];return np.array([0.,sum(x for k,x in v.items() if 'CoreLoss' in k and 'Stator' in k),sum(x for k,x in v.items() if 'CoreLoss' in k and 'RotorSteel' in k)+p['SolidLoss_last_cycle_W'],10.])
onloss=other(lookup['B8_Q80_dt0125_MeshFine']);offloss=other(lookup['B4_NoLoad']);base=read(PREV/'config/conditional_motor_library_v2.json');alpha=read(PREV/'config/conditional_thermal_library_v2.json')['alpha_R_per_K'];rows=[];checks=[]
for design in read(ROOT/'reports/thermal_pareto_requirements.json')['designs']:
 cfg=copy.deepcopy(base);cfg['winding']['fill_factor_assumed']=design['fill'];d=derive(cfg,build_geometry(cfg));R=d['Rs_phase_20C_ohm'];C=np.array([d['copper_mass_kg']*385,d['stator_steel_mass_kg']*460,d['rotor_steel_mass_kg']*460+d['magnet_mass_kg']*450,12000.]);Gw,Ga=design['Gw_W_K'],design['Ga_W_K'];edges=[(0,1,Gw),(1,2,4),(1,3,35),(2,3,3)]
 for cooling in [.5,1,2]:
  G=np.zeros((4,4))
  for i,j,g in edges:G[i,i]+=g;G[j,j]+=g;G[i,j]-=g;G[j,i]-=g
  ambient=np.array([0,0,0,Ga*cooling]);G+=np.diag(ambient)
  for scale in [.8,1,1.2]:
   def system(current,loss):
    K=np.zeros((4,4));K[0,0]=1.5*R*current**2*alpha;P=loss*scale;P[0]+=1.5*R*current**2*(1+alpha*20);A=(-G+K)/C[:,None]
    assert np.linalg.eigvals(A).real.max()<0
    M=np.zeros((7,7));M[:4,:4]=A;M[:4,4]=P/C;M[5,:4]=K.sum(axis=0);M[5,4]=P.sum();M[6,:4]=ambient;return A,P,K,M
   Aon,Pon,Kon,Mon=system(80,onloss);Aoff,Poff,Koff,Moff=system(0,offloss);on,off=expm(Mon*10),expm(Moff*50);cycle=off@on;fixed=np.linalg.solve(np.eye(4)-cycle[:4,:4],cycle[:4,4]);end=cycle@np.r_[fixed,1,0,0]
   closure=float(abs(end[:4]-fixed).max());balance=float(abs(C@(end[:4]-fixed)-end[5]+end[6]));assert closure<1e-7 and balance<1e-5
   paths={}
   for h in [1.,.5]:
    z=np.r_[fixed,1,0,0];path=[z[:4].copy()];maps=[expm(Mon*h),expm(Moff*h)]
    for k in range(round(60/h)):z=maps[int(k*h>=10)]@z;path.append(z[:4].copy())
    paths[h]=np.array(path)
   difference=float(abs(paths[1.]-paths[.5][::2]).max());assert difference<1e-7
   # Continuous-time comparison certificate, not merely sampled maxima.
   Pmax=np.maximum(Pon,Poff);upper=np.linalg.solve(G-Kon,Pmax);assert np.all(Aon-np.diag(np.diag(Aon))>=-1e-14)
   assert np.max(Aon@upper+Pon/C)<1e-10 and np.max(Aoff@upper+Poff/C)<1e-10
   assert np.max(paths[.5]-upper)<1e-7 and upper.max()+40<=120+1e-7
   row=dict(fill=design['fill'],design=design['design'],cooling=cooling,loss_multiplier=scale,periodic_sampled_max_C=float(paths[.5].max()+40),all_time_comparison_upper_C=float(upper.max()+40),closure_C=closure,energy_balance_J=balance,step_refinement_C=difference);rows.append(row)
   if (cooling,scale) in [(.5,1.2),(1,1)]:
    x=fixed.copy()
    for duration,current,loss in [(10,80,onloss),(50,0,offloss)]:
     def rhs(t,theta):
      q=loss*scale;q[0]+=1.5*R*current**2*(1+alpha*(20+theta[0]));
      for i,j,g in edges:flow=g*(theta[j]-theta[i]);q[i]+=flow;q[j]-=flow
      q-=ambient*theta;return q/C
     sol=solve_ivp(rhs,(0,duration),x,method='Radau',rtol=1e-10,atol=1e-10);assert sol.success;x=sol.y[:,-1]
    error=float(abs(x-fixed).max());assert error<1e-6;checks.append(dict(fill=design['fill'],design=design['design'],cooling=cooling,scale=scale,Radau_cycle_difference_C=error))
write(ROOT/'reports/thermal_pareto_duty_verification.json',dict(status='PASS_ALL36_UNCERTAINTY_DUTIES_AND_CONTINUOUS_COMPARISON_BOUND',utc=utc(),conditions=rows,independent_graph_checks=checks,cycles_period_s=60,on80A_s=10,off_s=50,speed_rpm=200,all_time_proof_scope='Positive four-node temperature-feedback model with named fixed losses; Aon Metzler/Hurwitz and common upper vector dominates both on/off vector fields',actual_rating_complete=False,measured_cooling_or_duty=False))
print('PARETO_DUTY36_PASS max_comparison_C='+str(max(r['all_time_comparison_upper_C'] for r in rows)),flush=True)
