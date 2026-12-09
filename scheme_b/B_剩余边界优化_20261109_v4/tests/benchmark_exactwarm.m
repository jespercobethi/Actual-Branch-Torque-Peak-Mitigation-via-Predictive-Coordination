function benchmark_exactwarm(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
a=load(fullfile(old,'results/handoff_probe/D003__blade_handoff.mat'),'r');
b=load(fullfile(old,'results/handoff_full/D007__blade_handoff.mat'),'r');cases={a.r,b.r};
% Identical call graph, both branch lengths and all output stores are warmed.
% No measure=false branch, no filtering and no trial is repeated/selected.
[warm_outer,warm_stack]=run_exact(cases,o,p.nodes_s);
outer=zeros(30000,1);stack=outer;
for trial=1:3
 [x,y]=run_exact(cases,o,p.nodes_s);ix=(trial-1)*10000+(1:10000);outer(ix)=x;stack(ix)=y;
end
writetable(table((1:10000)',warm_outer,warm_stack),fullfile(root,'reports/warmup_complete_path_v2.csv'));
writetable(table((1:30000)',outer,stack,'VariableNames',{'update','outer_ms','serial_stack_ms'}),fullfile(root,'reports/serial_stack_30000_v2.csv'));
trials=repmat(struct('trial',0,'p99_ms',0,'max_ms',0,'pass',false),1,3);
for trial=1:3
 q=stack((trial-1)*10000+(1:10000));z=sort(q);trials(trial)=struct('trial',trial,'p99_ms',z(9900),'max_ms',max(q),'pass',z(9900)<=.8&&max(q)<=1);
end
z=sort(stack);report=struct('status','EXACT_CALL_PATH_WARMUP_AND_ALL_THREE_FIXED_TRIALS_RECORDED','warmup_updates',10000,'measured_updates',30000,...
 'full_stack_p99_ms',z(29700),'full_stack_max_ms',max(stack),'outer_max_ms',max(outer),'trials',trials,'all_trials_pass',all([trials.pass]),...
 'controller_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/g1_handoff_controller_mex.mexw64')),...
 'same_controller_as_frozen_v3',true,'outliers_removed',0,'thread_priority_or_affinity_changed',false,'hardware_WCET_certified',false,...
 'correction','Previous warmup used measure=false, whereas first measured period executed measure=true. Warm the exact complete measured call graph and both source lengths. Original1.2975ms negative result remains unchanged.',...
 'scope','Frame/reference assembly, outer decisions/numeric diagnostics and ten chronological local current PI calls; plant, file/trace presentation and fixed matrix construction excluded as before.');
bweek2.write_json(fullfile(root,'evidence/exactwarm_stack_30000_v2.json'),report);disp(report);
end
function [outer,stack]=run_exact(cases,o,h)
outer=zeros(10000,1);stack=outer;offset=0;
for j=1:2
 r=cases{j};count=6000;if j==2,count=4000;end
 P=r.cfg.controller;cache=g1switch.make_cache(P,h,o,'blade_handoff');state=zeros(0,1);integral=zeros(2,3);
 for k=1:count
  ix=1+(k-1)*10;timer=tic;
  frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
  [~,state,packet]=g1switch.step_frame(frame,[ref.beta;ref.speed],reported,cache,state); %#ok<NASGU>
  outer(offset+k)=toc(timer)*1000;
  for q=0:9
   frame=r.measurements(ix+q,:)';
   [~,integral,raw,saturated]=g1_handoff_current_mex(frame,r.iq_ref(ix+q,:)',cache.params,integral,r.cfg.numerics.Ts); %#ok<NASGU>
  end
  stack(offset+k)=toc(timer)*1000;
 end
 offset=offset+count;
end
end
