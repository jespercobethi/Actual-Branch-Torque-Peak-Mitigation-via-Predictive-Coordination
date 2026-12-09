"""A new bounded DEVELOPMENT stage, after the user's renewed continue request.
V4negative outcomes stay final. New holdouts are never used for development.
"""
from pathlib import Path
import json,datetime,hashlib
root=Path(__file__).resolve().parents[1];folder=root/'src/+gpredv5b';folder.mkdir(exist_ok=False)
source=(root/'native/handoff_controller_mex.c').read_text(encoding='utf-8')
source=source.replace('if(nrhs!=6||nlhs!=3)','if(nrhs!=8||nlhs!=4)')
source=source.replace('const double*y,*ref,*reported,*p,*model,*old;double *s,*d,*iq;', 'const double*y,*ref,*reported,*p,*model,*old,*betaModel;double *s,*d,*iq,*guardDiag;double guardGain,guardBefore=mxGetNaN(),guardAfter=mxGetNaN(),guardDelta=0,guardFloor=mxGetNaN();')
needle='model=mxGetPr(prhs[4]);';assert source.count(needle)==1
source=source.replace(needle,needle+'''
 for(i=6;i<8;i++)if(!mxIsDouble(prhs[i])||mxIsComplex(prhs[i])||mxIsSparse(prhs[i]))mexErrMsgIdAndTxt("gpredv5b:Type","Dense real nominal guard inputs required");
 if(mxGetNumberOfElements(prhs[6])!=75||mxGetNumberOfElements(prhs[7])!=1)mexErrMsgIdAndTxt("gpredv5b:Size","Fixed5node beta model and scalar gain required");
 betaModel=mxGetPr(prhs[6]);guardGain=mxGetScalar(prhs[7]);
 for(i=0;i<75;i++)if(!mxIsFinite(betaModel[i]))mexErrMsgIdAndTxt("gpredv5b:Finite","Nonfinite nominal velocity model");
 if(!mxIsFinite(guardGain)||guardGain<0||guardGain>1)mexErrMsgIdAndTxt("gpredv5b:Gain","Guard gain must be in[0,1]");
''')
needle='iq=mxGetPr(plhs[0]);';source=source.replace(needle,'plhs[3]=mxCreateDoubleMatrix(4,1,mxREAL);guardDiag=mxGetPr(plhs[3]);'+needle)
needle='  credit=s[ST_CREDIT]+dt*(chosen.T-base.T);';assert source.count(needle)==1
source=source.replace(needle,'''
  /*30ms causal prediction. xguses ONLY nominal mechanics, measured states,
    and the existing complementary torque / fast blade-load estimates. */
  {
   double xg[11],oldU[3],sensitivity=0,velocity=betaModel[59]*s[ST_LOAD_LPF],desired,correction=0,target;
   const int node=4;
   for(i=0;i<11;i++)xg[i]=x0[i];
   for(i=0;i<3;i++)xg[i]=y[12]+(fused[i]-p[PG_C+i]*(y[3+i]/p[PG_N+i]-y[13]))/p[PG_K+i];
   for(i=0;i<11;i++)velocity+=betaModel[node+5*i]*xg[i];
   for(i=0;i<3;i++){velocity+=betaModel[60+node+5*i]*chosen.U[i];sensitivity+=betaModel[60+node+5*i]*chosen.rho[i];oldU[i]=chosen.U[i];}
   desired=g1_clip(ref[1]+p[PG_POSITION_GAIN]*(ref[0]-y[12]),-p[PG_MAX_RATE],p[PG_MAX_RATE]);
   guardFloor=fmin(-.05*PI/180,desired);guardBefore=velocity;guardAfter=velocity;
   if(sensitivity>1e-12)correction=guardGain*fmax(0,guardFloor-velocity)/sensitivity;
   if(correction>0){
    double oldTotal=chosen.T;target=g1_clip(chosen.T+correction,loTotal,hiTotal);target=g1_clip(target,g1_sum3(base.lo),g1_sum3(base.hi));
    {double start=seconds_now();allocate(target,s+ST_PREVIOUS_U,cap,p,model,at,av,&chosen);solveTime+=seconds_now()-start;}
    guardDelta=chosen.T-oldTotal;
    for(i=0;i<3;i++)guardAfter+=betaModel[60+node+5*i]*(chosen.U[i]-oldU[i]);
   }
  }
''' +needle)
needle=' s[ST_INITIALIZED]=1;s[ST_STEP]+=1;'
source=source.replace(needle,' guardDiag[0]=guardBefore;guardDiag[1]=guardAfter;guardDiag[2]=guardDelta;guardDiag[3]=guardFloor;\n'+needle)
(root/'native/predictive_velocity_v5b_mex.c').write_text(source,encoding='utf-8')
sim=(root/'src/+gmonmsvc/simulate.m').read_text(encoding='utf-8')
sim=sim.replace('gmonnoclr.make_cache','gpredv5b.make_cache').replace('[iq,native_state,packet,monitor_state,mp,md]=gmonmsvc.step_frame','[iq,native_state,packet,monitor_state,mp,md,guard_packet]=gpredv5b.step_frame')
assert 'guard_packet' in sim
needle='di.b_full_control_seconds=native_online_seconds;';assert needle in sim
sim=sim.replace(needle,needle+"\n            di.v5_velocity_before_rad_s=guard_packet(1);di.v5_velocity_after_rad_s=guard_packet(2);di.v5_guard_delta_Nm=guard_packet(3);di.v5_guard_floor_rad_s=guard_packet(4);di.v5_guard_forecast_horizon_s=.03;")
(folder/'simulate.m').write_text(sim,encoding='utf-8')
(folder/'make_cache.m').write_text('''function c=make_cache(P,h,o,variant)
c=gmonnoclr.make_cache(P,h,o,variant);n=bweek2.predictor_nodes(P,h);F=zeros(5,11);B=zeros(5,3);E=zeros(5,1);
for j=1:5,F(j,:)=n.Phi(8,:,j);B(j,:)=n.Gamma(8,:,j);E(j)=n.GammaLoad(8,1,j);end
assert(all(B(5,:)>0));c.beta_model=[F(:);E(:);B(:)];c.guard_gain=o.guard_gain;
end
''',encoding='utf-8')
(folder/'step_frame.m').write_text('''function [iq,s,z,ms,pred,delta,g]=step_frame(frame,ref,reported,c,s,ms,weight)
[iq,s,z,g]=predictive_velocity_v5b_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.beta_model,c.guard_gain);
[pred,ms,delta]=frozen_msvc_monitor(frame,z(c.diag.TAUHAT),z(c.diag.PREDICTOR_LOAD),z(c.diag.U),c.params,c.model,ms,weight);
end
''',encoding='utf-8')
protocol=dict(status='NEW_V5_STRUCTURAL_DEVELOPMENT_FROZEN_BEFORE_RUN',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    authorization='User renewed continue while original annotation optimization remains active. V4finite19candidate study is closed with all114changed trajectories retained; V5is a separate declared stage.',
    base='Observed observer_60, fixed original handoff actor/allocator; no resource or external reference change',
    gains=[.5,1.],horizon_s=.03,predicted_state='Nominal11state fixed held-input model; complementary initial torque and existing fast measured blade-load estimate',
    floor='min(-.05deg/s,clipped current RAWreference speed+original position_gain*(RAWreference_angle-measured_beta)); permits legitimate return toward target',
    correction='gain*max(0,floor-predicted_beta_dot)/nominal_beta_dot_sensitivity_along_capacity_share; ORIGINALcommand-impulse/capacity/slewlimits still applied; record residual infeasibility',
    new_online_information=False,inactive_velocity_forecast_recorded_as_unknown_not_zero=True,forbidden=['true plant parameters','true branch torque','future external schedules','offline comparator trajectories'],
    pilot_cases=['S001','S005','S009','S013','V039','V067'],zero_gain_regression_cases=['S001'],
    screening='Advance each candidate only if all per-case original task/peak/current/share/reversal/excess/numerical gates pass on6. Do not substitute the4representatives for the formal heavy subgroup.',
    selected_development='Run all remaining observedS16 andV80 for eligible candidates, compare formal4stress-heavy cases and20random-heavy cases under original gates. Select among jointlypassing candidates by stress-heavy gain,then primary-heavygain,then smaller guard gain. No further gain tuning.',
    maximum_observed_development_trajectories=193,stop_without_adoption_if_no_jointly_eligible=True,
    current_new40_interval_tasks_not_used_for_control_development=True,new_policy_requires_new_calibration_and_independent_validation=True,
    future_locked_seed_bases=dict(calibration=3396100,primary80=3396200,stress16=3396300),
    original_thresholds_unchanged=True,nominal_velocity_projection_not_physical_safety_certificate=True,
    source_original_actor_sha256=hashlib.sha256((root/'native/handoff_controller_mex.c').read_bytes()).hexdigest())
(root/'config/predictive_velocity_stage_v5b.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
ps=(root/'tools/build_msvc_interface_mex_v3.ps1').read_text(encoding='utf-8')
ps=ps.replace('native/bin/msvc3','native/bin/predictive_v5').replace('msvc_interface_mex_build_v3','predictive_velocity_v5b_build').replace("foreach($row in @(@('actor','handoff_controller_mex.c'),@('current','handoff_current_mex.c'),@('monitor','monitor_mex.c')))","foreach($row in @(@('actor','predictive_velocity_v5b_mex.c')))")
ps=ps.replace('$output="$out/frozen_msvc_${kind}.mexw64"','$output="$out/predictive_velocity_v5b_mex.mexw64"').replace('logs/msvc3_','logs/predictive_v5_')
(root/'tools/build_predictive_velocity_v5b.ps1').write_text(ps,encoding='utf-8')
print(json.dumps(protocol,indent=2))
