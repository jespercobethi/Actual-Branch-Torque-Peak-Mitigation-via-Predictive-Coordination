function plot_week3_results()
root=bweek3.setup();out=fullfile(root,'reports/figures');if ~isfolder(out),mkdir(out);end
T=readtable(fullfile(root,'results/all_main_metrics.csv'));T=T(strcmp(T.split,'validation_fresh'),:);
variants={'terminal_frozen','window_cost','w2_peak80','recover_nominal','govern_nominal','recover_empirical','govern_empirical'};
labels={'Terminal','Window','W2-hard','Recover-0','Govern-0','Recover-E','Govern-E'};
peak=zeros(8,7);track=peak;share=peak;
for i=1:8
 for j=1:7
  mask=strcmp(T.case_id,sprintf('W%03d',i))&strcmp(T.variant,variants{j});assert(sum(mask)==1);
  peak(i,j)=T.tau_peak_Nm(mask)/1000;track(i,j)=T.angle_rmse_deg(mask);share(i,j)=T.capacity_share_rms_Nm(mask)/1000;
 end
end
f=figure('Visible','off','Color','w','Position',[60 60 1350 880]);tiledlayout(2,2,'TileSpacing','compact');
cols=lines(8);cols(8,:)=[.35 .35 .35];set(f,'DefaultAxesColorOrder',cols);
nexttile;plot(1:7,peak','-o','LineWidth',1.1);hold on;yline(80,'--k','Study limit');grid on;
xticks(1:7);xticklabels(labels);xtickangle(25);xlim([.65 7.35]);ylabel('Actual branch peak (kN m)');title('Fresh validation: paired trajectories');
legend(compose('W%03d',1:8),'Location','northwest','NumColumns',2);
nexttile;semilogy(1:7,track','-o','LineWidth',1.1);grid on;xticks(1:7);xticklabels(labels);xtickangle(25);xlim([.65 7.35]);ylim([.009 3]);ylabel('Raw-reference RMSE (deg, log scale)');title('Tracking cost remains visible');
nexttile;plot(1:7,share','-o','LineWidth',1.1);grid on;xticks(1:7);xticklabels(labels);xtickangle(25);xlim([.65 7.35]);ylabel('Capacity-weighted share RMS (kN m)');title('Coordination response');
m=jsondecode(fileread(fullfile(root,'config/calibrated_margin.json')));
v=jsondecode(fileread(fullfile(root,'results/validation_fresh_margin/report.json')));
nexttile;plot(1000*m.nodes_s,m.calibration_max_absolute_error_Nm/1000,'-o',...
 1000*m.nodes_s,m.margin_Nm/1000,'--s',1000*m.nodes_s,v.validation_max_absolute_error_Nm/1000,'-^','LineWidth',1.5);
grid on;xlabel('Prediction horizon (ms)');ylabel('Maximum absolute error (kN m)');title('Held-input windows; finite empirical envelope');
legend('Calibration maximum','Frozen 1.10x envelope','Fresh validation maximum','Location','best');
sgtitle('Week 3: fixed motor model, weights and empirical margin; n = 8 fresh trajectories');
finish(f,out,'fresh_validation_overview');
f=figure('Visible','off','Color','w','Position',[60 60 1360 1000]);tiledlayout(3,2,'TileSpacing','compact');
vs={'window_cost','govern_nominal','govern_empirical'};cc=[.15 .35 .65;.8 .4 .05;.55 .2 .55];
for c=1:2
 label=sprintf('W%03d',3+4*(c-1));traces=cell(1,3);
 for k=1:3
  z=load(fullfile(root,'results/main',['validation_fresh_' label '__' vs{k} '.mat']),'r');traces{k}=z.r;
 end
 for row=1:3
  nexttile((row-1)*2+c);hold on;
  for k=1:3
   r=traces{k};ix=1:10:numel(r.t);
   if row==1,y=max(abs(r.tau(ix,:)),[],2)/1000;tt=r.t(ix);
   elseif row==2,y=r.beta(ix)*180/pi;tt=r.t(ix);
   else,y=sum(vertcat(r.motion.U_requested),2)/1000;tt=[r.motion.t]';end
   plot(tt,y,'Color',cc(k,:),'LineWidth',1.05);
  end
  if row==1,yline(80,'--k');ylabel('Actual max |branch torque| (kN m)');title([label ' predefined heavy-load class']);
  elseif row==2,plot(r.t(ix),r.beta_ref(ix)*180/pi,':k','LineWidth',1.3);ylabel('Blade angle (deg)');legend('Window','Govern-0','Govern-E','Raw reference','Location','southwest');
  else,ylabel('Sum of commanded U (kN m)');xlabel('Time (s)');end
  grid on;xlim([0 6]);
  if row==1,legend('Window','Govern-0','Govern-E','80 kN m','Location','best');end
 end
end
sgtitle('Fresh heavy-load cases: load-sharing limits and task cost');finish(f,out,'fresh_heavy_case_traces');
fprintf('FIGURES_EXPORTED\n');
end
function finish(f,out,name)
savefig(f,fullfile(out,[name '.fig']));exportgraphics(f,fullfile(out,[name '.png']),'Resolution',180);
exportgraphics(f,fullfile(out,[name '.pdf']),'ContentType','vector');close(f);
end
