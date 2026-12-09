"""Conservative cold/hot duty envelopes with local R120 and independent time solution."""
from g34_common import *
import g3_thermal_model_v2 as engine
import numpy as np
from scipy.sparse import csc_matrix,diags
from scipy.sparse.linalg import spsolve
from scipy.linalg import eigh

OUT=R34/'g3_envelopes_v1.json'
PROTOCOL=dict(utc=utc(),before_outcomes=True,design_id=engine.MODEL['design_id'],
    thermal_limit_C=120.,numerical_design_reserve_C=1.,ambient_C=40.,hot_start_C=100.,
    cold_source_comparison='Local copper frozen at120C; before first exit, actual copper source <= this source',
    rotation='200rpm/80A phasepeak sinusoid; native sampled per-object loss envelope including5percent named padding',
    continuous_hold='Report both canonical80,-40,-40DC and all-three-phases80A conservative envelope for unknown electrical angle',
    switched_duty='6s ON +54s zero-loss REST; all phase absolute current<=80A during ON; prescribed instantaneous noncu source envelope',
    symmetry_reduction='Exact replication of equal-temperature/equal-source phase groups; aggregate all24-side phase packs to72-side groups',
    spatial_spacing_m=[.0006,.0003],time_steps_s=[2.,1.,.5],period_s=60.,
    periodic_solution='Independent symmetric C^(-1/2) K C^(-1/2) eigendecomposition; exact affine ON/OFF exponential',
    numerical_time_crosscheck='Backward Euler periodic orbit using same modal eigenvalues; compare1s/.5s and exact orbit <=1C',
    intersample_maximum_padding='max(Q_i/C_i)*dt; thermal maximum principle bounds maximum growth between samples',
    hot_start_bound='periodic global upper + max(0,max(initial_temperature-periodic_start)); positive substochastic thermal semigroup',
    current_limit='Cap80A due G2 finite domain; conditional continuous hold values use1C numerical reserve',
    real_material_limits_or_cooling_identified=False,real_thermal_rating_pass=False)

def symmetric(net,q):
    per_phase=net.slices[1].stop
    rows=[];columns=[]
    for phase in range(3):
        rows.extend(range(phase*per_phase,(phase+1)*per_phase));columns.extend(range(per_phase))
    rows.extend(range(net.n,net.N));columns.extend(range(per_phase,per_phase+3))
    S=csc_matrix((np.ones(len(rows)),(rows,columns)),shape=(net.N,per_phase+3))
    return (S.T@net.K@S).tocsc(),np.asarray(S.T@net.C).ravel(),np.asarray(S.T@q).ravel()

def orbit(K,C,q,step):
    invroot=1/np.sqrt(C)
    normalized=(diags(invroot)@K@diags(invroot)).toarray()
    lam,V=eigh(normalized,check_finite=True,driver='evd');assert lam.min()>0
    theta=spsolve(K,q);s=V.T@(np.sqrt(C)*theta)
    residual=np.max(abs(normalized@V-V*lam[None,:]))
    assert residual<1e-8
    on,off=6.,54.
    decay_on=np.exp(-lam*on);decay_off=np.exp(-lam*off)
    start=s*decay_off*(-np.expm1(-lam*on))/(-np.expm1(-lam*(on+off)))
    times=np.arange(round(on/step)+1)*step
    z=s[:,None]+(start-s)[:,None]*np.exp(-lam[:,None]*times)
    exact=(V@z)*invroot[:,None]
    z_end=z[:,-1]
    end_cycle=z_end*np.exp(-lam*off)
    periodic_residual=float(np.max(abs((V@(end_cycle-start))*invroot)))
    assert periodic_residual<1e-8
    rho=1/(1+step*lam);r_on=rho**round(on/step);r_off=rho**round(off/step)
    be_start=s*r_off*(1-r_on)/(1-r_on*r_off)
    be_z=s[:,None]+(be_start-s)[:,None]*rho[:,None]**np.arange(len(times))
    be=(V@be_z)*invroot[:,None]
    axis_change=float(abs(be.max()-exact.max()))
    # An independently evaluated backward-Euler energy balance on its first ON step.
    before=be[:,0];after=be[:,1]
    discrete_residual=float(abs(np.sum(C*(after-before)/step+K@after-q)))
    assert discrete_residual<1e-5
    rate=float(np.max(q/C));padding=rate*step
    periodic_max=float(40+exact.max()+padding)
    physical_start=40+(V@start)*invroot
    hot_delta=max(0.,float(np.max(100-physical_start)))
    return dict(step_s=step,eigen_residual=residual,eigen_min_s_inv=float(lam.min()),periodic_residual_C=periodic_residual,
                exact_periodic_max_sampled_C=float(40+exact.max()),intersample_padding_C=padding,
                certified_discrete_spatial_periodic_upper_C=periodic_max,
                uniform100C_start_all_cycles_upper_C=periodic_max+hot_delta,
                BE_periodic_max_C=float(40+be.max()),BE_vs_exact_max_difference_C=axis_change,
                BE_energy_residual_W=discrete_residual,periodic_start_min_C=float(physical_start.min()),
                below_assumed_limit_from_cold=bool(periodic_max<120),below_assumed_limit_from_hot=bool(periodic_max+hot_delta<120))

def main():
    assert guard() and not OUT.exists()
    write(D34/'g3_envelope_protocol_v1.json',PROTOCOL)
    previous=read(R34/'g3_thermal_v1.json');assert previous['all_numerical_checks_pass']
    engine.SOURCES=previous['native_loss_sources'];engine.UPPER=np.array(previous['noncu_sampled_source_envelope_W'])
    rows=[];ratings=[]
    for cooling in [.5,1.,2.]:
        # Continuous sources retain individual phases and the finest steady grid.
        full=engine.Network(.00015,cooling)
        hot_factor=1+engine.ALPHA*(120-20)
        pose=full.copper(np.array([80.,40.,40.]))*hot_factor
        unknown_angle=full.copper(np.full(3,80.))*hot_factor
        for label,q in [('canonical_hold',pose),('unknown_angle_hold',unknown_angle)]:
            rise=spsolve(full.K,q)
            limit=min(80.,80*np.sqrt((120-40-1)/rise.max()))
            ratings.append(dict(cooling=cooling,mode=label,current_dq_limit_A=float(limit),
                thermal_source_upper_at80_C=float(40+rise.max()),reserve_C=1.,
                limit_is_conditional_not_hardware=True))
        # Rotation has balanced20Hz phase heat, represented without equal-phase averaging of maxima.
        mean=full.copper(np.full(3,80/np.sqrt(2)))*hot_factor
        mean[-3:]+=engine.UPPER*1.2
        phase=np.zeros(full.N,dtype=complex)
        for p,delta in enumerate([0,-2*np.pi/3,2*np.pi/3]):
            for sl in full.slices[2*p:2*p+2]:phase[sl]=mean[sl]*np.exp(2j*delta)
        theta=spsolve(full.K,mean)
        amplitude=abs(spsolve(full.K+1j*2*np.pi*20*diags(full.C),phase))
        upper=40+theta+amplitude
        assert np.max(amplitude[-3:])<1e-6
        ratings.append(dict(cooling=cooling,mode='rotate200rpm',current_dq_limit_A=80. if upper.max()<119 else None,
                thermal_source_upper_at80_C=float(upper.max()),maximum20Hz_amplitude_C=float(amplitude.max()),
                phase_cancellation_external_amplitude_C=float(amplitude[-3:].max()),
                below_assumed_limit=bool(upper.max()<120),source_assumption='Frozen120C copper and native loss envelope'))
        for spacing in [.0006,.0003]:
            net=engine.Network(spacing,cooling)
            q=net.copper(np.full(3,80.))*hot_factor
            for mode in ['hold','rotate']:
                source=q.copy()
                if mode=='rotate':source[-3:]+=engine.UPPER*1.2
                Kr,Cr,qr=symmetric(net,source)
                for step in [2.,1.,.5]:
                    result=orbit(Kr,Cr,qr,step)
                    rows.append(dict(cooling=cooling,spacing_m=spacing,mode=mode,**result))
                event('g3_envelope','DUTY_ORBIT_COMPLETE',cooling=cooling,spacing=spacing,mode=mode,
                      hot_start_upper_C=rows[-1]['uniform100C_start_all_cycles_upper_C'])
                write(R34/'g3_envelopes_v1_partial.json',dict(status='RUNNING',ratings=ratings,rows=rows,real_thermal_rating_pass=False))
    refinement=[]
    for cooling in [.5,1.,2.]:
        for mode in ['hold','rotate']:
            group=[row for row in rows if row['cooling']==cooling and row['mode']==mode]
            fine=[r for r in group if r['spacing_m']==.0003]
            coarse=next(r for r in group if r['spacing_m']==.0006 and r['step_s']==.5)
            space_delta=abs(coarse['uniform100C_start_all_cycles_upper_C']-fine[-1]['uniform100C_start_all_cycles_upper_C'])
            dt_delta=abs(fine[-1]['uniform100C_start_all_cycles_upper_C']-fine[-2]['uniform100C_start_all_cycles_upper_C'])
            exact_delta=max(r['BE_vs_exact_max_difference_C'] for r in fine)
            refinement.append(dict(cooling=cooling,mode=mode,space_delta_C=space_delta,step_delta_C=dt_delta,BE_vs_exact_C=exact_delta,
                                  passed=bool(max(space_delta,dt_delta,exact_delta)<=1)))
    report=dict(utc=utc(),status='COMPLETE_CONDITIONAL_AH_THERMAL_DUTY_AND_CURRENT_ENVELOPES',ratings=ratings,rows=rows,refinement=refinement,
                numerical_checks_pass=all(r['passed'] for r in refinement),
                all_named_6on54off_duties_below120_from_cold_and100C=all(r['below_assumed_limit_from_hot'] and r['below_assumed_limit_from_cold'] for r in rows),
                source_thermal_sha256=sha(R34/'g3_thermal_v1.json'),protocol_sha256=sha(D34/'g3_envelope_protocol_v1.json'),
                G1_G2_unchanged=guard(),G3_real_thermal_rating_pass=False,G4_pass=False)
    write(OUT,report)
    assert report['numerical_checks_pass'] and report['all_named_6on54off_duties_below120_from_cold_and100C']
    event('g3_envelope','THERMAL_ENVELOPES_PASS',output=str(OUT))

if __name__=='__main__':main()
