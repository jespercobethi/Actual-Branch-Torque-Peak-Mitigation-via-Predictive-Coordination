"""Final bounded development family: early shaping plus measured reversal guard."""
from pathlib import Path
import json,datetime
root=Path(__file__).resolve().parents[1];folder=root/'src/+gbrake';folder.mkdir(exist_ok=False)
source=(root/'native/handoff_controller_mex.c').read_text(encoding='utf-8').replace('if(nrhs!=6||nlhs!=3)','if(nrhs!=7||nlhs!=3)')
needle='model=mxGetPr(prhs[4]);'
source=source.replace(needle,needle+'\n if(!mxIsDouble(prhs[6])||mxIsComplex(prhs[6])||mxIsSparse(prhs[6])||mxGetNumberOfElements(prhs[6])!=1||!mxIsFinite(mxGetScalar(prhs[6]))||mxGetScalar(prhs[6])<0||mxGetScalar(prhs[6])>4)mexErrMsgIdAndTxt("gbrake:Gain","Finite guard gain in[0,4] required");')
needle='shaped=(1-activation)*base.T+activation*shaped;'
assert source.count(needle)==1
source=source.replace(needle,needle+'\n  {double bladeMean=0;for(i=0;i<W;i++)bladeMean+=s[betaBase+i];bladeMean/=W;shaped+=mxGetScalar(prhs[6])*J*fmax(0,-bladeMean-0.05*PI/180);}')
(root/'native/blade_reversal_guard_mex.c').write_text(source,encoding='utf-8')
sim=(root/'src/+gmon/simulate.m').read_text(encoding='utf-8')
# No monitor-only changes in this actor experiment: start from original simulate.
sim=(root/'src/+g1switch/simulate.m').read_text(encoding='utf-8').replace('g1switch.make_cache','gbrake.make_cache').replace('g1switch.step_frame','gbrake.step_frame')
(folder/'simulate.m').write_text(sim,encoding='utf-8')
(folder/'make_cache.m').write_text("function c=make_cache(P,h,o,variant)\nc=gmonnoclr.make_cache(P,h,o,variant);c.guard_gain=o.guard_gain;\nend\n",encoding='utf-8')
(folder/'step_frame.m').write_text("function [iq,s,d]=step_frame(frame,ref,reported,c,s)\n[iq,s,d]=blade_reversal_guard_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.guard_gain);\nend\n",encoding='utf-8')
protocol=dict(status='DECLARED_BEFORE_FINAL_GUARD_FAMILY',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),gains_s_inv=[.5,1.,2.,4.],activation_protocol='config/observer_60.json',
    measured_velocity_threshold_deg_s=-.05,velocity_average='Existing causal5sample blade-history buffer; no new sensor or true parameter',
    formula='Only during active shaping: shaped += gain*J_nominal*max(0,-mean(beta_dot_history)-0.05*pi/180), then ORIGINAL impulse account, capacity and physical slew clipping',
    pilot_cases=['S001','S005','S009','S013','V039','V067'],pilot_trajectories=24,zero_guard_regression=1,
    selection='All original noninferiority gates plus >=5% four-representative stress mean reduction. Choose maximum reduction among eligible gains, with smaller gain on an exact tie. No further tuning.',
    optional_selected_stress_cases=['S002','S003','S004','S006','S007','S008','S010','S011','S012','S014','S015','S016'],
    family_and_extension_maximum=37,total_control_development_cap_including_two_zero_regressions=128,
    measured_reversal_guard_is_not_a_hard_velocity_certificate=True,resource_or_reference_changes=False,new_independent_validation=False,
    no_new_candidates_after_this_family=True,past_15_candidates_retained_and_rejected=True)
(root/'config/blade_reversal_guard_development.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2))
