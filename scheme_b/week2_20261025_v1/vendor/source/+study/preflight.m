function [tests,raw]=preflight()
tests=struct('name',{},'pass',{},'value',{},'criterion',{});root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
prior=load(fullfile(root,'results','s5_20260929_213515_089','C02_coordinated_qp.mat'),'r');
cfg=prior.r.cfg;cfg.numerics.Tend=2.5;cfg.scenario.events=cfg.scenario.events(cfg.scenario.events<=2.5);
r=pitch.simulate(cfg);expected=prior.r.x(1:numel(r.t),:);err=max(abs(r.x(:)-expected(:)));
check('candidate_v1_dynamics_unchanged',err==0,err,'prior C02 first2.5s exactly unchanged');
base=load(fullfile(root,'results','s4a_20260929_165711_913','expanded_validation.mat'),'validation');
cfg=base.validation{1}.cfg;cfg.numerics.Tend=2.5;cfg.scenario.events=cfg.scenario.events(cfg.scenario.events<=2.5);
r=pitch.simulate(cfg);expected=base.validation{1}.x(1:numel(r.t),:);err=max(abs(r.x(:)-expected(:)));
check('original_master_dynamics_unchanged',err==0,err,'prior original baseline2.5s exactly unchanged');
rng(930011);err=0;
for k=1:10
    cfg=study.sample('pilot',k);p=cfg.plant;x=randn(14,1);x(13:14)=.001*x(13:14);u=randn(2,3);M=rand*100000;
    a=pitch.plant_rhs(0,x,u,p,M);z=reshape(x(1:12),4,3);z(1:2,:)=z(1:2,:)./p.N;
    b=study.reference_rhs([z(:);x(13:14)],u,p,M);z=reshape(b(1:12),4,3);z(1:2,:)=z(1:2,:).*p.N;b=[z(:);b(13:14)];
    err=max(err,norm(a-b,Inf)/max(1,norm(a,Inf)));
end
check('independent_output_coordinate_rhs',err<1e-12,err,'relative RHS difference<1e-12');
cfg=study.sample('pilot',1);y=pitch.measurements(zeros(14,1),3);ref=struct('beta',.01,'speed',.02);
[ids,methods]=study.methods();same=true;
for j=1:5
    [P,~]=study.candidate(j,6);changed=cfg;changed.plant.J=cfg.plant.J*2;changed.plant.k=cfg.plant.k/2;
    if j<=3
        [a,~]=baselines.projected_step(methods{j},y,ref,[80 80 48],P,[],.001);
        [b,~]=baselines.projected_step(methods{j},y,ref,[80 80 48],P,[],.001);
    else
        [a,~]=pitch.controller_step(y,ref,[80 80 48],P,[],.001);[b,~]=pitch.controller_step(y,ref,[80 80 48],P,[],.001);
    end
    same=same&&isequal(a,b)&&~isfield(P,'sample');
end
check('five_interfaces_nominal_only',same,double(same),'fixed measured inputs; no plant/sample passed');
seeds=[];for pair={'train','validation','pilot','test'}
    n=4;if strcmp(pair{1},'validation'),n=8;elseif strcmp(pair{1},'pilot'),n=20;elseif strcmp(pair{1},'test'),n=200;end
    for i=1:n,c=study.sample(pair{1},i);seeds(end+1)=c.sample.seed;end %#ok<AGROW>
end
check('split_seed_disjoint',numel(unique(seeds))==numel(seeds),numel(unique(seeds)),'232 disjoint sample seeds');
raw=struct('ids',{ids},'seed_list',seeds);
    function check(name,pass,value,criterion)
        tests(end+1)=struct('name',name,'pass',logical(pass),'value',value,'criterion',criterion);
        fprintf('CHECK %s: %d (%.8g)\n',name,pass,value);
    end
end
