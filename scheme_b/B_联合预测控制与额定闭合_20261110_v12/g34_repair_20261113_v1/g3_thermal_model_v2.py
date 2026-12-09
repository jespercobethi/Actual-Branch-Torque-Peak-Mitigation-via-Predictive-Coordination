"""Phase-resolved conditional AH thermal model; no real-machine rating assertion."""
from g34_common import *
import math, csv
import numpy as np
from scipy.sparse import lil_matrix, diags, block_diag, csc_matrix
from scipy.sparse.linalg import splu, spsolve
from scipy.optimize import brentq

OUT=R34/'g3_thermal_v1.json'
MODEL=read(G2/'G2_N38AH_verified_model.json')
GEOM=MODEL['geometric_export']; DEF=MODEL['definition']
ALPHA=.00393; TA=40.; LIMIT=120.; W=.0066; H=.012; K=.4
R20=GEOM['Rs_phase_20C_ohm']; FRACTION=.36/.71
STUDY=read(P2/'transient_study_agent_v4_tight.json')
PROTOCOL=dict(utc=utc(),before_outcomes=True,design_id=MODEL['design_id'],phase_peak_A=80.,rpm=200.,bus_V=200.,
    ambient_C=TA,conditional_design_temperature_limit_C=LIMIT,temperature_limit_is_assumed_not_real_insulation_rating=True,
    k_composite_W_mK=K,active_contact_W_m2K=480.,end_contact_W_m2K=30.,housing_ambient_W_K=24.,
    contact_basis='Retained named design interfaces: active liner0.25mm/0.12WmK; end-contact30W/m2K; no measured cooling identification',
    external_edges_W_K=[[0,1,4.],[0,2,35.],[1,2,3.]],
    cooling_multipliers=[.5,1.,2.],noncu_multipliers=[.8,1.,1.2],spacing_m=[.0006,.0003,.00015],
    phase_resolved=True,coil_sides_per_phase=24,active_depth_m=.18,equivalent_end_depth_m=.175,
    copper_R_law='Local cell R20*(1+alpha_R*(Tcell-20)); end turns included',
    thermal_capacity_assumptions=dict(copper_J_kgK=385.,resin_J_kgK=1100.,resin_density_kg_m3=1200.,steel_J_kgK=460.,PM_J_kgK=460.,housing_J_K=12000.),
    loss_driver='Linear interpolation of native20/120C iron/PM losses against common rotor/PM temperature; steel BH fixed as in G2',
    loss_domain='Rotating200rpm/Id0/Iq80; ideal constant-current standstill has zero iron/PM eddy and zero mechanical loss',
    conservative_source='Maximum sampled per-object loss over two rated native cycles, multiplied by1.05 named numerical padding; no interpolation outside20..120C',
    named_duty_cycles=[dict(name='rotate6_rest54',on_s=6,off_s=54),dict(name='hold6_rest54',on_s=6,off_s=54)],
    duty_is_a_design_assumption_not_measured_task=True,hot_start_uniform_C=100.,
    temporal_step_s=[2.,1.,.5],max_cycles=500,periodic_tolerance_C=.01,mesh_or_step_change_C_max=1.,independent_rise_relative_max=.1,
    actual_thermal_measurements_available=False,G3_real_thermal_rating_pass=False,G4_pass=False)

def native_sources():
    values=[]; peaks=[]
    for temperature in [20,120]:
        name=next(row['rated_name'] for row in STUDY['temperature_studies'] if row['T_C']==temperature)
        row=next(row for row in STUDY['points'] if row['name']==name)
        with Path(row['waveform_csv']).open(encoding='utf-8-sig',newline='') as stream:
            records=list(csv.DictReader(stream))
        selected=[v for v in records if float(v['time_s'])>=row['stop_s']-.1-1e-9]
        t=np.array([float(v['time_s']) for v in selected]); columns={key:np.array([float(v[key]) for v in selected]) for key in ['CoreLoss(Stator)','CoreLoss(RotorSteel)','SolidLoss']}
        mean=[float(np.trapezoid(columns[key],t)/(t[-1]-t[0])) for key in columns]
        values.append(dict(T_C=temperature,stator_W=mean[0],rotor_PM_W=mean[1]+mean[2],mechanical_W=10.,
                           source=row['waveform_csv'],sha256=sha(row['waveform_csv'])))
        peaks.append([float(columns['CoreLoss(Stator)'].max()),float((columns['CoreLoss(RotorSteel)']+columns['SolidLoss']).max()),10.])
    return values,1.05*np.max(peaks,axis=0)

def pack(spacing,length,contact):
    nx,ny=math.ceil(W/spacing),math.ceil(H/spacing);dx,dy=W/nx,H/ny;n=nx*ny
    matrix=lil_matrix((n,n)); boundary=np.zeros(n); mult=24.
    gx=K*length*dy/dx*mult; gy=K*length*dx/dy*mult
    bx=length*dy/(dx/(2*K)+1/contact)*mult; by=length*dx/(dy/(2*K)+1/contact)*mult
    for i in range(nx):
        for j in range(ny):
            a=i*ny+j
            for ii,jj,conductance in [(i+1,j,gx),(i,j+1,gy)]:
                if ii<nx and jj<ny:
                    b=ii*ny+jj;matrix[a,a]+=conductance;matrix[b,b]+=conductance;matrix[a,b]-=conductance;matrix[b,a]-=conductance
            boundary[a]=(bx if i==0 else 0)+(bx if i==nx-1 else 0)+(by if j==0 else 0)+(by if j==ny-1 else 0)
            matrix[a,a]+=boundary[a]
    capacity=np.full(n,dx*dy*length*mult*(.5*8960*385+.5*1200*1100))
    return matrix.tocsc(),boundary,capacity,nx,ny

class Network:
    def __init__(self,spacing,cooling):
        self.cooling=cooling;self.packs=[];self.slices=[];offset=0
        for phase in range(3):
            for length,contact in [(.18,480.),(.175,30.)]:
                p=pack(spacing,length,contact);self.packs.append(p);self.slices.append(slice(offset,offset+len(p[1])));offset+=len(p[1])
        self.n=offset;self.N=offset+3
        matrix=block_diag([p[0] for p in self.packs]+[csc_matrix((3,3))],format='lil')
        bd=np.concatenate([p[1] for p in self.packs])
        matrix[:offset,offset]=-bd[:,None];matrix[offset,:offset]=-bd[None,:];matrix[offset,offset]=bd.sum()
        for i,j,g in PROTOCOL['external_edges_W_K']:
            matrix[offset+i,offset+i]+=g;matrix[offset+j,offset+j]+=g;matrix[offset+i,offset+j]-=g;matrix[offset+j,offset+i]-=g
        matrix[-1,-1]+=24*cooling
        self.K=matrix.tocsc();self.C=np.r_[*[p[2] for p in self.packs],GEOM['stator_steel_mass_kg']*460,
                    GEOM['rotor_steel_mass_kg']*460+GEOM['magnet_mass_kg']*460,12000.]
    def copper(self,rms):
        out=np.zeros(self.N)
        for phase in range(3):
            for end,fraction in [(0,FRACTION),(1,1-FRACTION)]:
                sl=self.slices[2*phase+end];out[sl]=R20*rms[phase]**2*fraction/(sl.stop-sl.start)
        return out
    def steady(self,rms,mode,scale,upper=False):
        p20=self.copper(rms);matrix=self.K-diags(ALPHA*p20);source=p20*(1+ALPHA*(TA-20))
        if mode=='rotate':
            if upper:
                source[-3:]+=UPPER*scale
            else:
                start=np.array([SOURCES[0][k] for k in ['stator_W','rotor_PM_W','mechanical_W']]);end=np.array([SOURCES[1][k] for k in ['stator_W','rotor_PM_W','mechanical_W']]);slope=(end-start)/100*scale
                source[-3:]+=(start+(TA-20)*(end-start)/100)*scale
                update=lil_matrix((self.N,self.N));update[-3:,-2]=slope[:,None];matrix=matrix-update.tocsc()
        theta=spsolve(matrix,source);assert np.isfinite(theta).all() and theta.min()>-1e-7
        residual=float(np.max(np.abs(matrix@theta-source)))
        assert residual<1e-6
        source_heat=source+ALPHA*p20*theta
        if mode=='rotate' and not upper: source_heat[-3:]+=slope*theta[-2]
        balance=float(abs(source_heat.sum()-24*self.cooling*(theta[-1])))
        assert balance<1e-5
        temperatures=TA+theta
        phase_max=[float(temperatures[slice(self.slices[2*p].start,self.slices[2*p+1].stop)].max()) for p in range(3)]
        means=[float(temperatures[s].mean()) for s in self.slices]
        return dict(winding_hotspot_C=max(phase_max),phase_hotspots_C=phase_max,pack_means_C=means,
                    external_nodes_C=temperatures[-3:].tolist(),global_max_C=float(temperatures.max()),power_residual_W=residual,
                    global_power_balance_W=balance,within_material_T_domain=bool(temperatures.max()<=120),below_assumed_limit=bool(temperatures.max()<=LIMIT),
                    actual_total_copper_W=float(np.dot(p20,1+ALPHA*(temperatures-20)))),theta

def modes(a,contact,count):
    beta=contact*a/K
    z=np.array([brentq(lambda q:q*np.tan(q)-beta,j*np.pi+1e-10,j*np.pi+np.pi/2-1e-10,xtol=1e-14) for j in range(count)])
    mu=z/a;integral=2*np.sin(z)/mu;norm=a+np.sin(2*z)/(2*mu)
    return mu,integral**2/(2*a*norm),integral/norm

def analytic(rms,mode,cooling,scale,count):
    packs=[]
    for phase in range(3):
        for length,contact,fraction in [(.18,480.,FRACTION),(.175,30.,1-FRACTION)]:
            mx,wx,cx=modes(W/2,contact,count);my,wy,cy=modes(H/2,contact,count)
            power=R20*rms[phase]**2*fraction;q=power/(24*W*H*length)
            denominator=K*(mx[:,None]**2+my[None,:]**2)-ALPHA*q;assert denominator.min()>0
            sm=float(np.sum(wx[:,None]*wy[None,:]/denominator));sc=float(np.sum(cx[:,None]*cy[None,:]/denominator))
            packs.append(dict(q=q,power=power,sm=sm,sc=sc,mult=1+ALPHA*q*sm))
    gain=ALPHA*sum(p['power']*p['mult'] for p in packs);constant=(1+ALPHA*(TA-20))*sum(p['power']*p['mult'] for p in packs)
    matrix=np.array([[39.,-4.,-35.],[-4.,7.,-3.],[-35.,-3.,38+24*cooling]])
    matrix[0,0]-=gain;source=np.array([constant,0.,0.])
    if mode=='rotate':
        start=np.array([SOURCES[0][k] for k in ['stator_W','rotor_PM_W','mechanical_W']]);end=np.array([SOURCES[1][k] for k in ['stator_W','rotor_PM_W','mechanical_W']]);slope=(end-start)/100*scale
        matrix[:,1]-=slope;source+=(start+(TA-20)*(end-start)/100)*scale
    external=np.linalg.solve(matrix,source)
    mean=[];centers=[]
    for p in packs:
        factor=p['q']*(1+ALPHA*(TA-20)+ALPHA*external[0]);mean.append(TA+external[0]+factor*p['sm']);centers.append(TA+external[0]+factor*p['sc'])
    return dict(phase_hotspots_C=[max(centers[2*p:2*p+2]) for p in range(3)],pack_means_C=mean,external_nodes_C=(TA+external).tolist(),hotspot_C=max(centers))

def run():
    global SOURCES,UPPER,COOLING
    assert guard() and not OUT.exists()
    write(D34/'g3_thermal_protocol_v1.json',PROTOCOL)
    SOURCES,UPPER=native_sources()
    rows=[];refinements=[];crosschecks=[]
    static=read(G2/'electrical_unit_contract.json')
    rms_cases={'rotate':np.full(3,80/math.sqrt(2)),'hold':np.array([80.,40.,40.])}
    for COOLING in PROTOCOL['cooling_multipliers']:
        for spacing in PROTOCOL['spacing_m']:
            network=Network(spacing,COOLING)
            for mode,rms in rms_cases.items():
                for scale in PROTOCOL['noncu_multipliers']:
                    steady,_=network.steady(rms,mode,scale)
                    upper,_=network.steady(rms,mode,scale,upper=True)
                    row=dict(spacing_m=spacing,nodes=network.N,cooling=COOLING,noncu_multiplier=scale,mode=mode,rms_phase_A=rms.tolist(),steady=steady,source_envelope_upper=upper)
                    rows.append(row)
                event('g3','STEADY_GRID_MODE_COMPLETE',spacing=spacing,cooling=COOLING,mode=mode,hotspot_C=rows[-1]['steady']['winding_hotspot_C'])
                write(R34/'g3_thermal_v1_partial.json',dict(status='RUNNING',rows=rows,G3_real_thermal_rating_pass=False))
    for cooling in PROTOCOL['cooling_multipliers']:
        for mode,rms in rms_cases.items():
            for scale in PROTOCOL['noncu_multipliers']:
                subset=[r for r in rows if r['cooling']==cooling and r['mode']==mode and r['noncu_multiplier']==scale]
                a,b=subset[-2:];delta=max(abs(a['steady']['winding_hotspot_C']-b['steady']['winding_hotspot_C']),abs(a['source_envelope_upper']['global_max_C']-b['source_envelope_upper']['global_max_C']))
                refinements.append(dict(cooling=cooling,mode=mode,scale=scale,delta_C=delta,passed=delta<=1))
                independent=[analytic(rms,mode,cooling,scale,n) for n in [40,80]]
                fvm=b['steady'];ana=independent[-1]
                rel=max(abs(fvm['winding_hotspot_C']-ana['hotspot_C'])/(ana['hotspot_C']-TA),max(abs(np.array(fvm['pack_means_C'])-ana['pack_means_C'])/np.maximum(np.array(ana['pack_means_C'])-TA,1e-9)))
                refinement=abs(independent[-1]['hotspot_C']-independent[-2]['hotspot_C'])
                crosschecks.append(dict(cooling=cooling,mode=mode,scale=scale,maximum_rise_relative_difference=float(rel),spectral_refinement_C=refinement,passed=bool(rel<=.1 and refinement<=1),analytic=ana))
    report=dict(utc=utc(),status='COMPLETE_PHASE_RESOLVED_CONDITIONAL_AH_STEADY',rows=rows,refinements=refinements,independent_checks=crosschecks,
                all_numerical_checks_pass=all(r['passed'] for r in refinements+crosschecks),
                rotating80_all_cases_below_assumed_limit=all(r['source_envelope_upper']['below_assumed_limit'] for r in rows if r['mode']=='rotate'),
                holding80_all_cases_below_assumed_limit=all(r['source_envelope_upper']['below_assumed_limit'] for r in rows if r['mode']=='hold'),
                native_loss_sources=SOURCES,noncu_sampled_source_envelope_W=UPPER.tolist(),protocol_sha256=sha(D34/'g3_thermal_protocol_v1.json'),
                source_model_sha256=sha(G2/'G2_N38AH_verified_model.json'),G1_G2_unchanged=guard(),G3_real_thermal_rating_pass=False,G4_pass=False)
    write(OUT,report)
    assert report['all_numerical_checks_pass']
    event('g3','STEADY_AND_INDEPENDENT_ANALYTIC_COMPLETE',output=str(OUT),rotating80_pass=report['rotating80_all_cases_below_assumed_limit'],holding80_pass=report['holding80_all_cases_below_assumed_limit'])

if __name__=='__main__': raise SystemExit('Library only; use the versioned G3 experiment entry')
