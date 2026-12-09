"""Independent distributed coil conduction model with explicit design assumptions.

Steady copper-temperature feedback and a hot-resistance periodic upper solution.
This verifies a named numerical design, not an identified cooling system.
"""
from pathlib import Path
import sys,copy,math,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
sys.path.insert(0,str(PREV/'em'));from motor_geometry import derive,build_geometry
from scipy.sparse import lil_matrix,diags,block_diag,csc_matrix
from scipy.sparse.linalg import spsolve
base=read(PREV/'config/conditional_motor_library_v2.json');cfg=copy.deepcopy(base);cfg['winding']['fill_factor_assumed']=.5;cfg['design_id']+='__F50_COOL27_24';d=derive(cfg,build_geometry(cfg))
assert read(ROOT/'config/selected_rating_basis_20261111.json')['user_selected']
spec=dict(utc=utc(),status='FROZEN_BEFORE_SPATIAL_OUTCOMES',basis='80A phasepeak,200rpm,200VDC',ambient_C=40,conditional_maximum_C=120,internal_LPTN_target_C=115,fill=.5,
 thermal_conductivity_composite_W_mK=.4,coil_width_m=.0066,coil_height_m=.012,active_extrusion_m=.18,equivalent_end_extrusion_m=.175,
 active_surface_h_W_m2K=480,end_surface_h_W_m2K=30,
 active_surface_basis='Specified liner/interface resistance1/480m2K/W, numerically equivalent to0.25mm/0.12WmK; named design requirement, no actual material calibration',
 end_surface_basis='Specified potting/end-contact conductance, not measured air convection',
 spatial_model='Cell-centered2D conduction for72 identical active packs plus72 equivalent end packs, Robin contact to one stator node; stator/rotor/housing network retained',
 external_edges_W_K=[[0,1,4],[0,2,35],[1,2,3]],ambient_housing_W_K=24,cooling_multipliers=[.5,1.,2.],noncu_loss_multipliers=[.8,1.,1.2],mesh_target_spacing_m=[.0006,.0003,.00015],
 alpha_R_per_K=.00393,losses='Fine rotating native200rpm/80A source; geometry-derived copper resistance atfill0.5, nativefill0.4 copper equality retained separately',
 verification=dict(refinement_max_C=1,independent_mean_rise_relative_max=.1,finite_volume_power_balance_max_W=1e-6,comparison_temperature_C=120,periodic_frequency_Hz=20),
 periodic_bound='Freeze copper resistance at120C, solve mean+20Hz sinusoidal source in each pack; three balanced phases cancel external AC. If every spatial maximum+amplitude<120C, positive-system first-exit comparison bounds the real temperature-dependent resistive source from40C, including any on/off envelope of that sinusoid.',
 physics_limit='Temperature-independent iron/PM material field, equivalent uniform coil packs and prescribed interfaces; no demagnetization-temperature validation or measured thermal acceptance',
 physical_cooling_and_temperature_limits_measured=False)
write(ROOT/'config/spatial_thermal_protocol.json',spec);write(ROOT/'config/rating_motor_F50.json',cfg)
field=read(OLD/'em/verified_joint_refinement_receipt.json');p=next(v for v in field['points'] if v['name']=='B8_Q80_dt0125_MeshFine');obj=p['object_loss_average_W'];other=np.array([sum(v for k,v in obj.items() if 'CoreLoss' in k and 'Stator' in k),sum(v for k,v in obj.items() if 'CoreLoss' in k and 'RotorSteel' in k)+p['SolidLoss_last_cycle_W'],10.])
R20=d['Rs_phase_20C_ohm'];alpha=spec['alpha_R_per_K'];Pc20=1.5*80**2*R20;on_fraction=.36/(.36+.35);rows=[];meshrows=[];k=.4;w=.0066;h=.012

def pack(spacing,length,contact,power20):
 nx=math.ceil(w/spacing);ny=math.ceil(h/spacing);dx=w/nx;dy=h/ny;n=nx*ny;L=lil_matrix((n,n));boundary=np.zeros(n)
 multiplicity=72.;gx=k*length*dy/dx*multiplicity;gy=k*length*dx/dy*multiplicity
 bx=length*dy/(dx/(2*k)+1/contact)*multiplicity;by=length*dx/(dy/(2*k)+1/contact)*multiplicity
 for i in range(nx):
  for j in range(ny):
   a=i*ny+j
   for ii,jj,g in [(i+1,j,gx),(i,j+1,gy)]:
    if ii<nx and jj<ny:b=ii*ny+jj;L[a,a]+=g;L[b,b]+=g;L[a,b]-=g;L[b,a]-=g
   boundary[a]=(bx if i==0 else 0)+(bx if i==nx-1 else 0)+(by if j==0 else 0)+(by if j==ny-1 else 0);L[a,a]+=boundary[a]
 C=np.full(n,dx*dy*length*multiplicity*(.5*8960*385+.5*1200*1100));P20=np.full(n,power20/n)
 return L.tocsc(),boundary,C,P20,nx,ny

for spacing in spec['mesh_target_spacing_m']:
 a=pack(spacing,.18,480,Pc20*on_fraction);e=pack(spacing,.175,30,Pc20*(1-on_fraction));na,ne=len(a[1]),len(e[1]);n=na+ne;external=3;A=block_diag([a[0],e[0],csc_matrix((3,3))],format='lil');coupling=np.r_[a[1],e[1]];P20=np.r_[a[3],e[3],np.zeros(3)];C=np.r_[a[2],e[2],d['stator_steel_mass_kg']*460,d['rotor_steel_mass_kg']*460+d['magnet_mass_kg']*450,12000.]
 A[:n,n]=-coupling[:,None];A[n,:n]=-coupling[None,:];A[n,n]=coupling.sum()
 for i,j,g in spec['external_edges_W_K']:A[n+i,n+i]+=g;A[n+j,n+j]+=g;A[n+i,n+j]-=g;A[n+j,n+i]-=g
 baseA=A.tocsc();feedback=diags(alpha*P20);fixedR=1+alpha*(120-20);P_hot=P20*fixedR
 # Perfectly balanced phases: mean external heating constant, each pack's
 # local20Hz fluctuation has zero stator-boundary fluctuation by phase cancellation.
 omega=2*np.pi*20;osc=[]
 for packdata in [a,e]:
  K,bd,cp,p20,*_=packdata;z=spsolve(K+1j*omega*diags(cp),p20*fixedR);osc.append(np.abs(z))
 amplitude=np.r_[*osc,np.zeros(3)]
 for cooling in spec['cooling_multipliers']:
  K=baseA+diags(np.r_[np.zeros(n+2),24*cooling]);stableK=K-feedback
  for multiplier in spec['noncu_loss_multipliers']:
   source=P20*(1+alpha*(40-20));source[n:]+=other*multiplier;theta=spsolve(stableK,source);assert theta.min()>0
   residual=float(np.max(np.abs(stableK@theta-source)));assert residual<1e-6
   # Positive vector v with (K-Kcu)v>0 is a nonsingular M-matrix certificate.
   mmargin=float(np.min((stableK@theta)/theta));assert mmargin>0
   hot_source=P_hot.copy();hot_source[n:]+=other*multiplier;hot_theta=spsolve(K,hot_source);upper=40+hot_theta+amplitude
   # Mean FVM result compared with the retained4node model, no output fitting.
   G=np.array([[27,-27,0,0],[-27,27+4+35,-4,-35],[0,-4,4+3,-3],[0,-35,-3,35+3+24*cooling]],float);G[0,0]-=alpha*Pc20;q=np.r_[Pc20*(1+alpha*20),other*multiplier];oldtheta=np.linalg.solve(G,q)
   mean_winding=float(np.dot(theta[:n],P20[:n])/P20.sum());delta=abs(mean_winding-oldtheta[0])/max(oldtheta[0],1e-12)
   row=dict(mesh_spacing_m=spacing,nx=a[4],ny=a[5],distributed_cells=n,cooling=cooling,noncu_multiplier=multiplier,winding_mean_C=40+mean_winding,winding_hotspot_mean_C=float(40+theta[:n].max()),external_nodes_C=(40+theta[n:]).tolist(),hotR120_periodic_global_upper_C=float(upper.max()),maximum_ripple_amplitude_C=float(amplitude.max()),LPTN_winding_C=float(40+oldtheta[0]),independent_winding_mean_rise_relative_difference=float(delta),mean_model_below120=bool(theta.max()+40<120),periodic_upper_below120=bool(upper.max()<120),comparison_within10percent=bool(delta<=.1),power_residual_W=residual,M_matrix_positive_vector_margin_W_K=mmargin)
   rows.append(row)
  write(ROOT/'evidence/spatial_thermal_progress.json',dict(spacing_m=spacing,cooling=cooling,completed=len(rows),planned=27));print('SPATIAL_THERMAL '+str(spacing)+' cooling='+str(cooling)+' upper='+str(rows[-1]['hotR120_periodic_global_upper_C']),flush=True)
 meshrows.append(dict(spacing=spacing,n=n,active_cells=[a[4],a[5]],end_cells=[e[4],e[5]]))
import csv
with (ROOT/'reports/spatial_thermal_all_conditions.csv').open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
refinements=[]
for cooling in spec['cooling_multipliers']:
 for scale in spec['noncu_loss_multipliers']:
  match=[r for r in rows if r['cooling']==cooling and r['noncu_multiplier']==scale];u,v=match[-2:];refinements.append(dict(cooling=cooling,noncu_multiplier=scale,hotspot_delta_C=abs(v['winding_hotspot_mean_C']-u['winding_hotspot_mean_C']),upper_delta_C=abs(v['hotR120_periodic_global_upper_C']-u['hotR120_periodic_global_upper_C'])))
checks=dict(all_spatial_mean_below120=all(r['mean_model_below120'] for r in rows),all_periodic_upper_below120=all(r['periodic_upper_below120'] for r in rows),all_independent_mean_rise_within10percent=all(r['comparison_within10percent'] for r in rows),all_last_mesh_deltas_below1C=all(max(r['hotspot_delta_C'],r['upper_delta_C'])<=1 for r in refinements))
write(ROOT/'reports/spatial_thermal_rating_receipt.json',dict(status='COMPLETE_CONDITIONAL_SPATIAL_DESIGN_CHECK',utc=utc(),checks=checks,all_checks_pass=all(checks.values()),rows=rows,meshes=meshrows,refinements=refinements,source_losses_sha256=sha(OLD/'em/verified_joint_refinement_receipt.json'),protocol_sha256=sha(ROOT/'config/spatial_thermal_protocol.json'),design_sha256=sha(ROOT/'config/rating_motor_F50.json'),derived_geometry=d,real_thermal_experimental_acceptance=False,physical_material_temperature_or_cooling_identified=False))
print('SPATIAL_RATING_CHECKS '+json.dumps(checks),flush=True)
