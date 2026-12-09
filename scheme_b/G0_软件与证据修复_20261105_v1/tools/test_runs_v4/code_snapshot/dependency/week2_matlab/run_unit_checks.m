function run_unit_checks(run_name)
if nargin<1,run_name='unit_attempt01';end
root=fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'matlab'));
out=fullfile(root,'results',run_name);assert(~isfolder(out));mkdir(out);
[jobs,protocol]=bweek2.make_jobs(root);P=jobs{1}.controller;h=protocol.nodes_s(:)';
nodes=bweek2.predictor_nodes(P,h);base=coord.predictor(P);rows={};
items={'Ad','Bd','Ed','Bt','Bv'};new={nodes.Phi(:,:,end),nodes.Gamma(:,:,end),nodes.GammaLoad(:,:,end),nodes.Btau(:,:,end),nodes.Bvel(:,:,end)};
for k=1:numel(items),err=max(abs(new{k}(:)-base.(items{k})(:)));rows{end+1}=check(['legacy_' items{k}],err,1e-12);end
rng(202610251,'twister');
for k=1:12
 x0=[randn(4,1)*.01;randn(4,1)*.002;randn(3,1)*10000];U=randn(3,1)*20000;M=randn*60000;
 [~,XX]=ode45(@(~,x)nodes.A*x+nodes.B*U+nodes.E*M,[0 h],x0,odeset('RelTol',1e-11,'AbsTol',1e-12));
 for j=1:numel(h)
  exact=nodes.Ct*(nodes.Phi(:,:,j)*x0+nodes.Gamma(:,:,j)*U+nodes.GammaLoad(:,:,j)*M);
  ode=nodes.Ct*XX(j+1,:)';
  rows{end+1}=check(sprintf('ode_%02d_%02d',k,j),norm(exact-ode,inf),1e-5+1e-8*max(abs(exact)));
 end
end
opts=optimoptions('quadprog','Display','off','Algorithm','interior-point-convex',...
 'OptimalityTolerance',1e-10,'ConstraintTolerance',1e-10);
qpCases=cell(1,120);
for k=1:120
 R=randn(3);H=R'*R+.2*eye(3);g=randn(3,1);lo=-rand(3,1);hi=rand(3,1);
 known=lo+(hi-lo).*rand(3,1);total=sum(known);
 A=randn(12,3);b=A*known+.05+rand(12,1);
 expected_feasible=true;
 if mod(k,10)==0,A=[A;1 0 0];b=[b;lo(1)-.1];expected_feasible=false;end
 if k==119,lo=known;hi=known;end
 [u,di]=bweek2.solve_poly_qp3(H,g,lo,hi,total,A,b);
 [uq,fq,ef]=quadprog(H,g,A,b,ones(1,3),total,lo,hi,[],opts);
 qpCases{k}=struct('H',H,'g',g,'lo',lo,'hi',hi,'total',total,'A',A,'b',b,'u',u,'reference',uq,'exitflag',ef);
 rows{end+1}=check(sprintf('qp_feas_%03d',k),double(~isempty(u)~=expected_feasible),0);
 rows{end+1}=check(sprintf('reference_feas_%03d',k),double((ef>0)~=expected_feasible),0);
 if expected_feasible&&~isempty(u)&&ef>0
  rows{end+1}=check(sprintf('qp_objective_%03d',k),abs(di.objective-fq),2e-6*(1+abs(fq)));
  rows{end+1}=check(sprintf('qp_residual_%03d',k),max([0;A*u-b;lo-u;u-hi;abs(sum(u)-total)]),2e-8);
 end
end
cfg=jobs{1};y=pitch.measurements(zeros(14,1),3);ref=pitch.reference(.7,cfg.scenario);
% A nonzero measured configuration to test reconstruction and branch permutation.
y.theta=[.01 -.005 .003];y.omega=[1.2 .9 1.4];y.id=[.1 -.1 .05];y.iq=[10 13 8];
y.beta=.00001;y.beta_dot=.0002;tauhat=[5000 4000 6000];Mhat=45000;
[at,av]=bweek2.predict_nodes(y,tauhat,Mhat,P,nodes);
[al,vl]=coord.predict_state(y,tauhat,Mhat,P,base);
rows{end+1}=check('predict_state_tau_30ms',norm(at(:,end)-al,inf),1e-9);
rows{end+1}=check('predict_state_vel_30ms',norm(av(:,end)-vl,inf),1e-12);
S=max(P.N.*P.Kt.*P.Imax);[A,b]=bweek2.assemble_output_constraints(at,nodes,80000,S,0);
u=[.2;-.1;.3];direct=[];
for j=1:numel(h),tt=at(:,j)+nodes.Btau(:,:,j)*(S*u);direct=[direct;(tt-80000)/S;(-tt-80000)/S];end
rows{end+1}=check('constraint_scaling',norm(A*u-b-direct,inf),1e-12);
[~,~,d1]=bweek2.controller_step(y,ref,[80 60 70],P,[],.001,'window_cost',h);
perm=[3 1 2];PP=P;yy=y;
for field={'J','N','k','c','b','Rs','Ld','Lq','psi','Kt','Imax','Kp_i','Ki_i','slew'}
 if isfield(PP,field{1})&&numel(PP.(field{1}))==3,PP.(field{1})=PP.(field{1})(perm);end
end
for field={'theta','omega','id','iq'},yy.(field{1})=yy.(field{1})(perm);end
rp=[80 60 70];[~,~,d2]=bweek2.controller_step(yy,ref,rp(perm),PP,[],.001,'window_cost',h);
rows{end+1}=check('branch_permutation',norm(d2.U_requested-d1.U_requested(perm),inf),1e-5);
[~,~,dz]=bweek2.controller_step(y,ref,[0 0 0],P,[],.001,'peak_nom_60k',h);
rows{end+1}=check('all_unavailable_command',max(abs(dz.U_requested)),1e-8);
tbl=struct2table([rows{:}]);writetable(tbl,fullfile(out,'checks.csv'));
save(fullfile(out,'qp_fixtures.mat'),'qpCases','-v7');
report=struct('all_passed',all(tbl.passed),'checks',height(tbl),'failed',sum(~tbl.passed),...
 'matlab',version,'pitch_source',which('pitch.simulate'),'nodes_s',h,'qp_cases',120,...
 'scope','Implementation and nominal mapping checks; not new method performance or safety validation.');
bweek2.write_json(fullfile(out,'report.json'),report);disp(report);
assert(report.all_passed,'bweek2:unit','Read checks.csv; failed results retained.');
end
function s=check(name,error,tolerance)
s=struct('name',name,'error',error,'tolerance',tolerance,'passed',isfinite(error)&&error<=tolerance);
end

