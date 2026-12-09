function info=check_output_feasibility(lo,hi,total,A,b,scale,compute_slack)
if nargin<6,scale=1;end
if nargin<7,compute_slack=false;end
[u,solver]=bweek2.solve_poly_qp3(eye(3),zeros(3,1),lo,hi,total,A,b);
info=struct('feasible',~isempty(u),'feasible_point',u,'solver',solver,...
 'minimum_uniform_slack_Nm',NaN,'slack_reference_status','not_requested');
if compute_slack
 opts=optimoptions('linprog','Display','none');
 [x,~,exitflag]=linprog([0;0;0;1],[A -ones(size(A,1),1)],b,[ones(1,3) 0],...
  total,[lo(:);0],[hi(:);Inf],opts);
 if exitflag>0
  info.minimum_uniform_slack_Nm=max(0,x(4))*scale;
  info.slack_reference_status='linprog_phase1';
 else,info.slack_reference_status=sprintf('linprog_exit_%d',exitflag);end
end
end

