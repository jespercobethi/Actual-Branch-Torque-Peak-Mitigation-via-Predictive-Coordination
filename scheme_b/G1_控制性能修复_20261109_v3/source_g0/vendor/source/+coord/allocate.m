function [U,info]=allocate(request,previous,cap,slew,dt,options)
% S4A MODULE ONLY: static capacity sharing + movement penalty.
% Does not yet include shared-plant prediction, total-motion controller or FDI.
if nargin<6, options=struct(); end
weight=1; smooth=.05;
if isfield(options,'share_weight'), weight=options.share_weight; end
if isfield(options,'move_weight'), smooth=options.move_weight; end
assert(isscalar(weight)&&isscalar(smooth)&&isfinite(weight)&&isfinite(smooth)&&weight>0&&smooth>=0,...
    'coord:weight','Require share_weight>0 and move_weight>=0');
f=coord.feasible_set(request,previous,cap,slew,dt);
scale=max(1,max(abs([cap.lower(:);cap.upper(:)])));
target=f.rho*f.total/scale; last=previous(:)/scale;
H=(weight+smooth)*eye(3); g=-weight*target-smooth*last;
fallback=false; failure='';
try
    if isfield(options,'force_fallback')&&options.force_fallback
        error('coord:injectedFailure','Test-injected solver failure');
    end
    [pu,solver]=coord.solve_box_qp(H,g,f.lower/scale,f.upper/scale,f.total/scale);
catch ME
    fallback=true; failure=[ME.identifier ': ' ME.message];
    pu=coord.project_box_sum(target,f.lower/scale,f.upper/scale,f.total/scale);
    solver=struct('status','feasible_projection_fallback','objective',NaN,'active',[],...
        'sum_residual',abs(sum(pu)-f.total/scale),...
        'bound_violation',max([0;f.lower/scale-pu;pu-f.upper/scale]));
end
U=pu*scale;
assert(all(isfinite(U))&&abs(sum(U)-f.total)<1e-6*scale&&...
    all(U>=f.lower-1e-8*scale)&all(U<=f.upper+1e-8*scale),'coord:output','Invalid allocation');
info=struct('feasible',f,'solver',solver,'fallback',fallback,'failure',failure,...
    'scale',scale,'module_only',true);
end
