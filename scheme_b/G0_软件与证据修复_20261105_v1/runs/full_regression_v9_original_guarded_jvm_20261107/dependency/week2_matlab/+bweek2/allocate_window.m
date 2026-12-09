function [U,d]=allocate_window(request,previous,cap,P,dt,at,av,model,limit)
f=coord.feasible_set(request,previous,cap,P.slew,dt);
scale=max(1,max(P.N.*P.Kt.*P.Imax));
[H,g]=bweek2.window_objective(f,previous,P,at,av,model,scale);
A=[];b=[];if isfinite(limit),[A,b]=bweek2.assemble_output_constraints(at,model,limit,scale,0);end
timer=tic;
[u,solver]=bweek2.solve_poly_qp3(H,g,f.lower/scale,f.upper/scale,f.total/scale,A,b);
infeasible=isempty(u);fallback=false;failure='';
if infeasible
 % Diagnostic policy: preserve base input constraints, explicitly relax ALL output constraints.
 [u,solver]=bweek2.solve_poly_qp3(H,g,f.lower/scale,f.upper/scale,f.total/scale,[],[]);
 assert(~isempty(u),'bweek2:fallback','Base set unexpectedly infeasible.');
 solver.status='output_infeasible_window_fallback';
end
U=u*scale;pred=at;
for j=1:model.node_count,pred(:,j)=pred(:,j)+model.Btau(:,:,j)*U;end
if isfinite(limit),excess=max([0;abs(pred(:))-limit]);else,excess=0;end
d=struct('feasible',f,'solver',solver,'fallback',fallback,'failure',failure,...
 'solve_seconds',toc(timer),'H',H,'g',g,'scale',scale,'tau_prediction',pred(:,end),...
 'node_predictions',pred,'output_infeasible',infeasible,'output_fallback',infeasible,...
 'nominal_output_excess_Nm',excess,'constraint_count',size(A,1),'limit_Nm',limit);
end

