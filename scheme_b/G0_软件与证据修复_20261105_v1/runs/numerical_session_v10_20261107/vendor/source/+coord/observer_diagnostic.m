function [rows,raw]=observer_diagnostic(prior)
data=load(fullfile(prior,'expanded_validation.mat'),'validation');rows=struct([]);raw=cell(3,2);
for i=1:3
    r=data.validation{i};P=coord.defaults(r.cfg.controller);ix=1:10:numel(r.t);
    for noise_on=0:1
        stream=RandStream('mt19937ar','Seed',2026092903);s=[];estimate=zeros(numel(ix),3);elastic=estimate;
        for k=1:numel(ix)
            y=pitch.measurements(r.x(ix(k),:)',3);
            if noise_on
                y.omega=y.omega+.03*randn(stream,1,3);y.iq=y.iq+.03*randn(stream,1,3);
                y.id=y.id+.03*randn(stream,1,3);y.theta=y.theta+1e-4*randn(stream,1,3);
                y.beta=y.beta+1e-6*randn(stream);y.beta_dot=y.beta_dot+5e-5*randn(stream);
            end
            [estimate(k,:),s]=coord.momentum_observer(y,P,s,.001);
            elastic(k,:)=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
        end
        err=estimate-r.tau(ix,:);base=elastic-r.tau(ix,:);tail=r.t(ix)>=6;
        eb=mean(err(tail,:));bb=mean(base(tail,:));
        row=struct('method',r.cfg.method,'noise',noise_on,'momentum_rmse_Nm',sqrt(mean(err(:).^2)),...
            'elastic_rmse_Nm',sqrt(mean(base(:).^2)),'tail_bias_max_Nm',max(abs(eb)),...
            'elastic_tail_bias_max_Nm',max(abs(bb)));
        rows=[rows;row];raw{i,noise_on+1}=struct('t',r.t(ix),'estimate',estimate,'elastic',elastic,'true',r.tau(ix,:),'P',P); %#ok<AGROW>
    end
end
end
