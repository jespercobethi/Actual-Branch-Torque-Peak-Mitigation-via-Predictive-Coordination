"""Grouped winding geometry, explicit field/hypothetical losses, independent LPTN checks."""
from pathlib import Path
import json,csv,math,hashlib,argparse,sys
import numpy as np
from scipy.linalg import expm
from scipy.integrate import solve_ivp
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
sys.path.insert(0,str(OLD/'em'));from motor_geometry import build_geometry,derive
parser=argparse.ArgumentParser();parser.add_argument('--source',choices=['field_joint_refined'],required=True);args=parser.parse_args()
out=ROOT/'thermal'/f'fill_optimization_{args.source}';out.mkdir(exist_ok=False)
base=json.loads((OLD/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'));thermal=json.loads((OLD/'config/conditional_thermal_library_v2.json').read_text(encoding='utf-8'))
Tamb=thermal['ambient_C'];alpha=thermal['alpha_R_per_K'];limit=thermal['conditional_winding_limit_C'];edges=thermal['conductance_edges_W_K'];ga0=np.array(thermal['ambient_conductance_W_K'],dtype=float)
source_meta={};voltage_feasible=None;loss_converged=False;voltage_wave=None;voltage_last=None
if args.source=='historical':
    on_other=np.array(thermal['other_losses_W'],dtype=float);off_other=on_other.copy();source_meta=dict(kind='ORIGINAL_NAMED_NON_COPPER_LOSS_ASSUMPTIONS',field_extracted=False)
else:
    rel='em/verified_loaded_partial_v6.json' if args.source=='field_coarse' else 'em/verified_joint_refinement_receipt.json'
    source_bytes=(ROOT/rel).read_bytes();receipt=json.loads(source_bytes.decode('utf-8'))
    (out/'field_loss_input_snapshot.json').write_bytes(source_bytes)
    if args.source=='field_joint_refined':assert receipt['status']=='VERIFIED_CURRENT_CONDITIONAL_ROTATING_FIELD_STUDY_COMPLETE'
    points={p['name']:p for p in receipt['points']};loaded=points['B6_Q80_TimeCoarse' if args.source=='field_coarse' else 'B8_Q80_dt0125_MeshFine'];no=points['B4_NoLoad']
    assert loaded['verified_actual_load'] and max(loaded['actual_current_reference_max_difference_A'].values())<1e-5
    assert abs(loaded['mean_iq_A']-80)<.001 and loaded['periodicity_check']['passed']
    def split_losses(p):
        assert 'CoreLoss_last_cycle_W' in p and 'SolidLoss_last_cycle_W' in p,'Required real field losses are unavailable; no invented replacement'
        objects=p['object_loss_average_W'];stator=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'Stator' in k);rotor=sum(v for k,v in objects.items() if 'CoreLoss' in k and 'RotorSteel' in k)
        if stator+rotor>0:
            assert abs(stator+rotor-p['CoreLoss_last_cycle_W'])<=max(.01,.01*abs(p['CoreLoss_last_cycle_W']))
            allocation='FIELD_PER_OBJECT_REPORTS'
        else:
            stator=.9*p['CoreLoss_last_cycle_W'];rotor=.1*p['CoreLoss_last_cycle_W'];allocation='NAMED90_10_ASSUMPTION_NOT_FIELD_ALLOCATION'
        return np.array([0,stator,rotor+p['SolidLoss_last_cycle_W'],10.]),allocation
    on_other,on_alloc=split_losses(loaded);off_other,off_alloc=split_losses(no)
    voltage_feasible=loaded.get('assumed_200V_bus_voltage_feasible')
    if args.source=='field_joint_refined':loss_converged=receipt['time_torque_relative_change']<=.02 and receipt['mesh_torque_relative_change']<=.02 and all(v['time']<=.05 and v['mesh']<=.05 for v in receipt['loss_relative_changes'].values())
    wave=list(csv.DictReader((ROOT/f"em/{loaded['name']}_verified_waveforms.csv").open(encoding='utf-8')))
    voltage_wave={key:np.array([float(row[key]) for row in wave]) for key in wave[0]};voltage_last=voltage_wave['time_s']>=loaded['stop_s']-.1-1e-9
    source_meta=dict(kind='ACTUAL_CONDITIONAL_MAXWELL_ROTATING_FIELD_POSTPROCESSED_LOSSES',field_extracted=True,
        receipt_sha256=hashlib.sha256(source_bytes).hexdigest(),immutable_input_snapshot='field_loss_input_snapshot.json',loaded_point=loaded['name'],off_point=no['name'],coarse_source_not_converged=args.source=='field_coarse',
        on_allocation=on_alloc,off_allocation=off_alloc,mechanical_housing_loss_W=10,mechanical_loss_evidence='NAMED_ASSUMPTION_NOT_FIELD',
        copper_loss_source='Geometry-derived total phase resistance including end turns, withRs(T); FE active copper independently checked',
        all_material_temperature_curves_verified=False)
plan=dict(status='PREDECLARED_BEFORE_THERMAL_OPTIMIZATION',source=source_meta,ambient_C=Tamb,conditional_limit_C=limit,limit_is_material_rating=False,
    coil_region_copper_fractions=[.4,.5,.6],gross_slot_area_mm2=216,two_coil_region_area_mm2=158.4,
    cooling_multipliers=[.5,1.,2.],non_copper_loss_multipliers=[.8,1.,1.2],unchanged_conductance_network=True,
    duty=dict(period_s=60,on_s=10,phase_peak_on_A=80,phase_peak_off_A=0,rotor_speed_rpm=200 if args.source=='field_joint_refined' else 'not modeled',off_loss_source='No-load200rpm field point; constant-speed numerical bench, not identified wind-pitch duty'),
    loss_limit_extrapolation='Continuous-current envelope capped at mapped80A. Non-copper losses held at80A snapshot for this conditional sensitivity; not a demonstrated physical upper bound at intermediate currents',
    independent_checks=['separate graph-RHS Radau','exact affine step refinement','periodic fixed point','energy balance','eigenvalue stability'],
    real_thermal_rating_or_experiment_complete=False)
(out/'protocol.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
all_rows=[];checks=[];designs=[];temperature=[]
for fill in plan['coil_region_copper_fractions']:
    cfg=json.loads(json.dumps(base));cfg['winding']['fill_factor_assumed']=fill;cfg['design_id']=f"B4_COND_COILFILL{round(fill*100)}"
    d=derive(cfg,build_geometry(cfg));R20=d['Rs_phase_20C_ohm'];C=np.array([d['copper_mass_kg']*385,d['stator_steel_mass_kg']*460,d['rotor_steel_mass_kg']*460+d['magnet_mass_kg']*450,12000.])
    Ginternal=np.zeros((4,4))
    for i,j,g in edges:
        i,j=int(i),int(j);Ginternal[i,i]+=g;Ginternal[j,j]+=g;Ginternal[i,j]-=g;Ginternal[j,i]-=g
    def data(current,cooling,other):
        ga=ga0*cooling;G=Ginternal+np.diag(ga);K=np.zeros((4,4));K[0,0]=1.5*R20*current**2*alpha
        P=other.copy();P[0]+=1.5*R20*current**2*(1+alpha*(Tamb-20));A=(-G+K)/C[:,None]
        return A,P/C,K,P,ga
    def transition(current,h,cooling,other):
        A,f,K,P,ga=data(current,cooling,other);M=np.zeros((7,7));M[:4,:4]=A;M[:4,4]=f;M[5,:4]=K.sum(axis=0);M[5,4]=P.sum();M[6,:4]=ga;return expm(M*h)
    def continuous(current,cooling,other):
        A,f,*_=data(current,cooling,other);stable=np.linalg.eigvals(A).real.max()<0
        return (Tamb+np.linalg.solve(-A,f)) if stable else np.full(4,np.inf),stable
    design=dict(d,coil_region_copper_fraction=fill,gross_slot_copper_fraction=158.4*fill/216,wire_area_mm2=d['wire_area_m2']*1e6,current_density_at80A_A_mm2=80/(d['wire_area_m2']*1e6),capacitances_J_K=C.tolist())
    designs.append(design)
    for cooling in plan['cooling_multipliers']:
        for scale in plan['non_copper_loss_multipliers']:
            po=on_other*scale;pf=off_other*scale;on=transition(80,10,cooling,po);off=transition(0,50,cooling,pf);cycle=off@on
            rho=float(max(abs(np.linalg.eigvals(cycle[:4,:4]))));assert rho<1
            fixed=np.linalg.solve(np.eye(4)-cycle[:4,:4],cycle[:4,4]);end=cycle@np.r_[fixed,1,0,0]
            closure=float(abs(end[:4]-fixed).max());balance=float(abs(C@(end[:4]-fixed)-end[5]+end[6]));assert closure<1e-8 and balance<1e-5
            paths={}
            for h in [1.,.5]:
                maps={True:transition(80,h,cooling,po),False:transition(0,h,cooling,pf)};z=np.r_[fixed,1,0,0];path=[np.r_[0,z[:4]+Tamb]]
                for k in range(round(60/h)):
                    z=maps[k*h<10]@z;path.append(np.r_[(k+1)*h,z[:4]+Tamb])
                paths[h]=np.asarray(path)
            stepdiff=float(abs(paths[1.][:,1:]-paths[.5][::2,1:]).max());assert stepdiff<1e-7
            Tcont,stable=continuous(80,cooling,po);Tcmax=float(max(Tcont));lo,hi=0.,80.
            if Tcmax<=limit:current_limit=80.;censored=True
            else:
                for _ in range(50):
                    mid=(lo+hi)/2;tt,ok=continuous(mid,cooling,po)
                    if ok and max(tt)<=limit:lo=mid
                    else:hi=mid
                current_limit=lo;censored=False
            row=dict(design_id=d['design_id'],coil_region_fill=fill,gross_slot_fill=design['gross_slot_copper_fraction'],cooling_multiplier=cooling,non_copper_loss_multiplier=scale,
                copper_mass_kg=d['copper_mass_kg'],phase_R20_ohm=R20,continuous80_stable=bool(stable),continuous80_max_C=Tcmax,continuous80_assumed_limit_pass=bool(Tcmax<=limit),
                periodic_max_C=float(paths[.5][:,1:].max()),periodic_assumed_limit_pass=bool(paths[.5][:,1:].max()<=limit),conditional_current_limit_phase_peak_A=current_limit,
                conditional_current_limit_phase_RMS_A=current_limit/math.sqrt(2),limit_right_censored_at80A=censored,periodic_closure_C=closure,energy_balance_residual_J=balance,step_refinement_max_C=stepdiff)
            if voltage_wave is not None:
                hot_R=R20*(1+alpha*(Tcont[0]-20));v=np.array([voltage_wave[f'InducedVoltage(Phase{ph})']+hot_R*voltage_wave[f'InputCurrent(Phase{ph})'] for ph in 'ABC'])
                va=2/3*(v[0]-.5*v[1]-.5*v[2]);vb=(v[1]-v[2])/math.sqrt(3);vmax=float(np.hypot(va[voltage_last],vb[voltage_last]).max())
                row.update(continuous80_hot_phase_resistance_ohm=float(hot_R),continuous80_hot_voltage_vector_peak_V=vmax,continuous80_hot_voltage_assumed_200V_bus_pass=bool(vmax<=200/math.sqrt(3)),
                    nominal_electrothermal80_subgate_pass=bool(Tcmax<=limit and vmax<=200/math.sqrt(3) and loss_converged))
            all_rows.append(row)
            if cooling==scale==1:
                theta=fixed.copy()
                for duration,current,other in [(10,80,po),(50,0,pf)]:
                    def rhs(t,x):
                        powers=other.copy();powers[0]+=1.5*R20*current**2*(1+alpha*(Tamb+x[0]-20))
                        for i,j,g in edges:
                            i,j=int(i),int(j);flow=g*(x[j]-x[i]);powers[i]+=flow;powers[j]-=flow
                        powers-=ga0*cooling*x;return powers/C
                    sol=solve_ivp(rhs,(0,duration),theta,method='Radau',rtol=1e-10,atol=1e-10);assert sol.success;theta=sol.y[:,-1]
                diff=float(abs(theta-fixed).max());assert diff<1e-6
                checks.append(dict(design_id=d['design_id'],independent_Radau_max_C=diff,periodic_closure_C=closure,energy_balance_residual_J=balance,step_refinement_max_C=stepdiff))
                for v in paths[.5]:temperature.append(dict(design_id=d['design_id'],time_s=v[0],winding_C=v[1],stator_C=v[2],rotor_magnet_C=v[3],housing_C=v[4]))
    (out/(d['design_id']+'_grouped_geometry.json')).write_text(json.dumps(design,indent=2),encoding='utf-8')
def write(name,rows):
    with (out/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write('conditional_thermal_envelopes.csv',all_rows);write('periodic_temperature.csv',temperature)
main=[r for r in all_rows if r['cooling_multiplier']==r['non_copper_loss_multiplier']==1]
eligible=[r for r in main if r['continuous80_assumed_limit_pass'] and r['periodic_assumed_limit_pass']]
selected=min(eligible,key=lambda r:r['copper_mass_kg']) if eligible else None
report=dict(status='CONDITIONAL_GROUPED_WINDING_THERMAL_NUMERICS_COMPLETE',source=source_meta,scenario_count=len(all_rows),checks=checks,main_comparison=main,
    selected_minimum_copper_within_tested_candidates=selected,selection_scope='Among three explicitly tested coil-region fractions, same geometry envelope, cooling and loss source. Not a global or manufacturing optimum.',
    outer_geometry_unchanged=True,rotor_inertia_unchanged=True,copper_mass_cost_disclosed=True,Rs_temperature_feedback=True,periodic_fixed_point=True,
    field_operating_point_voltage_feasible=voltage_feasible,field_time_mesh_loss_targets_met=loss_converged,
    material_temperature_curves_verified=False,cooling_or_duty_measured=False,actual_motor_rating_pass=False,experimental_thermal_validation_complete=False,
    original_G1_motor_parameters_replaced=False,conditional_temperature_limit_C=limit,real_temperature_limit_source_available=False)
(out/'thermal_optimization_receipt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True,indent=2))
