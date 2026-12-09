b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();spec=jsondecode(fileread(fullfile(root,'config/bounded_msvc4_protocol.json')));
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);o.monitor_weight=1;coeff=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');
out='E:/B_remaining_optimization_20261109_v4/csim/inputs';assert(~isfolder(out));mkdir(out);
for number=1:96
 job=spec.jobs(number);old='fresh_monitor_msvc';if job.outer_interval,old='fresh_outer_interval_msvc';end
 q=load(fullfile(root,'results',old,[job.case_id '__blade_handoff.mat']),'r');cfg=q.r.cfg;cache=gmonnoclr.make_cache(cfg.controller,p.nodes_s,o,'blade_handoff');
 count=round(cfg.numerics.Tend/cfg.numerics.Ts);every=round(cfg.numerics.motion_period/cfg.numerics.Ts);assert(count==60000&&every==10);
 stream=RandStream('mt19937ar','Seed',cfg.measurement.seed);noise=randn(stream,count+1,14).*cfg.measurement.std;
 times=q.r.t;reference=q.r.beta_ref;external_load=q.r.load;truecap=q.r.capacity_true;reported=q.r.capacity_reported;
 reference_speed=zeros(count/every,1);for k=1:count/every,ref=pitch.reference(times(1+(k-1)*every),cfg.scenario);reference_speed(k)=ref.speed;end
 bp=repmat(cfg.plant.b,count+1,1);if isfield(cfg.scenario,'friction_time'),mask=times>=cfg.scenario.friction_time;bp(mask,:)=bp(mask,:).*cfg.scenario.friction_factor;end
 initial=zeros(14,1);if isfield(cfg,'initial_state'),initial=cfg.initial_state;end
 assert(isequaln(initial',q.r.x(1,:)));
 events=unique([cfg.scenario.load_schedule(:,1);cfg.scenario.capacity_schedule(:,1)]);starts=.25:.25:5.75;
 for event=events(:)',starts=[starts event+[-.01 0 .025 .05 .075 .10]];end %#ok<AGROW>
 starts=unique(round(max(0,min(times(end)-.03,starts))/.001)*.001);start_indices=uint32(round(starts/cfg.numerics.Ts));
 path=fullfile(out,[job.case_id '.bin']);fid=fopen(path,'w','ieee-le');assert(fid>=0);cleanup=onCleanup(@()fclose(fid));
 fwrite(fid,uint8('B4SIM001'),'uint8');fwrite(fid,uint32([count+1 count/every cfg.numerics.substeps numel(cache.params) 450 numel(starts)]),'uint32');
 fwrite(fid,cfg.numerics.Ts,'double');
 for name={'Rs','Ld','Lq','psi','J','b','N','k','c'},fwrite(fid,double(cfg.plant.(name{1})),'double');end
 fwrite(fid,double([cfg.plant.p cfg.plant.Jbeta cfg.plant.bbeta cfg.plant.Udc]),'double');
 fwrite(fid,cache.params,'double');fwrite(fid,cache.model,'double');fwrite(fid,coeff.c.legacy,'double');fwrite(fid,coeff.c.complementary,'double');fwrite(fid,initial,'double');
 fwrite(fid,times,'double');fwrite(fid,reference,'double');fwrite(fid,reference_speed,'double');fwrite(fid,noise,'double');fwrite(fid,external_load,'double');fwrite(fid,truecap,'double');fwrite(fid,reported,'double');fwrite(fid,bp,'double');fwrite(fid,start_indices,'uint32');
 clear cleanup;save(fullfile(out,[job.case_id '_metadata.mat']),'cfg','cache','job','starts','-v7');
 fprintf('CSIM_INPUT_EXPORTED %d/96 %s\n',number,job.case_id);clear q cfg cache noise times reference external_load truecap reported bp stream;
end
bweek2.write_json(fullfile(root,'evidence/csim_input_export_numeric.json'),struct('cases',96,'noise_regenerated_from_original_MATLAB_RandStream',true,'future_state_torque_or_current_commands_exported',false,'exogenous_profiles_simulator_private',true,'controller_information_unchanged',true));
