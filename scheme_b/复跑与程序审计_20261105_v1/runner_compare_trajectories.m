function runner_compare_trajectories()
base=fileparts(mfilename('fullpath'));fresh=fullfile(base,'replay_week4');old=fullfile(fileparts(base),'week4_20261026_v1');
addpath(fullfile(fresh,'matlab'));bweek4.setup();
stages={'observed_baselines','ablations','development','calibration','context_development','validation'};
signals={'t','x','beta','beta_dot','beta_ref','tau','Te','Ud','Uq','iq_ref','energy','capacity_true','capacity_reported','iq_ref_requested','measurements','load','voltage_saturated'};
rows={};files_total=0;
for ss=stages
 stage=ss{1};files=dir(fullfile(fresh,'results',stage,'*.mat'));
 for k=1:numel(files)
  f=files(k).name;if contains(f,'.partial'),continue;end
  x=load(fullfile(fresh,'results',stage,f),'r');y=load(fullfile(old,'results',stage,f),'r');files_total=files_total+1;
  for sig=signals
   name=sig{1};a=x.r.(name);b=y.r.(name);same_shape=isequal(size(a),size(b));exact=same_shape&&isequaln(a,b);
   maxdiff=Inf;if same_shape,diffv=abs(double(a(:))-double(b(:)));v=diffv(isfinite(diffv));maxdiff=0;if ~isempty(v),maxdiff=max(v);end;end
   rows{end+1}=struct('stage',stage,'file',f,'signal',name,'same_shape',same_shape,'exact_equal',exact,'max_absolute_difference',maxdiff,'elements',numel(a));
  end
  fprintf('TRAJECTORY_COMPARE %s %d/%d %s\n',stage,k,numel(files),f);
 end
end
T=struct2table([rows{:}]);writetable(T,fullfile(base,'evidence/replay_trajectory_comparison.csv'));
report=struct('trajectory_count',files_total,'signal_checks',height(T),'exact_equal',sum(T.exact_equal),'nonexact',sum(~T.exact_equal),'all_exact',all(T.exact_equal),'maximum_absolute_difference',max(T.max_absolute_difference));
bweek2.write_json(fullfile(base,'evidence/replay_trajectory_comparison.json'),report);disp(report);assert(files_total==176);assert(report.all_exact,'replay:nonexact','Physical trajectories differ from original');
end
