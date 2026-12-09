function [U,d]=allocate_window(request,previous,cap,P,dt,at,av,model,limit)
assert(isinf(limit)&&limit>0,'g1fast:constraints','Native implementation supports only the declared box/equality QP');
timer=tic;f=coord.feasible_set(request,previous,cap,P.slew,dt);
scale=max(1,max(P.N.*P.Kt.*P.Imax));
persistent cache
if isempty(cache)||~isequaln(cache.P,P)||~isequal(cache.rho,f.rho)||~isequal(cache.h,model.h)||...
 ~isequal(cache.Btau,model.Btau)||~isequal(cache.Bvel,model.Bvel)
 fc=f;fc.total=0;
 [H,~]=bweek2.window_objective(fc,zeros(3,1),P,zeros(size(at)),zeros(size(av)),model,scale);
 D=eye(3)-f.rho*ones(1,3);V=eye(3)-ones(3)/3;
 mt=zeros(3,numel(at));mv=mt;
 for j=1:model.node_count
  ix=3*j-2:3*j;T=D*model.Btau(:,:,j);Q=V*model.Bvel(:,:,j)*scale/P.velocity_scale;
  mt(:,ix)=P.torque_weight/model.node_count*(T'*D)/scale;
  mv(:,ix)=P.velocity_weight/model.node_count*(Q'*V)/P.velocity_scale;
 end
 cache=struct('P',P,'rho',f.rho,'h',model.h,'Btau',model.Btau,'Bvel',model.Bvel,'H',H,'mt',mt,'mv',mv);
end
H=cache.H;g=-P.share_weight*f.rho*f.total/scale-P.move_weight*P.use_movement*previous(:)/scale+cache.mt*at(:)+cache.mv*av(:);
[u,value]=qp_box3_mex(H,g,f.lower/scale,f.upper/scale,f.total/scale);
U=u*scale;pred=at;
for j=1:model.node_count,pred(:,j)=pred(:,j)+model.Btau(:,:,j)*U;end
solver=struct('status','optimal_native_edges','objective',value,'feasible',true,'sum_residual',abs(sum(u)-f.total/scale),...
 'bound_violation',max([0;f.lower/scale-u;u-f.upper/scale]),'output_violation',0,'vertices',0);
assert(solver.sum_residual<1e-8&&solver.bound_violation<1e-8,'g1fast:residual','QP failed numerical constraints');
d=struct('feasible',f,'solver',solver,'fallback',false,'failure','','solve_seconds',toc(timer),'H',H,'g',g,...
 'scale',scale,'tau_prediction',pred(:,end),'node_predictions',pred,'output_infeasible',false,'output_fallback',false,...
 'nominal_output_excess_Nm',0,'constraint_count',0,'limit_Nm',limit);
end
