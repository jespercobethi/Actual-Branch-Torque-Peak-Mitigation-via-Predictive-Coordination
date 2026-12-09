"""Separable Robin rectangle solution, independently assembled from continuum PDE.

No FVM output is fitted. Original4lump discrepancy remains a failed comparison;
the final distributed model is verified against a separate analytical method.
"""
from pathlib import Path
import sys,math,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from scipy.optimize import brentq
spec=read(ROOT/'config/spatial_thermal_protocol.json');result=read(ROOT/'reports/spatial_thermal_rating_receipt.json');d=result['derived_geometry'];alpha=spec['alpha_R_per_K'];w=spec['coil_width_m'];h=spec['coil_height_m'];k=spec['thermal_conductivity_composite_W_mK'];R=d['Rs_phase_20C_ohm'];Pc20=1.5*80**2*R;frac=.36/.71
write(ROOT/'config/analytic_thermal_validation_protocol.json',dict(utc=utc(),before_analytic_outcomes=True,spectral_even_modes_per_axis=[20,40,80],PDE='-k*laplacian(theta)=q20*(1+alpha*(20+theta)); k*normal_derivative(theta)+h_contact*(theta-theta_stator)=0',
 eigenvalues='mu*tan(mu*a)=h_contact/k; every even Robin branch separately bracketed',mean_modal_weight='(integralcos)^2/(domainlength*integralcosSquared)',
 coupling='Sum integrated active/end copper heat into external3node network, including local copper resistance feedback; solve external3x3system',
 output_comparison='FVM and analytic mean winding rise and center hotspot rise, on all9uncertainty cases; no fit toFVMtemperatures',rise_relative_limit=.1,mode_refinement_C_limit=1.,original4node_comparison_failure_retained=True,
 original_FVM_report_sha256=sha(ROOT/'reports/spatial_thermal_rating_receipt.json')))
field=read(OLD/'em/verified_joint_refinement_receipt.json');p=next(v for v in field['points'] if v['name']=='B8_Q80_dt0125_MeshFine');o=p['object_loss_average_W'];other=np.array([sum(v for key,v in o.items() if 'CoreLoss' in key and 'Stator' in key),sum(v for key,v in o.items() if 'CoreLoss' in key and 'RotorSteel' in key)+p['SolidLoss_last_cycle_W'],10.])

def modes(a,contact,n):
 beta=contact*a/k;z=np.array([brentq(lambda v:v*np.tan(v)-beta,j*np.pi+1e-10,j*np.pi+np.pi/2-1e-10,xtol=1e-14) for j in range(n)]);mu=z/a;I=2*np.sin(z)/mu;N=a+np.sin(2*z)/(2*mu);return mu,I*I/(2*a*N),I/N

rows=[]
for count in [20,40,80]:
 packs=[]
 for length,contact,power in [(.18,480,Pc20*frac),(.175,30,Pc20*(1-frac))]:
  mx,wx,cx=modes(w/2,contact,count);my,wy,cy=modes(h/2,contact,count);q20=power/(72*w*h*length);denom=k*(mx[:,None]**2+my[None,:]**2)-alpha*q20;assert denom.min()>0
  Smean=float(np.sum(wx[:,None]*wy[None,:]/denom));Scenter=float(np.sum(cx[:,None]*cy[None,:]/denom));mult=1+alpha*q20*Smean;packs.append(dict(q20=q20,P20=power,Smean=Smean,Scenter=Scenter,mult=mult))
 gain=alpha*sum(t['P20']*t['mult'] for t in packs);constant=(1+20*alpha)*sum(t['P20']*t['mult'] for t in packs)
 for cooling in spec['cooling_multipliers']:
  for scale in spec['noncu_loss_multipliers']:
   G=np.array([[39.,-4.,-35.],[-4.,7.,-3.],[-35.,-3.,38.+24*cooling]]);G[0,0]-=gain;Q=other*scale;Q[0]+=constant;external=np.linalg.solve(G,Q);assert external.min()>0
   means=[];centers=[]
   for t in packs:
    means.append(external[0]+t['q20']*(1+20*alpha+alpha*external[0])*t['Smean']);centers.append(external[0]+t['q20']*(1+20*alpha+alpha*external[0])*t['Scenter'])
   winding_mean=float((frac*means[0]+(1-frac)*means[1]));hotspot=float(max(centers));fvm=next(v for v in result['rows'] if v['mesh_spacing_m']==.00015 and v['cooling']==cooling and v['noncu_multiplier']==scale);relmean=abs(fvm['winding_mean_C']-40-winding_mean)/winding_mean;relhot=abs(fvm['winding_hotspot_mean_C']-40-hotspot)/hotspot
   rows.append(dict(even_modes_per_axis=count,cooling=cooling,noncu_multiplier=scale,analytic_winding_mean_C=40+winding_mean,analytic_hotspot_C=40+hotspot,external_C=(40+external).tolist(),FVM_winding_mean_C=fvm['winding_mean_C'],FVM_hotspot_C=fvm['winding_hotspot_mean_C'],mean_rise_relative_difference=float(relmean),hotspot_rise_relative_difference=float(relhot),mean_difference_C=float(abs(fvm['winding_mean_C']-40-winding_mean)),hotspot_difference_C=float(abs(fvm['winding_hotspot_mean_C']-40-hotspot))))
refine=[]
for cooling in spec['cooling_multipliers']:
 for scale in spec['noncu_loss_multipliers']:
  subset=[v for v in rows if v['cooling']==cooling and v['noncu_multiplier']==scale];a,b=subset[-2:];refine.append(dict(cooling=cooling,scale=scale,delta_mean_C=abs(a['analytic_winding_mean_C']-b['analytic_winding_mean_C']),delta_hotspot_C=abs(a['analytic_hotspot_C']-b['analytic_hotspot_C'])))
checks=dict(analytic_mean_rise_within10percent=all(v['mean_rise_relative_difference']<=.1 for v in rows if v['even_modes_per_axis']==80),analytic_hotspot_rise_within10percent=all(v['hotspot_rise_relative_difference']<=.1 for v in rows if v['even_modes_per_axis']==80),spectral_refinement_below1C=all(max(v['delta_mean_C'],v['delta_hotspot_C'])<=1 for v in refine),FVM_refinement_below1C=result['checks']['all_last_mesh_deltas_below1C'],FVM_hotR120_periodic_upper_below120=result['checks']['all_periodic_upper_below120'])
write(ROOT/'reports/thermal_independent_analytic_receipt.json',dict(status='INDEPENDENT_ANALYTIC_PDE_VALIDATION_COMPLETE',utc=utc(),checks=checks,all_checks_pass=all(checks.values()),results=rows,mode_refinements=refine,maximum_relative_mean_difference=max(v['mean_rise_relative_difference'] for v in rows if v['even_modes_per_axis']==80),maximum_relative_hotspot_difference=max(v['hotspot_rise_relative_difference'] for v in rows if v['even_modes_per_axis']==80),source_hashes={str(q):sha(q) for q in [ROOT/'config/spatial_thermal_protocol.json',ROOT/'config/analytic_thermal_validation_protocol.json',Path(__file__)]},scope='Same declared continuum thermal design independently solved by FVM and analytic Robin eigenfunctions. Does not identify actual conductivities/interfaces, insulation or magnet temperature limits.',original4lump_comparison_pass=False,original4lump_comparison_retained=str(ROOT/'reports/spatial_thermal_rating_receipt.json'),measured_thermal_rating_pass=False))
print('ANALYTIC_THERMAL_CHECKS '+json.dumps(checks),flush=True);print('maximummean_relative='+str(max(v['mean_rise_relative_difference'] for v in rows if v['even_modes_per_axis']==80)),flush=True)
