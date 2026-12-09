function check_week4()
root=bweek4.setup();a=load(fullfile(root,'config/prepared_jobs.mat'));h=a.protocol.nodes_s(:)';rows={};
for cid={'R003','W007'}
 z=load(fullfile(root,'results/observed_baselines',['observed_' cid{1} '__window_cost.mat']),'r');r=z.r;P=r.cfg.controller;s=[];dt=r.cfg.numerics.motion_period;
 o=bweek4.options(root,'guard_static',r.cfg);every=round(dt/r.cfg.numerics.Ts);
 selected=round([.5 1.6 2.75 2.85 3.05 3.5 4.3]/dt)+1;
 for mi=1:max(selected)
  ix=(mi-1)*every+1;y=pitch.measurements(r.measurements(ix,:)',3);ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
  if ismember(mi,selected)
   [~,sb,db]=bweek4.controller_step(y,ref,reported,P,s,dt,'window_cost',h,o);
   [~,ss,ds]=bweek4.controller_step(y,ref,reported,P,s,dt,'shadow',h,o);
   rows{end+1}=ck(sprintf('%s_%d_shadow',cid{1},mi),max(abs(db.U_requested-ds.U_requested)),1e-8);
   prev=zeros(3,1);if ~isempty(s),prev=s.previous;end
   cap=coord.capacity_bounds(reported,reported,P);f=coord.feasible_set(db.request,prev,cap,P.slew,dt);
   for v={'guard_static','guard_context_nomonitor','guard_context'}
    op=o;op.context_margin=repmat(o.margin_Nm(1,:),2,1);op.monitor_threshold=[0 0];
    [~,sg,dg]=bweek4.controller_step(y,ref,reported,P,s,dt,v{1},h,op);u=dg.U_requested';
    name=sprintf('%s_%d_%s',cid{1},mi,v{1});
    rows{end+1}=ck([name '_box'],max([0;f.lower-u;u-f.upper]),.02);
    rows{end+1}=ck([name '_blend_range'],max([0,-dg.w4_blend,dg.w4_blend-1]),1e-12);
    if dg.w4_task_block||dg.w4_monitor_block
     rows{end+1}=ck([name '_reject_equals_baseline'],max(abs(u-db.U_requested')),1e-8);
    end
    J=P.Jbeta+sum(P.J.*P.N.^2);C=[zeros(1,4) P.J.*P.N.^2/J P.Jbeta/J zeros(1,3)];loss=0;
    for j=1:numel(h),loss=max(loss,-C*sg.nodes.Gamma(:,:,j)*(u-db.U_requested'));end
    rows{end+1}=ck([name '_nominal_velocity_loss_budget'],max(0,loss-o.guard.nominal_common_velocity_degradation_deg_s*pi/180),1e-10);
    rows{end+1}=ck([name '_no_candidate_solver_failure'],double(dg.w4_candidate_numerical_failure),0);
   end
  end
  [~,s,~]=bweek4.controller_step(y,ref,reported,P,s,dt,'window_cost',h,o);
 end
end
T=struct2table([rows{:}]);writetable(T,fullfile(root,'results/controller_checks.csv'));report=struct('checks',height(T),'passed',sum(T.passed),'all_passed',all(T.passed));
bweek2.write_json(fullfile(root,'results/controller_checks.json'),report);disp(report);assert(report.all_passed);
end
function q=ck(name,error,tol)
q=struct('name',name,'error',error,'tolerance',tol,'passed',isfinite(error)&&error<=tol);
end
