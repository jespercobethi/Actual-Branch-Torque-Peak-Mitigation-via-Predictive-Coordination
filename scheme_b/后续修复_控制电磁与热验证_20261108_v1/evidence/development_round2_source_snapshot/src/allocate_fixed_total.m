function [U,a]=allocate_fixed_total(Ub,base,P,previous,at,av,nodes,o)
% Epigraph minimax of nominal branch torque at fixed SAME-STATE base total.
% The LP is not an actual-output safety certificate or a robust prediction bound.
timer=tic;scale=base.scale;f=base.feasible;
if isfield(o,'same_state_current_guard')&&o.same_state_current_guard
 % No larger same-state commanded dq-current peak than the causal baseline.
 % This is an input guard; actual transient current is still checked offline.
 command_peak=max(abs(Ub(:))./(P.N(:).*P.Kt(:)));
 current_bounds=command_peak*(P.N(:).*P.Kt(:));
 f.lower=max(f.lower,-current_bounds);f.upper=min(f.upper,current_bounds);
 assert(all(Ub>=f.lower-1e-6)&all(Ub<=f.upper+1e-6));
end
free=at(:)/scale;
% Flatten in node-major order, matching at(:).
G=zeros(numel(at),3);
for j=1:nodes.node_count,G(3*j-2:3*j,:)=nodes.Btau(:,:,j);end
A=[G -ones(numel(free),1);-G -ones(numel(free),1)];b=[-free;free];
lb=[f.lower/scale;0];ub=[f.upper/scale;Inf];
persistent lpopt
if isempty(lpopt),lpopt=optimoptions('linprog','Display','none','Algorithm','dual-simplex');end
[z,~,exitflag]=linprog([0;0;0;1],A,b,[1 1 1 0],f.total/scale,lb,ub,lpopt);
a=base;a.minimax_numeric_failure=false;a.minimax_admitted=false;a.minimax_reject='';
if exitflag<=0||isempty(z)||any(~isfinite(z))
 U=Ub;a.minimax_numeric_failure=true;a.minimax_reject='EPIGRAPH_NUMERIC_FAILURE';
else
 nominal_base=max(abs(at+reshape_prediction(nodes,Ub)),[],'all');
 peak=z(4)*scale;
 [H,g]=bweek2.window_objective(f,previous,P,at,av,nodes,scale);
 bound=(peak+o.secondary_headroom_Nm)/scale;
 [u,sol]=bweek2.solve_poly_qp3(H,g,f.lower/scale,f.upper/scale,f.total/scale,[G;-G],[bound-free;bound+free]);
 if isempty(u)
  U=Ub;a.minimax_numeric_failure=true;a.minimax_reject='SECONDARY_NUMERIC_FAILURE';
 else
  U=u*scale;a.solver=sol;
  a.minimax_admitted=max(abs(U-Ub))>.02;
  if ~a.minimax_admitted,a.minimax_reject='NO_DIFFERENTIAL_CHANGE';end
 end
 a.minimax_lower_peak_Nm=peak;a.minimax_base_peak_Nm=nominal_base;
end
a.node_predictions=at+reshape_prediction(nodes,U);
a.tau_prediction=a.node_predictions(:,end);
a.output_infeasible=max(abs(a.node_predictions),[],'all')>o.limit_Nm+.02;
a.output_fallback=a.minimax_numeric_failure;
a.nominal_output_excess_Nm=max(0,max(abs(a.node_predictions),[],'all')-o.limit_Nm);
a.limit_Nm=o.limit_Nm;a.constraint_count=2*numel(at);
a.solve_seconds=toc(timer);a.fixed_total_residual_Nm=abs(sum(U)-sum(Ub));
assert(a.fixed_total_residual_Nm<1e-5,'repair:total','Same-state total changed');
end
function p=reshape_prediction(nodes,U)
p=zeros(3,nodes.node_count);
for j=1:nodes.node_count,p(:,j)=nodes.Btau(:,:,j)*U;end
end
