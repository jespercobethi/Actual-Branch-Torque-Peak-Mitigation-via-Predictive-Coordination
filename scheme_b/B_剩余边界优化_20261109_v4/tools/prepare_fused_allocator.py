from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
out=root/'src/+galloc';out.mkdir(exist_ok=False)
source=(root/'native/handoff_controller_mex.c').read_text(encoding='utf-8')
source=source.replace('if(nrhs!=6||nlhs!=3)','if(nrhs!=7||nlhs!=3)')
needle='model=mxGetPr(prhs[4]);'
assert source.count(needle)==1
source=source.replace(needle,needle+'\n if(!mxIsDouble(prhs[6])||mxIsComplex(prhs[6])||mxIsSparse(prhs[6])||mxGetNumberOfElements(prhs[6])!=1||!mxIsFinite(mxGetScalar(prhs[6]))||mxGetScalar(prhs[6])<0||mxGetScalar(prhs[6])>1)mexErrMsgIdAndTxt("galloc:Weight","One finite weight in[0,1] required");')
needle='(s[ST_TAU+i]-p[PG_C+i]*(y[3+i]/p[PG_N+i]-y[13]))/p[PG_K+i]'
assert source.count(needle)==1
source=source.replace(needle,'(s[ST_TAU+i]+mxGetScalar(prhs[6])*(elastic[i]-s[ST_ELASTIC_LPF+i])-p[PG_C+i]*(y[3+i]/p[PG_N+i]-y[13]))/p[PG_K+i]')
(root/'native/fused_allocator_mex.c').write_text(source,encoding='utf-8')
s=(root/'src/+g1switch/simulate.m').read_text(encoding='utf-8')
s=s.replace('g1switch.make_cache(P,nodes,options,variant)','galloc.make_cache(P,nodes,options,variant)').replace('g1switch.step_frame','galloc.step_frame')
(out/'simulate.m').write_text(s,encoding='utf-8')
(out/'make_cache.m').write_text("function c=make_cache(P,h,o,variant)\nc=g1switch.make_cache(P,h,o,variant);c.fusion_weight=o.fusion_weight;\nend\n",encoding='utf-8')
(out/'step_frame.m').write_text("function [iq,s,d]=step_frame(frame,ref,reported,c,s)\n[iq,s,d]=fused_allocator_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.fusion_weight);\nend\n",encoding='utf-8')
protocol=dict(status='DECLARED_BEFORE_FUSED_ALLOCATOR_DEVELOPMENT',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    weights=[.25,.5,1.],pilot_cases=['S001','S005','S009','S013','V039','V067'],additional_development_trajectories=18,
    structural_change='Complementary high-frequency elastic correction only in fixed-window allocation initial state; original total command, load observer, governor, activation and resource constraints unchanged',
    original_actor_source_sha256=hashlib.sha256((root/'native/handoff_controller_mex.c').read_bytes()).hexdigest(),
    lambda_zero_must_reproduce_old_physical_arrays=True,old_V80_S16_now_observed=True,
    no_new_independent_control_claim_from_pilot=True,resource_changes=False,reference_changes=False,true_online_parameters_or_torque=False,
    screening='Original same-resource raw tracking and all non-inferiority gates. Full development must precede any new source/gain freeze and new paired validation. No further lambda tuning after pilot.',
    original_twelve_rejected_candidates_preserved=True,new_total_development_with_zero_equivalence=91,root_cap=128)
(root/'config/fused_allocator_development.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2))
