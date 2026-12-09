function verify_g0_regression(fresh,part,nparts)
if nargin<2,part=1;end;if nargin<3,nparts=1;end
assert(part>=1&&part<=nparts);
base=fileparts(fileparts(mfilename('fullpath')));old=fullfile(fileparts(base),'week4_20261026_v1');addpath(fullfile(fresh,'matlab'));bweek4.setup();
stages={'observed_baselines','ablations','development','calibration','context_development','validation'};
signals={'t','x','beta','beta_dot','beta_ref','tau','Te','Ud','Uq','iq_ref','energy','capacity_true','capacity_reported','iq_ref_requested','measurements','load','voltage_saturated'};
control={'U_requested','estimated_branch_torque','vref','request','feasible','rho','shortfall','authority','beta_governed','disturbance_accel','b_node_predictions','w4_context','w4_margin_Nm','w4_blend','w4_task_block','w4_monitor_block'};
rows={};diagrows={};count=0;global_index=0;
for ss=stages
 stage=ss{1};files=dir(fullfile(fresh,'results',stage,'*.mat'));
 for k=1:numel(files)
  name=files(k).name;if contains(name,'.partial'),continue;end
  global_index=global_index+1;if mod(global_index-1,nparts)~=part-1,continue;end
  a=load(fullfile(fresh,'results',stage,name),'r');b=load(fullfile(old,'results',stage,name),'r');r=a.r;prior=b.r;count=count+1;
  for field=signals
   key=field{1};x=r.(key);y=prior.(key);eq=isequaln(x,y);delta=Inf;
   if isequal(size(x),size(y)),v=abs(double(x(:))-double(y(:)));delta=max([0;v(isfinite(v))]);end
   rows{end+1}=struct('stage',stage,'file',name,'kind','physical','field',key,'exact_equal',eq,'max_absolute_difference',delta);
  end
  for field=control
   key=field{1};newcells={r.motion.(key)};oldcells={prior.motion.(key)};
   eq=isequaln(cat(3,newcells{:}),cat(3,oldcells{:}));
   rows{end+1}=struct('stage',stage,'file',name,'kind','controller','field',key,'exact_equal',eq,'max_absolute_difference',double(~eq));
  end
  d=r.motion;priorD=prior.motion;pred=cat(3,d.b_node_predictions);mar=cat(3,d.w4_margin_Nm);
  raw=max(0,reshape(max(max(abs(pred)-80000,[],1),[],2),1,[]));
  tight=max(0,reshape(max(max(abs(pred)+mar-80000,[],1),[],2),1,[]));
  flag=tight<=.02&~[d.w3_numeric_failure];
  count_error=sum([d.b_nominal_output_excess_Nm]~=raw)+sum([d.w3_tightened_excess_Nm]~=tight)+sum([d.w3_final_tight_hard_feasible]~=flag);
  if ismember(r.b_variant,{'window_cost','shadow'}),count_error=count_error+sum([d.w4_output_constraints_enforced]);end
  legacyMiss=sum([priorD.w3_final_tight_hard_feasible]&tight>.02);
  legacyRaw=sum([priorD.w3_final_tight_hard_feasible]&raw>.02);
  diagrows{end+1}=struct('stage',stage,'file',name,'variant',r.b_variant,'updates',numel(d),'independent_diagnostic_mismatches',count_error,...
   'legacy_tight_false_feasible',legacyMiss,'legacy_raw_false_feasible',legacyRaw,...
   'new_false_feasible',sum([d.w3_final_tight_hard_feasible]&tight>.02),'raw_excess_peak_Nm',max(raw),...
   'vector_interventions',sum([d.w4_vector_intervened]),'vector_unknown',sum(~[d.w4_vector_intervention_known]),'total_interventions',sum([d.w4_total_intervened]));
  fprintf('G0_COMPARE %d %s/%s\n',count,stage,name);
 end
end
T=struct2table([rows{:}]);D=struct2table([diagrows{:}]);
out=fullfile(fresh,'evidence/g0_regression_parts');if ~isfolder(out),mkdir(out);end
prefix=sprintf('part_%02d',part);
writetable(T,fullfile(out,[prefix '_signals.csv']));writetable(D,fullfile(out,[prefix '_diagnostics.csv']));
v=D(strcmp(D.stage,'validation')&startsWith(D.variant,'guard'),:);
report=struct('part',part,'nparts',nparts,'manifest_id',g0.manifest_id(fresh),'trajectories',count,'physical_checks',sum(strcmp(T.kind,'physical')),'controller_checks',sum(strcmp(T.kind,'controller')),...
 'all_exact',all(T.exact_equal),'maximum_physical_difference',max(T.max_absolute_difference(strcmp(T.kind,'physical'))),...
 'diagnostic_mismatches',sum(D.independent_diagnostic_mismatches),'new_false_feasible',sum(D.new_false_feasible),...
 'guard_validation_trajectories',height(v),'corrected_tight_false_feasible',sum(v.legacy_tight_false_feasible),...
 'corrected_raw_false_feasible',sum(v.legacy_raw_false_feasible),'guard_vector_interventions',sum(v.vector_interventions));
report.actual_preference_directory=prefdir;report.actual_matlab_root=matlabroot;report.actual_matlab_version=version;report.batch_startup_option_used=batchStartupOptionUsed;report.jvm_enabled=usejava('jvm');
bweek2.write_json(fullfile(out,[prefix '.json']),report);disp(report);
assert(report.all_exact&&report.diagnostic_mismatches==0&&report.new_false_feasible==0);
if nparts==1,assert(count==176&&height(v)==64&&report.corrected_tight_false_feasible==9974&&report.corrected_raw_false_feasible==840);else,assert(count<=8&&global_index==176);end
end
