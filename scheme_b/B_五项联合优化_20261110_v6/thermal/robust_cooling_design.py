import sys,itertools,csv,copy,math,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from scipy.linalg import expm
from scipy.integrate import solve_ivp
sys.path.insert(0,str(PREV/'em'))
from motor_geometry import build_geometry,derive
out=ROOT/'thermal/robust_grid';out.mkdir(exist_ok=False)
field=read(OLD/'em/verified_joint_refinement_receipt.json');assert field['status']=='VERIFIED_CURRENT_CONDITIONAL_ROTATING_FIELD_STUDY_COMPLETE'
lookup={p['name']:p for p in field['points']};loaded=lookup['B8_Q80_dt0125_MeshFine'];no=lookup['B4_NoLoad']
def losses(p):
 objects=p['object_loss_average_W'];stator=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'Stator' in k);rotor=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'RotorSteel' in k)
 assert abs(stator+rotor-p['CoreLoss_last_cycle_W'])<.01
 return np.array([0.,stator,rotor+p['SolidLoss_last_cycle_W'],10.])
onloss,offloss=losses(loaded),losses(no)
base=read(PREV/'config/conditional_motor_library_v2.json');thermal=read(PREV/'config/conditional_thermal_library_v2.json')
Tamb=40.;alpha=thermal['alpha_R_per_K'];edges0=thermal['conductance_edges_W_K'];rows=[];designs=[];periods=[]
wave=np.genfromtxt(OLD/'em/B8_Q80_dt0125_MeshFine_verified_waveforms.csv',delimiter=',',names=True,encoding='utf-8-sig',deletechars='')
def model(fill,gw,ga):
 cfg=copy.deepcopy(base);cfg['winding']['fill_factor_assumed']=fill;d=derive(cfg,build_geometry(cfg));R=d['Rs_phase_20C_ohm']
 C=np.array([d['copper_mass_kg']*385,d['stator_steel_mass_kg']*460,d['rotor_steel_mass_kg']*460+d['magnet_mass_kg']*450,12000.])
 edges=copy.deepcopy(edges0);edges[0][2]=gw;G=np.zeros((4,4))
 for i,j,g in edges:i,j=int(i),int(j);G[i,i]+=g;G[j,j]+=g;G[i,j]-=g;G[j,i]-=g
 def state(current,cooling,other):
  ambient=np.array([0,0,0,ga*cooling]);K=np.zeros((4,4));K[0,0]=1.5*R*current**2*alpha
  P=other.copy();P[0]+=1.5*R*current**2*(1+alpha*(Tamb-20))
  A=(-G-np.diag(ambient)+K)/C[:,None];f=P/C
  return A,f,P,K,ambient
 def step(current,h,cooling,other):
  A,f,P,K,ambient=state(current,cooling,other);M=np.zeros((7,7));M[:4,:4]=A;M[:4,4]=f;M[5,:4]=K.sum(axis=0);M[5,4]=P.sum();M[6,:4]=ambient
  return expm(M*h)
 return d,R,C,edges,state,step
for fill,gw,ga in itertools.product([.5,.6],[18.,27.,36.],[12.,18.,24.]):
 d,R,C,edges,state,step=model(fill,gw,ga);identity=f'F{round(fill*100)}_Gw{gw:g}_Ga{ga:g}';cases=[]
 for cooling,scale in itertools.product([.5,1.,2.],[.8,1.,1.2]):
  A,f,P,K,ambient=state(80,cooling,onloss*scale);stable=np.linalg.eigvals(A).real.max()<0;assert stable
  theta=np.linalg.solve(-A,f);temperature=Tamb+theta
  power=onloss*scale;power[0]+=1.5*R*80**2*(1+alpha*(temperature[0]-20))
  graph=power.copy()
  for i,j,g in edges:i,j=int(i),int(j);flow=g*(theta[j]-theta[i]);graph[i]+=flow;graph[j]-=flow
  graph-=ambient*theta;residual=float(abs(graph).max());assert residual<1e-6
  on,off=step(80,10,cooling,onloss*scale),step(0,50,cooling,offloss*scale);cycle=off@on
  fixed=np.linalg.solve(np.eye(4)-cycle[:4,:4],cycle[:4,4]);end=cycle@np.r_[fixed,1,0,0];balance=float(abs(C@(end[:4]-fixed)-end[5]+end[6]));assert balance<1e-5
  paths={}
  for h in [1.,.5]:
   z=np.r_[fixed,1,0,0];path=[np.r_[0,z[:4]+Tamb]];maps={True:step(80,h,cooling,onloss*scale),False:step(0,h,cooling,offloss*scale)}
   for k in range(round(60/h)):z=maps[k*h<10]@z;path.append(np.r_[(k+1)*h,z[:4]+Tamb])
   paths[h]=np.array(path)
  difference=float(abs(paths[1.][:,1:]-paths[.5][::2,1:]).max());assert difference<1e-7
  hot_R=R*(1+alpha*(temperature[0]-20));v=np.array([wave[f'InducedVoltage(Phase{ph})']+hot_R*wave[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);va=2/3*(v[0]-.5*v[1]-.5*v[2]);vb=(v[1]-v[2])/math.sqrt(3);mask=wave['time_s']>=.1-1e-9;vmax=float(np.hypot(va[mask],vb[mask]).max())
  row=dict(design=identity,coil_region_copper_fill=fill,winding_stator_W_K=gw,housing_ambient_W_K=ga,cooling_multiplier=cooling,other_loss_multiplier=scale,copper_mass_kg=d['copper_mass_kg'],phase_R20_ohm=R,continuous80_max_C=float(max(temperature)),continuous80_winding_C=float(temperature[0]),periodic_max_C=float(paths[.5][:,1:].max()),hot_voltage_vector_peak_V=vmax,temperature_pass=bool(max(temperature)<=120),voltage_pass=bool(vmax<=200/math.sqrt(3)),graph_balance_residual_W=residual,periodic_energy_balance_J=balance,step_refinement_C=difference)
  rows.append(row);cases.append(row)
 nominal=next(r for r in cases if r['cooling_multiplier']==r['other_loss_multiplier']==1)
 designs.append(dict(design=identity,coil_region_copper_fill=fill,winding_stator_W_K=gw,housing_ambient_W_K=ga,copper_mass_kg=d['copper_mass_kg'],nominal=nominal,worst_continuous_C=max(r['continuous80_max_C'] for r in cases),all9_uncertainty_combinations_pass=all(r['temperature_pass'] and r['voltage_pass'] for r in cases)))
eligible=[d for d in designs if d['all9_uncertainty_combinations_pass']];selected=min(eligible,key=lambda d:(d['copper_mass_kg'],d['housing_ambient_W_K'],d['winding_stator_W_K'])) if eligible else None
checks=[]
if selected:
 d,R,C,edges,state,step=model(selected['coil_region_copper_fill'],selected['winding_stator_W_K'],selected['housing_ambient_W_K'])
 for cooling,scale in [(1.,1.),(.5,1.2)]:
  on,off=step(80,10,cooling,onloss*scale),step(0,50,cooling,offloss*scale);cycle=off@on;fixed=np.linalg.solve(np.eye(4)-cycle[:4,:4],cycle[:4,4]);theta=fixed.copy()
  for duration,current,other in [(10,80,onloss*scale),(50,0,offloss*scale)]:
   def rhs(t,x):
    q=other.copy();q[0]+=1.5*R*current**2*(1+alpha*(Tamb+x[0]-20))
    for i,j,g in edges:i,j=int(i),int(j);flow=g*(x[j]-x[i]);q[i]+=flow;q[j]-=flow
    q[3]-=selected['housing_ambient_W_K']*cooling*x[3];return q/C
   sol=solve_ivp(rhs,(0,duration),theta,method='Radau',rtol=1e-10,atol=1e-10);assert sol.success;theta=sol.y[:,-1]
  error=float(abs(theta-fixed).max());assert error<1e-6;checks.append(dict(cooling=cooling,scale=scale,independent_Radau_periodic_closure_C=error))
with (out/'all_thermal_scenarios.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
result=dict(status='CONDITIONAL_ROBUST_COOLING_GRID_COMPLETE',utc=utc(),designs=designs,selected=selected,independent_checks=checks,
 tested_designs=len(designs),scenarios_per_design=9,total_scenarios=len(rows),note='Original27=three copper designs times9uncertainty conditions; here18designs times9=162conditions; all uncertainty combinations retained',
 baseline_old_fill06_worst_C=152.5533958,copper_and_cooling_resource_costs_disclosed=True,
 real_cooling_identification=False,actual_motor_rating_complete=False,magnet_temperature_loss_curves_known=False,
 source_field_receipt_sha256=sha(OLD/'em/verified_joint_refinement_receipt.json'),protocol_sha256=sha(ROOT/'config/v6_protocol.json'))
write(ROOT/'reports/robust_thermal_design.json',result);print('ROBUST_THERMAL_COMPLETE '+json.dumps(selected,ensure_ascii=True),flush=True)
