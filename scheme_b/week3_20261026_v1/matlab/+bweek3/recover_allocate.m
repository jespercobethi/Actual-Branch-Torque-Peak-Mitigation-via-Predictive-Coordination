function [U,d]=recover_allocate(request,previous,cap,P,dt,at,av,model,limit,margin,govern)
% Two stages: minimum UNIFORM L-infinity output slack, then window objective.
f0=coord.feasible_set(request,previous,cap,P.slew,dt);f=f0;
scale=max(1,max(P.N.*P.Kt.*P.Imax));
[H,g]=bweek2.window_objective(f0,previous,P,at,av,model,scale);
[A,b]=bweek2.assemble_output_constraints(at,model,limit,scale,margin);
lo=f0.lower/scale;hi=f0.upper/scale;s0=f0.total/scale;
timer=tic;
[u,solver]=bweek2.solve_poly_qp3(H,g,lo,hi,s0,A,b);
initial_infeasible=isempty(u);slackstar=0;budget=0;interval=[NaN NaN];interval_computed=false;
numeric_failure=false;failure='';recovery=false;sum_adjust=0;phase1_exit=0;
try
 if initial_infeasible
  recovery=true;opts=optimoptions('linprog','Display','none','Algorithm','interior-point','ConstraintTolerance',1e-9,'OptimalityTolerance',1e-9);
  if govern,AE=zeros(0,4);be=zeros(0,1);else,AE=[ones(1,3) 0];be=s0;end
  [phase1,phase1_value,phase1_exit]=linprog([0;0;0;1],[A -ones(size(A,1),1)],b,AE,be,[lo;0],[hi;Inf],opts);
  assert(phase1_exit>0&&all(isfinite(phase1)),'bweek3:phase1','Uniform-slack LP failed');
  assert(abs(phase1_value-phase1(4))<1e-7&&max([0;A*phase1(1:3)-phase1(4)-b;lo-phase1(1:3);phase1(1:3)-hi;abs(AE*phase1-be)])<1e-7,'bweek3:phase1Residual','LP return value or residual inconsistent');
  slackstar=max(0,phase1(4));budget=slackstar+1e-7;
  relaxed=b+budget;
  target=s0;
  if govern
   [umin,fmin,em]=linprog(ones(3,1),A,relaxed,[],[],lo,hi,opts);
   [umax,fmax,ex]=linprog(-ones(3,1),A,relaxed,[],[],lo,hi,opts);
   assert(em>0&&ex>0,'bweek3:interval','Total interval LP failed');
   assert(abs(sum(umin)-fmin)<1e-7&&abs(-sum(umax)-fmax)<1e-7&&max([0;A*umin-relaxed;A*umax-relaxed;lo-umin;umin-hi;lo-umax;umax-hi])<1e-7,'bweek3:intervalResidual','Total-interval LP return inconsistent');
   smin=sum(umin);smax=sum(umax);assert(smin<=smax+1e-8);
   interval=[smin smax]*scale;interval_computed=true;
   target=max(min(s0,smax),smin);
   if smax-smin>2e-8
    target=max(min(target,smax-1e-8),smin+1e-8);
   end
   sum_adjust=(target-s0)*scale;
   f.total=target*scale;f.request_shortfall=request-f.total;
   [H,g]=bweek2.window_objective(f,previous,P,at,av,model,scale);
  end
  [u,solver]=bweek2.solve_poly_qp3(H,g,lo,hi,target,A,relaxed);
  assert(~isempty(u),'bweek3:phase2','Second-stage QP infeasible at LP slack budget');
  solver.status='lexicographic_uniform_slack_recovery';
 end
catch ME
 numeric_failure=true;failure=[ME.identifier ': ' ME.message];
 f=f0;sum_adjust=0;
 [H,g]=bweek2.window_objective(f,previous,P,at,av,model,scale);
 [u,solver]=bweek2.solve_poly_qp3(H,g,lo,hi,s0,[],[]);
 assert(~isempty(u),'bweek3:fallback','Basic feasible fallback failed');
 solver.status='numeric_failure_basic_fallback';
end
U=u*scale;pred=at;
for j=1:model.node_count,pred(:,j)=pred(:,j)+model.Btau(:,:,j)*U;end
if isscalar(margin),margin=repmat(margin,size(at));end
if isvector(margin)&&numel(margin)==model.node_count,margin=repmat(margin(:)',3,1);end
nomexcess=max([0;abs(pred(:))-limit]);
tight=max([0;reshape(abs(pred)+margin-limit,[],1)]);
relaxed_residual=max([0;A*u-b-budget])*scale;
d=struct('feasible',f,'solver',solver,'fallback',numeric_failure,'failure',failure,...
 'solve_seconds',toc(timer),'scale',scale,'tau_prediction',pred(:,end),...
 'node_predictions',pred,'output_infeasible',initial_infeasible,'output_fallback',numeric_failure,...
 'nominal_output_excess_Nm',nomexcess,'constraint_count',size(A,1),'limit_Nm',limit,...
 'recovery_used',recovery,'governance_enabled',govern,'governance_delta_Nm',sum_adjust,...
 'base_total_Nm',f0.total,'minimum_uniform_slack_Nm',slackstar*scale,'slack_budget_Nm',budget*scale,...
 'total_interval_Nm',interval,'interval_computed',interval_computed,...
 'final_tight_hard_feasible',~numeric_failure&&tight<=.02,...
 'tightened_excess_Nm',tight,'relaxed_residual_Nm',relaxed_residual,...
 'phase1_exit',phase1_exit,'numeric_failure',numeric_failure,'margin_Nm',margin);
assert(all(U>=f0.lower-.02)&all(U<=f0.upper+.02)&&abs(sum(U)-f.total)<.02,'bweek3:input','Input feasibility failed');
end

