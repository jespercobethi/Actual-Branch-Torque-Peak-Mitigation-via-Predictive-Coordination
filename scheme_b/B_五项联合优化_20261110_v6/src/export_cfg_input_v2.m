function export_cfg_input_v2(cfg,job,out,do_windows)
old='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B_剩余边界优化_20261109_v4';
p=jsondecode(fileread(fullfile(old,'config/frozen_algorithm.json')));o=g1switch.options(p);o.monitor_weight=1;
cache=gmonnoclr.make_cache(cfg.controller,p.nodes_s,o,'blade_handoff');coeff=load(fullfile(old,'config/outer_interval_coefficients.mat'),'c');
dt=cfg.numerics.Ts;count=round(cfg.numerics.Tend/dt);every=round(cfg.numerics.motion_period/dt);assert(count==60000&&every==10);
times=(0:count)'*dt;v=(times-cfg.scenario.reference_start)/cfg.scenario.reference_duration;q=min(max(v,0),1);
assert(~isfield(cfg.scenario,'reference_segments'));
reference=cfg.scenario.reference_amplitude*(10*q.^3-15*q.^4+6*q.^5);
speeds=cfg.scenario.reference_amplitude/cfg.scenario.reference_duration*(30*q.^2-60*q.^3+30*q.^4);speeds(v<=0|v>=1)=0;
reference_speed=speeds(1:every:count);
s=cfg.scenario;external_load=interp1(s.load_schedule(:,1),s.load_schedule(:,2),min(max(times,s.load_schedule(1,1)),s.load_schedule(end,1)),'previous');
mode='previous';if isfield(s,'capacity_interpolation'),mode=s.capacity_interpolation;end
if size(s.capacity_schedule,1)==1
 truecap=repmat(s.capacity_schedule(1,2:end),count+1,1);reported=truecap;
else
 truecap=interp1(s.capacity_schedule(:,1),s.capacity_schedule(:,2:end),min(max(times,s.capacity_schedule(1,1)),s.capacity_schedule(end,1)),mode);
reported=interp1(s.capacity_schedule(:,1),s.capacity_schedule(:,2:end),min(max(max(0,times-s.report_delay),s.capacity_schedule(1,1)),s.capacity_schedule(end,1)),mode);
end
for k=unique([1:10000:count+1 count+1 round(s.load_schedule(:,1)'/dt)+1 round(s.capacity_schedule(:,1)'/dt)+1])
 if k<1||k>count+1,continue;end
 rr=pitch.reference(times(k),s);[~,load2,ct,cr]=pitch.scenario_at(times(k),cfg);
 assert(abs(reference(k)-rr.beta)<1e-14&&abs(speeds(k)-rr.speed)<1e-14&&isequal(external_load(k),load2)&&isequal(truecap(k,:),ct)&&isequal(reported(k,:),cr));
end
stream=RandStream('mt19937ar','Seed',cfg.measurement.seed);noise=randn(stream,count+1,14).*cfg.measurement.std;
bp=repmat(cfg.plant.b,count+1,1);if isfield(s,'friction_time'),bp(times>=s.friction_time,:)=bp(times>=s.friction_time,:).*s.friction_factor;end
initial=zeros(14,1);if isfield(cfg,'initial_state'),initial=cfg.initial_state;end
starts=[];
if do_windows
 events=unique([s.load_schedule(:,1);s.capacity_schedule(:,1)]);starts=.25:.25:5.75;
 for event=events(:)',starts=[starts event+[-.01 0 .025 .05 .075 .10]];end %#ok<AGROW>
 starts=unique(round(max(0,min(times(end)-.03,starts))/.001)*.001);
end
start_indices=uint32(round(starts/dt));path=fullfile(out,[job.case_id '.bin']);assert(~isfile(path));fid=fopen(path,'w','ieee-le');assert(fid>=0);cleanup=onCleanup(@()fclose(fid));
fwrite(fid,uint8('B4SIM001'),'uint8');fwrite(fid,uint32([count+1 count/every cfg.numerics.substeps numel(cache.params) 450 numel(starts)]),'uint32');fwrite(fid,dt,'double');
for name={'Rs','Ld','Lq','psi','J','b','N','k','c'},fwrite(fid,double(cfg.plant.(name{1})),'double');end
fwrite(fid,double([cfg.plant.p cfg.plant.Jbeta cfg.plant.bbeta cfg.plant.Udc]),'double');
for item={cache.params,cache.model,coeff.c.legacy,coeff.c.complementary,initial,times,reference,reference_speed,noise,external_load,truecap,reported,bp},fwrite(fid,item{1},'double');end
fwrite(fid,start_indices,'uint32');clear cleanup;
save(fullfile(out,[job.case_id '_metadata.mat']),'cfg','cache','job','starts','-v7');
end
