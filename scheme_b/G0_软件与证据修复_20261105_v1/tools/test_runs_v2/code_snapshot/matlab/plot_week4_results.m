function plot_week4_results(only_overview)
root=bweek4.setup();out=fullfile(root,'reports/figures');if ~isfolder(out),mkdir(out);end
T=readtable(fullfile(root,'results/all_metrics.csv'));V=T(strcmp(T.split,'validation'),:);
variants={'window_cost','govern_full','guard_static','guard_global','guard_context_nomonitor','guard_context'};
labels={'Window','Full','Guard-old','Guard-new','Context','Context+monitor'};
peak=zeros(16,6);error=peak;admit=zeros(1,6);failed=admit;
for i=1:16
 for j=1:6
  mask=strcmp(V.case_id,sprintf('F%03d',i))&strcmp(V.variant,variants{j});assert(sum(mask)==1);
  peak(i,j)=V.tau_peak_Nm(mask)/1000;error(i,j)=V.angle_rmse_deg(mask);
  admit(j)=admit(j)+V.admitted_updates(mask);failed(j)=failed(j)+V.legacy_software_failure(mask);
 end
end
f=figure('Visible','off','Color','w','Position',[50 50 1350 900]);tiledlayout(2,2,'TileSpacing','compact');
heavy=[3 7 11 15];cols=lines(4);
for panel=1:2
 nexttile;hold on;
 for i=1:16
  c=find(heavy==i);name='Other classes';col=[.7 .7 .7];width=.8;
  if ~isempty(c),name=sprintf('F%03d heavy',i);col=cols(c,:);width=1.5;end
  y=peak(i,:);if panel==2,y=error(i,:);end
  p=plot(1:6,y,'-o','Color',col,'LineWidth',width,'DisplayName',name);
  if isempty(c)&&i~=1,p.HandleVisibility='off';end
 end
 xlim([.6 6.4]);xticks(1:6);xticklabels(labels);xtickangle(20);grid on;
 if panel==1,yline(80,'--k','80 kN m study limit','LabelVerticalAlignment','bottom','HandleVisibility','off');ylim([30 155]);ylabel('Actual branch peak (kN m)');title('Paired peaks: n = 16');legend('Location','northeast');
 else,set(gca,'YScale','log');ylim([.009 20]);ylabel('Raw-reference RMSE (deg, log scale)');title('Task cost');end
end
nexttile;bar(admit);ylim([0 max(1,max(admit)*1.12)]);text(1:6,admit+max(1,max(admit)*.025),compose('%d',admit),'HorizontalAlignment','center');xticks(1:6);xticklabels(labels);xtickangle(20);ylabel('Updates with executed total change > 0.02 N m');title('Actual intervention, not candidate computations');grid on;
nexttile;bar(failed);ylim([0 max(1,max(failed)+.6)]);text(1:6,failed+.08,compose('%d',failed),'HorizontalAlignment','center');xticks(1:6);xticklabels(labels);xtickangle(20);ylabel('Trajectories failing inherited criteria / 16');title('Retained performance failures');grid on;
sgtitle('Week 4: intervention guards, unchanged controller gains and independent fresh seeds');finish(f,out,'fresh_validation_overview');
if nargin>0&&only_overview,fprintf('OVERVIEW_EXPORTED\n');return;end

f=figure('Visible','off','Color','w','Position',[20 30 1800 1040]);tiledlayout(3,4,'TileSpacing','compact');
cases={'R003','R047','W003','W007'};pol={'window_cost','govern_full','authority_base'};cc=[.1 .35 .65;.8 .3 .1;.5 .2 .6];
for col=1:4
 traces=cell(1,3);for j=1:3,traces{j}=readtable(fullfile(root,'results/events',[cases{col} '__' pol{j} '_timeline.csv']));end
 for row=1:3
  nexttile((row-1)*4+col);hold on;
  for j=1:3
   a=traces{j};line='-';if j==3,line='--';end
   if row==1,y=a.applied_total_Nm/1000;elseif row==2,y=a.true_torque_deficit_Nm/1000;else,y=a.blade_angle_deg;end
   plot(a.time_s,y,line,'Color',cc(j,:),'LineWidth',1.05);
  end
  if row==3,plot(a.time_s,a.raw_reference_deg,':k','LineWidth',1.1);xlabel('Time (s)');end
  grid on;xlim([0 6]);
  if row==1,title(cases{col});if col==1,ylabel('Commanded total (kN m)');legend('Window','Full','Authority decoupled','Location','best');end
  elseif row==2,yline(0,':k');if col==1,ylabel('True torque deficit (kN m)');end
  else,if col==1,ylabel('Blade angle (deg)');legend('Window','Full','Authority decoupled','Raw reference','Location','southwest');end;end
 end
end
sgtitle('Observed cases: supply deficit and closed-loop interaction (truth used offline only)');finish(f,out,'observed_mechanism_traces');

C=readtable(fullfile(root,'results/window_coverage_summary.csv'));m=jsondecode(fileread(fullfile(root,'config/context_calibration.json')));
f=figure('Visible','off','Color','w','Position',[60 60 1350 560]);tiledlayout(1,2,'TileSpacing','compact');
nexttile;plot(1000*m.nodes_s,m.global_margin_Nm/1000,'--s',1000*m.nodes_s,m.margin_Nm(1,:)/1000,'-o',1000*m.nodes_s,m.margin_Nm(2,:)/1000,':^','LineWidth',1.5);
grid on;xlabel('Prediction horizon (ms)');ylabel('Frozen empirical margin (kN m)');legend('New global','Normal context','Stress context','Location','best');title('Same calibration data; no validation refit');
counts=zeros(6,2);for j=1:6,mask=strcmp(C.variant,variants{j});counts(j,:)=[C.global_covered_trajectories(mask),C.context_covered_trajectories(mask)];end
nexttile;bar(counts);xticks(1:6);xticklabels(labels);xtickangle(20);ylim([0 17]);ylabel('Fully covered trajectories / 16');legend('Global envelope','Context envelope','Location','best');grid on;title('Held-command windows: finite-sample coverage');
finish(f,out,'context_margin_coverage');fprintf('FIGURES_EXPORTED\n');
end
function finish(f,out,name)
savefig(f,fullfile(out,[name '.fig']));exportgraphics(f,fullfile(out,[name '.png']),'Resolution',160);exportgraphics(f,fullfile(out,[name '.pdf']),'ContentType','vector');close(f);
end
