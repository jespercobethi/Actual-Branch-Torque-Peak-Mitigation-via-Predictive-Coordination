function postprocess_week2()
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'matlab'));
out=fullfile(root,'results','postprocess_v1');if ~isfolder(out),mkdir(out);end
figdir=fullfile(root,'reports','figures');if ~isfolder(figdir),mkdir(figdir);end
protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));
batch=fullfile(root,'results','closed_loop_v1');
[configs,~]=bweek2.make_jobs(root);P=configs{1}.controller;model=bweek2.predictor_nodes(P,protocol.nodes_s(:)');
sum_invariance=zeros(model.node_count,1);
for j=1:model.node_count
 row=ones(1,3)*model.Btau(:,:,j);sum_invariance(j)=max(abs(row-mean(row)));
end
assert(max(sum_invariance)<1e-10);
diagnostics={};common={};peaks={};sameAsWindow={};
variants=protocol.variants;caseids=protocol.case_ids;
peakMatrix=nan(numel(caseids),numel(variants));
for ci=1:numel(caseids)
 windowData=load(fullfile(batch,[caseids{ci} '__window_cost.mat']),'r');rw=windowData.r;
 for vi=1:numel(variants)
  file=fullfile(batch,[caseids{ci} '__' variants{vi} '.mat']);
  data=load(file,'r','row');r=data.r;row=data.row;d=r.motion;
  n=size(r.Ud,1);dt=r.cfg.numerics.Ts;every=round(r.cfg.numerics.motion_period/dt);
  [pk,idx]=max(abs(r.tau(:)));[ti,bi]=ind2sub(size(r.tau),idx);
  peakMatrix(ci,vi)=pk/1000;
  peaks{end+1}=struct('case_id',caseids{ci},'variant',variants{vi},'peak_Nm',pk,...
   'peak_time_s',r.t(ti),'peak_branch',bi,'reference_start_s',r.cfg.scenario.reference_start);
  udiff=max(abs(vertcat(d.U_requested)-vertcat(rw.motion.U_requested)),[],2);
  sameAsWindow{end+1}=struct('case_id',caseids{ci},'variant',variants{vi},...
   'max_command_difference_from_window_Nm',max(udiff),'command_difference_steps_above_1e_3Nm',sum(udiff>1e-3),...
   'max_state_difference_from_window',max(abs(r.x(:)-rw.x(:))));
  for L=protocol.limits_Nm(:)'
   excess=max(abs(r.tau)-L,0);mask=excess(1:n,:)>1e-6;
   current=excess(1:n,:);
   common{end+1}=struct('case_id',caseids{ci},'variant',variants{vi},...
    'run_limit_Nm',row.output_limit_Nm,'evaluation_limit_Nm',L,...
    'actual_excess_peak_Nm',max(excess(:)),...
    'actual_excess_any_branch_s',sum(any(mask,2))*dt,...
    'actual_excess_branch_s',sum(mask(:))*dt,...
    'actual_excess_integral_Nms',sum(current(:))*dt);
  end
  if isfinite(row.output_limit_Nm)
   L=row.output_limit_Nm;
   pred=cat(3,d.b_node_predictions);sumPred=squeeze(sum(pred,1));
   lower=max(max(abs(sumPred),[],1)/3-L,0);
   infeas=[d.b_output_infeasible];
   ix=(1:every:numel(r.t)-1)+every;
   actualNext=max(abs(r.tau(ix,:)),[],2);
   feasible_steps=~infeas;predex=[d.b_nominal_output_excess_Nm];
   if any(feasible_steps),maxFeasViolation=max(predex(feasible_steps));else,maxFeasViolation=NaN;end
   assert(~any(lower>1e-2 & ~infeas),'bweek2:sumBound','Necessary total bound contradicted feasibility.');
   diagnostics{end+1}=struct('case_id',caseids{ci},'variant',variants{vi},'limit_Nm',L,...
    'updates',numel(d),'output_infeasible_steps',sum(infeas),...
    'sum_necessary_condition_violations',sum(lower>1e-2),...
    'max_sum_based_uniform_slack_lower_bound_Nm',max(lower),...
    'max_nominal_violation_on_feasible_steps_Nm',maxFeasViolation,...
    'next_actual_violation_when_nominal_feasible_steps',sum(actualNext>L+1e-6 & feasible_steps'),...
    'current_estimated_excess_steps',sum([d.b_current_estimated_excess_Nm]>1e-6));
  end
 end
end
writetable(struct2table([common{:}]),fullfile(out,'common_limit_metrics.csv'));
writetable(struct2table([diagnostics{:}]),fullfile(out,'control_feasibility_diagnostics.csv'));
writetable(struct2table([peaks{:}]),fullfile(out,'peak_event_times.csv'));
writetable(struct2table([sameAsWindow{:}]),fullfile(out,'difference_from_window.csv'));
bweek2.write_json(fullfile(out,'structure_check.json'),struct('nominal_input_sum_invariance_error',sum_invariance,...
 'passed',true,'meaning','For this symmetric nominal predictor and fixed input sum, total predicted branch torque at each node cannot be changed by redistribution. This is not a true mismatched-plant theorem.'));
% Figures are MATLAB project diagnostics, not publication/safety certificates.
set(groot,'defaultAxesFontName','Arial');set(groot,'defaultTextFontName','Arial');
fig=figure('Visible','off','Color','w','Position',[100 100 1100 540]);
bar(peakMatrix);grid on;ylabel('Actual branch peak (kN m)');
set(gca,'XTick',1:numel(caseids),'XTickLabel',caseids);
legend({'Terminal','Window','Nominal 60k','Nominal 80k','Nominal 100k'},'Location','northoutside','Orientation','horizontal');
title('Eight development tasks; no gain tuning or confirmation inference');
savefig(fig,fullfile(figdir,'actual_peak_comparison.fig'));
exportgraphics(fig,fullfile(figdir,'actual_peak_comparison.png'),'Resolution',180);
exportgraphics(fig,fullfile(figdir,'actual_peak_comparison.pdf'),'ContentType','vector');close(fig);
fig=figure('Visible','off','Color','w','Position',[100 100 1100 650]);
a=load(fullfile(batch,'R003__terminal_frozen.mat'),'r');b=load(fullfile(batch,'R003__window_cost.mat'),'r');c=load(fullfile(batch,'R003__peak_nom_80k.mat'),'r');
subplot(2,1,1);plot(a.r.t,max(abs(a.r.tau),[],2)/1000,'k-',b.r.t,max(abs(b.r.tau),[],2)/1000,'b--',...
 c.r.t,max(abs(c.r.tau),[],2)/1000,'r:','LineWidth',1.2);hold on;yline(80,'Color',[.4 .4 .4]);
xlim([2.5 3.5]);grid on;ylabel('Actual maximum |tau_i| (kN m)');legend({'Terminal','Window','Nominal 80k','Research limit'},'Location','best');
title('R003: nominal infeasibility and real output exceedance are retained');
subplot(2,1,2);stairs([c.r.motion.t],double([c.r.motion.b_output_infeasible]),'r-','LineWidth',1.2);
xlim([2.5 3.5]);ylim([-.05 1.1]);grid on;ylabel('Output-infeasible flag');xlabel('Time (s)');
savefig(fig,fullfile(figdir,'R003_infeasibility.fig'));exportgraphics(fig,fullfile(figdir,'R003_infeasibility.png'),'Resolution',180);
exportgraphics(fig,fullfile(figdir,'R003_infeasibility.pdf'),'ContentType','vector');close(fig);
err=readtable(fullfile(root,'results/prediction_diagnostics_v1/prediction_error_channels.csv'),'TextType','string');
modes={'deployable_vs_frozen_hold','tau_oracle_only','load_oracle_only','tau_and_load_oracle'};
legend_names={'Measured/estimated inputs','True torque only (offline)','True load only (offline)','Both (offline)'};
fig=figure('Visible','off','Color','w','Position',[100 100 1000 550]);hold on;
for k=1:numel(modes)
 points=zeros(1,model.node_count);
 for j=1:model.node_count
  rows=err(err.diagnostic==string(modes{k})&abs(err.node_s-model.h(j))<1e-10,:);
  points(j)=mean(rows.rms_branch_error_Nm);
 end
 plot(model.h*1000,points,'-o','LineWidth',1.3);
end
grid on;xlabel('Relative prediction horizon (ms)');ylabel('Mean snapshot branch RMS error (N m)');
legend(legend_names,'Location','best');title('36 observed-state held-input windows; oracle contrasts are not deployable controllers');
savefig(fig,fullfile(figdir,'prediction_oracle_contrasts.fig'));exportgraphics(fig,fullfile(figdir,'prediction_oracle_contrasts.png'),'Resolution',180);
exportgraphics(fig,fullfile(figdir,'prediction_oracle_contrasts.pdf'),'ContentType','vector');close(fig);
fprintf('POSTPROCESS_COMPLETE common-limit rows=%d diagnostics=%d\n',numel(common),numel(diagnostics));
end

