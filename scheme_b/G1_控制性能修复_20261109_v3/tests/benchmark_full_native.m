function benchmark_full_native(root,protocolfile,variant)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config',protocolfile)));o=g1e.options(p);
folder='blade_support_pilot';if strcmp(variant,'blade_r010'),folder='reserve_development';end
a=load(fullfile(root,'results',folder,['D003__' variant '.mat']),'r');
b=load(fullfile(root,'results',folder,['D007__' variant '.mat']),'r');cases={a.r,b.r};
replay(cases{1},variant,o,p.nodes_s,6000,false);
outer=zeros(10000,1);stack=outer;offset=0;
for j=1:2
 count=6000;if j==2,count=4000;end
 [x,y]=replay(cases{j},variant,o,p.nodes_s,count,true);
 outer(offset+(1:count))=x;stack(offset+(1:count))=y;offset=offset+count;
end
so=sort(outer);ss=sort(stack);
report=struct('status','MEASURED_FULL_NATIVE_CONTROL_STACK_LATENCY','updates',10000,'warmup_updates',6000,...
 'outer_p50_ms',median(outer),'outer_p99_ms',so(9900),'outer_max_ms',max(outer),...
 'full_stack_p50_ms',median(stack),'full_stack_p99_ms',ss(9900),'full_stack_max_ms',max(stack),...
 'target_p99_ms',.8,'target_max_ms',1,'target_met',ss(9900)<=.8&&max(stack)<=1,...
 'scope','Input assembly, original reference evaluation, all outer control/online diagnostics, plus ten sequential 100us current-PI computations per 1ms block',...
 'excluded','Offline fixed propagation matrices, numerical plant ODE, plotting, file output; no outlier removed',...
 'matlab_version',version,'native_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/g1_controller_mex.mexw64')),...
 'hardware_WCET_certified',false);
writetable(table((1:10000)',outer,stack,'VariableNames',{'update','outer_full_ms','complete_1ms_stack_ms'}),fullfile(root,'reports/full_native_latency_10000.csv'));
bweek2.write_json(fullfile(root,'evidence/full_native_latency_10000.json'),report);disp(report);
end
function [outer,stack]=replay(r,variant,o,h,count,measure)
P=r.cfg.controller;P.g1_native_cache=g1native.make_cache(P,h,o,variant);s=[];si=[];
outer=zeros(count,1);stack=outer;
for k=1:count
 ix=1+(k-1)*10;timer=tic;
 y=pitch.measurements(r.measurements(ix,:)',3);ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
 [~,s,~]=g1native.controller_step(y,ref,reported,P,s,.001,variant,h,o);
 elapsed=toc(timer)*1000;
 for q=0:9
  ym=pitch.measurements(r.measurements(ix+q,:)',3);
  [~,si,~]=g1native.current_controller(ym,r.iq_ref(ix+q,:),P,si,r.cfg.numerics.Ts);
 end
 whole=toc(timer)*1000;
 if measure,outer(k)=elapsed;stack(k)=whole;end
end
end
