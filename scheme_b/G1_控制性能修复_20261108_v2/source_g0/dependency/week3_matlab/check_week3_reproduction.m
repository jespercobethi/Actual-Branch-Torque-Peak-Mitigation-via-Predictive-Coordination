function check_week3_reproduction()
root=bweek3.setup();z=load(fullfile(root,'config/prepared_jobs.mat'));P=z.mainTasks{1}.cfg.controller;
S=max(P.N.*P.Kt.*P.Imax);P.slew=ones(1,3)*100*S;dt=.001;
cap=struct('lower',-ones(3,1)*S,'upper',ones(3,1)*S);P.slew(:)=1e9;
model=struct('node_count',1,'h',.001,'Btau',eye(3),'Bvel',zeros(3));at=zeros(3,1);av=at;
checks={};rows={};
[u,d]=bweek3.recover_allocate(S,zeros(3,1),cap,P,dt,at,av,model,.2*S,0,false);
checks{end+1}=ck('fixed_sum_minimum_slack',abs(d.minimum_uniform_slack_Nm-S*(1/3-.2)),.02);
checks{end+1}=ck('fixed_sum_preserved',abs(sum(u)-S),.02);
[v,e]=bweek3.recover_allocate(S,zeros(3,1),cap,P,dt,at,av,model,.2*S,0,true);
checks{end+1}=ck('free_total_eliminates_slack',e.minimum_uniform_slack_Nm,.02);
checks{end+1}=ck('nearest_feasible_total',abs(sum(v)-.6*S),.1);
checks{end+1}=ck('hard_feasible_governance',double(~e.final_tight_hard_feasible),0);
model.Btau=zeros(3);at=ones(3,1)*.4*S;
[~,d]=bweek3.recover_allocate(S,zeros(3,1),cap,P,dt,at,av,model,.2*S,0,true);
checks{end+1}=ck('irreducible_slack_retained',abs(d.minimum_uniform_slack_Nm-.2*S),.02);
checks{end+1}=ck('irreducible_request_preserved',abs(d.governance_delta_Nm),.02);
model.Btau=eye(3);at=zeros(3,1);
[u,d]=bweek3.recover_allocate(.3*S,zeros(3,1),cap,P,dt,at,av,model,.5*S,0,true);
checks{end+1}=ck('hard_feasible_does_not_recover',double(d.recovery_used),0);
checks{end+1}=ck('hard_feasible_keeps_total',abs(sum(u)-.3*S),.02);
% Independent reference QP/LP checks on observed development states.
h=z.protocol.nodes_s(:)';qp=optimoptions('quadprog','Display','none','ConstraintTolerance',1e-9,'OptimalityTolerance',1e-9);
qpa=optimoptions(qp,'Algorithm','active-set','MaxIterations',1000);
for caseid={'R001','R003','R046','R047'}
 r=bweek2.load_trace(fullfile(z.protocol.week2_root,'results/closed_loop_v1',[caseid{1} '__window_cost.mat']));
 P=r.cfg.controller;S=max(P.N.*P.Kt.*P.Imax);model=bweek2.predictor_nodes(P,h);dt=r.cfg.numerics.motion_period;
 for t=[1.56 2.76 4.29]
  ix=round(t/r.cfg.numerics.Ts)+1;mi=round(t/dt)+1;di=r.motion(mi);
  y=pitch.measurements(r.measurements(ix,:)',3);J=P.Jbeta+sum(P.J.*P.N.^2);
  [at,av]=bweek2.predict_nodes(y,di.estimated_branch_torque,-J*di.disturbance_accel,P,model);
  cap=coord.capacity_bounds(r.capacity_reported(ix,:),r.capacity_reported(ix,:),P);previous=r.motion(mi-1).U_requested;
  for L=[60000 80000 100000]
   slack=zeros(1,2);
   for gov=[false true]
    [u,d]=bweek3.recover_allocate(di.request,previous,cap,P,dt,at,av,model,L,zeros(3,5),gov);
    f=d.feasible;[A,b]=bweek2.assemble_output_constraints(at,model,L,S,0);
    lo=f.lower/S;hi=f.upper/S;f0=coord.feasible_set(di.request,previous,cap,P.slew,dt);
    if gov,AE=[];be=[];else,AE=[ones(1,3) 0];be=f0.total/S;end
    [q,~,ef]=quadprog(zeros(4),[0;0;0;1],[A -ones(size(A,1),1)],b,AE,be,[lo;0],[hi;Inf],[],qp);
    name=sprintf('%s_%g_%d_%d',caseid{1},t,L,gov);
    checks{end+1}=ck([name '_phase1_status'],double(ef<=0),0);
    checks{end+1}=ck([name '_phase1_slack'],abs(q(4)*S-d.minimum_uniform_slack_Nm),.1);
    [H,g]=bweek2.window_objective(f,previous,P,at,av,model,S);
    [uq,~,ef]=quadprog(H,g,A,b+d.slack_budget_Nm/S,ones(1,3),f.total/S,lo,hi,u/S,qpa);
    checks{end+1}=ck([name '_phase2_status'],double(ef<=0),0);
    checks{end+1}=ck([name '_phase2_solution'],max(abs(u- uq*S)),1);
    checks{end+1}=ck([name '_relaxed_residual'],d.relaxed_residual_Nm,.02);
    checks{end+1}=ck([name '_no_numeric_fallback'],double(d.numeric_failure),0);
    slack(1+gov)=d.minimum_uniform_slack_Nm;
    rows{end+1}=struct('case_id',caseid{1},'time_s',t,'limit_Nm',L,'govern',gov,...
     'slack_Nm',d.minimum_uniform_slack_Nm,'total_change_Nm',d.governance_delta_Nm,...
     'initial_infeasible',d.output_infeasible,'relaxed_residual_Nm',d.relaxed_residual_Nm);
   end
   checks{end+1}=ck([name '_governance_cannot_increase_optimum_slack'],max(0,slack(2)-slack(1)),.02);
  end
 end
end
T=struct2table([checks{:}]);writetable(T,fullfile(root,'results/solver_checks.csv'));
writetable(struct2table([rows{:}]),fullfile(root,'results/solver_snapshot_checks.csv'));
report=struct('checks',height(T),'passed',sum(T.passed),'all_passed',all(T.passed));
bweek2.write_json(fullfile(root,'results/solver_checks.json'),report);disp(report);
assert(report.all_passed,'bweek3:checks','Checks failed; inspect retained rows.');
end
function s=ck(name,error,tolerance)
s=struct('name',name,'error',error,'tolerance',tolerance,'passed',isfinite(error)&&error<=tolerance);
end

