function run_latency_benchmark(root)
addpath(fullfile(root,'src'));setup_repair();
protocol=jsondecode(fileread(fullfile(root,'config/control_protocol_round2.json')));
o=struct('limit_Nm',protocol.limit_Nm,'margin_Nm',zeros(3,numel(protocol.nodes_s)),...
 'audit_margin_Nm',zeros(3,numel(protocol.nodes_s)),'guard',struct('raw_error_deg',.05,'reverse_speed_deg_s',.05,'load_utilization_max',.85),...
 'diagnostics',struct('output_tolerance_Nm',.02,'vector_tolerance_Nm',.02,'total_tolerance_Nm',.02),...
 'secondary_headroom_Nm',protocol.minimax.secondary_headroom_Nm,'activation_peak_fraction',protocol.activation_peak_fraction,'same_state_current_guard',true);
one=load(fullfile(root,'results/development_round2/D003__task_first_minimax.mat'),'r');
two=load(fullfile(root,'results/development_extended/D007__task_first_minimax.mat'),'r');
cases={one.r,two.r};
% One full representative warm-up includes heavy-load interventions and LP.
replay(cases{1},o,protocol.nodes_s,6000,false);
times=zeros(10000,1);offset=0;interventions=0;failures=0;
for index=1:2
 count=6000;if index==2,count=4000;end
 [tt,ni,nf]=replay(cases{index},o,protocol.nodes_s,count,true);
 times(offset+(1:count))=tt;offset=offset+count;interventions=interventions+ni;failures=failures+nf;
end
sorted=sort(times);p99=sorted(ceil(.99*numel(times)));maximum=max(times);
report=struct('status','MEASURED_DESKTOP_LATENCY','updates',10000,'warmup_updates',6000,...
 'p50_ms',median(times),'p99_ms',p99,'max_ms',maximum,'target_p99_ms',.8,'target_max_ms',1,...
 'target_met',p99<=.8&&maximum<=1,'intervention_updates',interventions,'numeric_failures',failures,...
 'scope','Measured encoder/dq field assembly, raw reference evaluation, nominal controller and all online diagnostics; precomputed fixed nodes excluded',...
 'platform',computer,'matlab_version',version,'hardware_WCET_certified',false,...
 'note','Desktop measurement retains every scheduling outlier; not a hardware real-time guarantee');
writetable(table((1:10000)',times,'VariableNames',{'update','full_control_ms'}),fullfile(root,'benchmark/latency_10000.csv'));
bweek2.write_json(fullfile(root,'benchmark/latency_10000.json'),report);disp(report);
end
function [times,interventions,failures]=replay(r,o,h,count,measure)
P=r.cfg.controller;every=round(r.cfg.numerics.motion_period/r.cfg.numerics.Ts);
nodes=bweek2.predictor_nodes(P,h);y0=pitch.measurements(r.measurements(1,:)',3);
J=P.Jbeta+sum(P.J.*P.N.^2);v=(P.Jbeta*y0.beta_dot+sum(P.J.*P.N.*y0.omega))/J;
s=struct('observer',[],'model',nodes.legacy,'nodes',nodes,'z1',v,'z2',0,'previous',zeros(3,1),'authority',1,'beta_g',y0.beta,'vg',0);
times=zeros(count,1);interventions=0;failures=0;
for k=1:count
 ix=1+(k-1)*every;timer=tic;
 y=pitch.measurements(r.measurements(ix,:)',3);ref=pitch.reference(r.t(ix),r.cfg.scenario);
 report=r.capacity_reported(ix,:);
 [~,s,d]=controller_repair(y,ref,report,P,s,r.cfg.numerics.motion_period,'task_first_minimax',h,o);
 elapsed=toc(timer)*1000;
 if measure,times(k)=elapsed;end
 interventions=interventions+d.w4_vector_intervened;failures=failures+d.repair_numeric_failure;
end
end
