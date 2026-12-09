b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();spec=jsondecode(fileread(fullfile(root,'config/bounded_msvc4_protocol.json')));which_readback=str2double(getenv('B4_READBACK_ID'));assert(ismember(which_readback,[1 2]));checks=0;samples=0;
for number=1:96
 job=spec.jobs(number);q=load(fullfile(root,'results/csim_numeric_v2',[job.case_id '.mat']),'r','cache');r=q.r;assert(strcmp(r.schema,'CSIM_NUMERIC_V2')&&size(r.x,1)==60001&&size(r.controller_packet,1)==6000);
 assert(isa(r.cfg.plant.N,'double')&&r.cfg.sample.seed==job.seed_base+job.sample_index&&r.cfg.measurement.seed==job.seed_base*1000+job.sample_index);
 if which_readback==1,indices=unique(round(linspace(1,60001,64)));else,indices=unique([1 60001 round(linspace(317,59791,67))]);end
 for index=indices
  [p,M,ct,cr]=pitch.scenario_at(r.t(index),r.cfg);[~,d]=pitch.plant_rhs(r.t(index),r.x(index,:)',zeros(2,3),p,M);ref=pitch.reference(r.t(index),r.cfg.scenario);
  assert(max(abs(d.tau-r.tau(index,:)))<.001&&max(abs(d.Te-r.Te(index,:)))<.001&&abs(pitch.energy(r.x(index,:)',p)-r.energy(index))<.0001);
  assert(isequaln(ct,r.capacity_true(index,:))&&isequaln(cr,r.capacity_reported(index,:))&&M==r.load(index)&&ref.beta==r.beta_ref(index));checks=checks+7;samples=samples+1;
 end
 g=q.cache.diag;assert(max(r.controller_packet(:,g.BOUND_VIOLATION))<=1e-4&&max(r.controller_packet(:,g.SUM_RESIDUAL))<=1e-4);
 assert(all(isfinite(r.monitor_predictions_flat),'all')&&all(r.outer_lower_flat<=r.outer_upper_flat,'all'));
 clear q r;fprintf('CSIM_READBACK_%d %d/96\n',which_readback,number);
end
[~,native]=inmem('-completenames');assert(~any(contains(native,'frozen_msvc_')));
bweek2.write_json(fullfile(root,sprintf('evidence/csim_readback_%d_numeric.json',which_readback)),struct('tasks',96,'physical_samples',samples,'physical_identity_checks',checks,'custom_controller_MEX_loaded',false,'CLR_hashes_used',false,'no_task_or_resource_change',true));clear mex;
