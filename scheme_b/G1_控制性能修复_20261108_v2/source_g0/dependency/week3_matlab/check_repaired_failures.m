function check_repaired_failures()
root=bweek3.setup();p=jsondecode(fileread(fullfile(root,'config/protocol.json')));h=p.nodes_s(:)';rows={};
for cid={'R003','R047'}
 for variant={'govern_nominal','govern_empirical'}
  src=fullfile(p.v1_root,'results/main',['development_' cid{1} '__' variant{1} '.mat']);z=load(src,'r');r=z.r;
  P=r.cfg.controller;J=P.Jbeta+sum(P.J.*P.N.^2);model=bweek2.predictor_nodes(P,h);dt=r.cfg.numerics.motion_period;op=bweek3.options(root,variant{1});
  for mi=find([r.motion.fallback])
   di=r.motion(mi);ix=round(di.t/r.cfg.numerics.Ts)+1;y=pitch.measurements(r.measurements(ix,:)',3);
   [at,av]=bweek2.predict_nodes(y,di.estimated_branch_torque,-J*di.disturbance_accel,P,model);
   cap=coord.capacity_bounds(r.capacity_reported(ix,:),r.capacity_reported(ix,:),P);
   [~,d]=bweek3.recover_allocate(di.request,r.motion(mi-1).U_requested,cap,P,dt,at,av,model,op.limit_Nm,op.margin_Nm,true);
   rows{end+1}=struct('case_id',cid{1},'variant',variant{1},'t',di.t,'old_failure',di.failure,...
    'new_numeric_failure',d.numeric_failure,'new_failure',d.failure,'residual_Nm',d.relaxed_residual_Nm,'slack_Nm',d.minimum_uniform_slack_Nm);
  end
 end
end
T=struct2table([rows{:}]);writetable(T,fullfile(root,'results/repaired_failure_snapshots.csv'));
rep=struct('old_failure_states',height(T),'new_numeric_failures',sum(T.new_numeric_failure),'max_relaxed_residual_Nm',max(T.residual_Nm));
bweek2.write_json(fullfile(root,'results/repaired_failure_snapshots.json'),rep);disp(rep);
assert(~any(T.new_numeric_failure)&&max(T.residual_Nm)<.02);
end
