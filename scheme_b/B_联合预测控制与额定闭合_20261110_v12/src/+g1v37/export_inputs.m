function export_inputs(stage)
% New private exogenous profiles only; actor sees current original frame.
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));parent=fileparts(root);
g1=fullfile(parent,'G1_控制性能修复_20261109_v3');old=fullfile(parent,'B_剩余边界优化_20261109_v4');
addpath(fullfile(g1,'src'));setup_g1();addpath(fullfile(old,'src'));
assert(startsWith(which('bweek3.sample'),fullfile(g1,'source_g0')));
locked=jsondecode(fileread(fullfile(root,'evidence/g1_reverse_repair_20261112_v36/frozen_policy.json')));
assert(strcmp(locked.policy,'risk_s45_e1000_a10'));
eq=jsondecode(fileread(fullfile(root,'reports/window_cost_equivalence96.json')));assert(eq.all_pass);
p=jsondecode(fileread(fullfile(g1,'config/frozen_algorithm.json')));o=g1switch.options(p);coeff=load(fullfile(old,'config/outer_interval_coefficients.mat'),'c');
base=coord.case_config('C02');
if strcmp(stage,'calibration'),stages={'calibration'};counts=24;seedbases=3399100;prefixes={'K'};
else
 assert(strcmp(stage,'acceptance'));assert(isfile(fullfile(root,'evidence/g1_reverse_repair_20261112_v36/calibration_frozen.json')),'Calibration must be frozen before independent acceptance profiles');
 stages={'primary','stress'};counts=[80 16];seedbases=[3399200 3399300];prefixes={'V','S'};
end
out='E:/B_scheme_workspaces_C_to_E_20261111_v1/future_experiments/B_G1_reverse_repair_20261112_v36/inputs';if ~isfolder(out),mkdir(out);end
receipts={};
for group=1:numel(stages)
 for index=1:counts(group)
  casename=sprintf('%s%03d',prefixes{group},index);path=fullfile(out,[casename '.bin']);assert(~isfile(path));
  cfg=bweek3.sample('validation',index,base.controller,seedbases(group));cfg.b_case_id=casename;cfg.scenario.name=casename;cfg.sample.split=stages{group};cfg.w3_split=stages{group};
  if strcmp(stages{group},'stress'),cfg=g1final.stress_case(cfg,index,g1);end
  job=struct('case_id',casename,'stage',stages{group},'index',index,'base',seedbases(group),'plant_seed',seedbases(group)+index,'noise_seed',seedbases(group)*1000+index,'new_independent_task',true);
  assert(cfg.sample.seed==job.plant_seed&&cfg.measurement.seed==job.noise_seed);
  cache=gmonnoclr.make_cache(cfg.controller,p.nodes_s,o,'blade_handoff');
  dt=cfg.numerics.Ts;count=round(cfg.numerics.Tend/dt);every=round(cfg.numerics.motion_period/dt);assert(count==60000&&every==10);times=(0:count)'*dt;
  s=cfg.scenario;assert(~isfield(s,'reference_segments'));v=(times-s.reference_start)/s.reference_duration;q=min(max(v,0),1);
  reference=s.reference_amplitude*(10*q.^3-15*q.^4+6*q.^5);speedall=s.reference_amplitude/s.reference_duration*(30*q.^2-60*q.^3+30*q.^4);speedall(v<=0|v>=1)=0;reference_speed=speedall(1:every:count);
  external_load=held(s.load_schedule,times);truecap=held(s.capacity_schedule,times);reported=held(s.capacity_schedule,max(0,times-s.report_delay));
  bp=repmat(cfg.plant.b,count+1,1);if isfield(s,'friction_time'),mask=times>=s.friction_time;bp(mask,:)=bp(mask,:).*s.friction_factor;end
  % Check vectorized exporter at every event and neighboring time samples.
  check=unique([1;count+1;(1:2500:count+1)';1+round(s.events(:)/dt);round(s.events(:)/dt);2+round(s.events(:)/dt)]);check=check(check>=1&check<=count+1);
  maximum_reference_difference=0;
  for k=check(:)'
   rr=pitch.reference(times(k),s);[pp,mm,ct,cr]=pitch.scenario_at(times(k),cfg);
   maximum_reference_difference=max(maximum_reference_difference,max(abs([reference(k)-rr.beta speedall(k)-rr.speed])));
   assert(maximum_reference_difference<1e-13&&abs(mm-external_load(k))<1e-9&&max(abs(ct-truecap(k,:)))<1e-10&&max(abs(cr-reported(k,:)))<1e-10&&isequal(pp.b,bp(k,:)));
  end
  stream=RandStream('mt19937ar','Seed',cfg.measurement.seed);noise=randn(stream,count+1,14).*cfg.measurement.std;initial=zeros(14,1);if isfield(cfg,'initial_state'),initial=cfg.initial_state;end
  events=unique([s.load_schedule(:,1);s.capacity_schedule(:,1)]);starts=.25:.25:5.75;for event=events(:)',starts=[starts event+[-.01 0 .025 .05 .075 .10]];end %#ok<AGROW>
  starts=unique(round(max(0,min(times(end)-.03,starts))/.001)*.001);start_indices=uint32(round(starts/dt));
  fid=fopen(path,'w','ieee-le');assert(fid>=0);cleanup=onCleanup(@()fclose(fid));
  fwrite(fid,uint8('B4SIM001'),'uint8');fwrite(fid,uint32([count+1 count/every cfg.numerics.substeps numel(cache.params) 450 numel(starts)]),'uint32');fwrite(fid,dt,'double');
  for field={'Rs','Ld','Lq','psi','J','b','N','k','c'},fwrite(fid,double(cfg.plant.(field{1})),'double');end
  fwrite(fid,double([cfg.plant.p cfg.plant.Jbeta cfg.plant.bbeta cfg.plant.Udc]),'double');fwrite(fid,cache.params,'double');fwrite(fid,cache.model,'double');fwrite(fid,coeff.c.legacy,'double');fwrite(fid,coeff.c.complementary,'double');fwrite(fid,initial,'double');
  for value={times,reference,reference_speed,noise,external_load,truecap,reported,bp},fwrite(fid,value{1},'double');end
  fwrite(fid,start_indices,'uint32');clear cleanup;save(fullfile(out,[casename '_metadata.mat']),'cfg','cache','job','starts','-v7');
  receipts{end+1}=struct('case_id',casename,'stage',stages{group},'plant_seed',job.plant_seed,'noise_seed',job.noise_seed,'sha256',bweek4.sha256_file(path),'vector_export_reference_max_difference',maximum_reference_difference); %#ok<AGROW>
  bweek2.write_json(fullfile(root,'evidence',['g1_reverse_repair_20261112_v36_input_' stage '_progress.json']),struct('completed',numel(receipts),'last',casename));fprintf('NEW_INPUT_EXPORTED %s %s\n',stages{group},casename);
 end
end
bweek2.write_json(fullfile(root,'evidence',['g1_reverse_repair_20261112_v36_input_' stage '_receipt.json']),struct('cases',{receipts},'count',numel(receipts),'new_exogenous_profiles',true,'MATLAB_RandStream',true,'controller_true_or_future_information_added',false));
end

function values=held(table,t)
values=repmat(table(1,2:end),numel(t),1);
for j=2:size(table,1),mask=t>=table(j,1);values(mask,:)=repmat(table(j,2:end),sum(mask),1);end
end
