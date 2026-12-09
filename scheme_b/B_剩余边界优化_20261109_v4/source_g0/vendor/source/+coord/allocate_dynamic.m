function [U,d]=allocate_dynamic(request,previous,cap,P,dt,at,av,model)
% Same three decisions, same box/equality constraints as validated S4A.
f=coord.feasible_set(request,previous,cap,P.slew,dt);
scale=max(1,max(P.N.*P.Kt.*P.Imax));
D=eye(3)-f.rho*ones(1,3); V=eye(3)-ones(3)/3;
ws=P.share_weight; wd=P.move_weight*P.use_movement;
H=(ws+wd)*eye(3); g=-ws*f.rho*f.total/scale-wd*previous(:)/scale;
if P.use_prediction
    T=D*model.Bt; a=D*at/scale;
    Q=V*model.Bv*scale/P.velocity_scale; b=V*av/P.velocity_scale;
    H=H+P.torque_weight*(T'*T)+P.velocity_weight*(Q'*Q);
    g=g+P.torque_weight*T'*a+P.velocity_weight*Q'*b;
end
H=(H+H')/2; fallback=false; failure=''; timer=tic;
try
    if P.force_fallback,error('coord:injectedFailure','Injected fallback');end
    [pu,solver]=coord.solve_box_qp(H,g,f.lower/scale,f.upper/scale,f.total/scale);
catch ME
    fallback=true;failure=[ME.identifier ': ' ME.message];
    pu=coord.project_box_sum(f.rho*f.total/scale,f.lower/scale,f.upper/scale,f.total/scale);
    solver=struct('status','feasible_projection_fallback','objective',NaN,'active',[],...
        'sum_residual',abs(sum(pu)-f.total/scale),'bound_violation',max([0;f.lower/scale-pu;pu-f.upper/scale]));
end
U=pu*scale;
d=struct('feasible',f,'solver',solver,'fallback',fallback,'failure',failure,...
    'solve_seconds',toc(timer),'H',H,'g',g,'scale',scale,'tau_prediction',at+model.Bt*U);
end
