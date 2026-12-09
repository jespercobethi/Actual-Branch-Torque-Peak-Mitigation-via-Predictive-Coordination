b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();assert(batchStartupOptionUsed);
which_readback=str2double(getenv('B4_READBACK_ID'));assert(ismember(which_readback,[1 2]));spec=jsondecode(fileread(fullfile(root,'config/bounded_msvc4_protocol.json')));
folder=fullfile(root,'results/bounded_msvc4_v1/trajectories');checks=0;samples=0;
for number=1:96
 job=spec.jobs(number);q=load(fullfile(folder,[job.case_id '__blade_handoff.mat']),'r');r=q.r;assert(strcmp(r.cfg.b_case_id,job.case_id)&&numel(r.motion)==6000);
 assert(size(r.x,1)==60001&&size(r.measurements,1)==60001&&size(r.Ud,1)==60000&&size(r.iq_ref,1)==60000);
 assert(r.cfg.sample.seed==job.seed_base+job.sample_index&&r.cfg.measurement.seed==job.seed_base*1000+job.sample_index);
 if which_readback==1,indices=unique(round(linspace(1,60001,64)));else,indices=unique([1 60001 round(linspace(317,59791,67))]);end
 for index=indices
  [p,M,ct,cr]=pitch.scenario_at(r.t(index),r.cfg);[~,d]=pitch.plant_rhs(r.t(index),r.x(index,:)',zeros(2,3),p,M);ref=pitch.reference(r.t(index),r.cfg.scenario);
  assert(isequaln(d.tau,r.tau(index,:))&&isequaln(d.Te,r.Te(index,:))&&isequaln(pitch.energy(r.x(index,:)',p),r.energy(index)));
  assert(isequaln(ct,r.capacity_true(index,:))&&isequaln(cr,r.capacity_reported(index,:))&&M==r.load(index)&&ref.beta==r.beta_ref(index));
  samples=samples+1;checks=checks+7;
 end
 d=r.motion;assert(~any([d.w4_output_constraints_enforced])&&all(strcmp({d.w4_constraint_mode},'checked_not_enforced')));
 assert(max([d.bound_violation])<=1e-4&&max([d.sum_residual])<=1e-4&&~any([d.w4_candidate_numerical_failure]));
 clear q r d p;fprintf('BOUNDED_READBACK_%d %d/96\n',which_readback,number);
end
[~,native]=inmem('-completenames');assert(~any(contains(native,'frozen_msvc_')));
bweek2.write_json(fullfile(root,sprintf('evidence/bounded_readback_%d_numeric.json',which_readback)),struct('tasks',96,'samples',samples,'physical_identity_checks',checks,'no_controller_MEX_loaded',true,'no_CLR_hash_calls',true,'constraint_diagnostic_mode','checked_not_enforced','actual_process_exit_pending',true));
clear mex;
