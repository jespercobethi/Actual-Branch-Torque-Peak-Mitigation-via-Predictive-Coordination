function [U,d]=allocate_capacity_feedforward(request,previous,cap,P,dt)
% capacity_feedforward_v3: memory-free capacity-share target projection.
% Only previous command is retained by the caller for the declared slew set.
% No observed torque, integral state, or allocation back-calculation enters.
f=coord.feasible_set(request,previous,cap,P.slew,dt);
scale=max(1,max(P.N.*P.Kt.*P.Imax));
target=f.rho*f.total;fallback=false;failure='';timer=tic;
try
    if P.force_fallback,error('coord:injectedFailure','Injected pure feedforward projection fallback');end
    pu=coord.project_box_sum(target/scale,f.lower/scale,f.upper/scale,f.total/scale);
    status='capacity_feedforward_feasible_projection';
catch ME
    fallback=true;failure=[ME.identifier ': ' ME.message];
    pu=coord.project_box_sum(target/scale,f.lower/scale,f.upper/scale,f.total/scale);
    status='feasible_projection_fallback';
end
elapsed=toc(timer);U=pu*scale;
solver=struct('status',status,'objective',NaN,'active',[],...
    'sum_residual',abs(sum(pu)-f.total/scale),...
    'bound_violation',max([0;f.lower/scale-pu;pu-f.upper/scale]));
assert(all(isfinite(U))&&abs(sum(U)-f.total)<1e-6*scale&&...
    all(U>=f.lower-1e-8*scale)&&all(U<=f.upper+1e-8*scale),...
    'coord:pureFF:output','Invalid pure feedforward allocation');
d=struct('feasible',f,'solver',solver,'fallback',fallback,'failure',failure,...
    'solve_seconds',elapsed,'scale',scale,'tau_prediction',nan(3,1),...
    'unconstrained_target',target,'feedforward',target,...
    'allocation_mode','capacity_feedforward_v3',...
    'allocation_memory','none; previous command enters slew set only',...
    'timing_semantics','Euclidean box/sum projection wall time; not QP solver time');
end
