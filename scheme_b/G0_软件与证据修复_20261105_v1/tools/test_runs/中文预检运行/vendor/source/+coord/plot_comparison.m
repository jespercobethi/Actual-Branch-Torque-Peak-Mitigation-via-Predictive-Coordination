function plot_comparison(rows,boundary,outdir)
f=figure('Visible','off','Color','w','Position',[80 80 1150 700]);
angle=reshape([rows.angle_rmse_deg],4,9)';share=reshape([rows.capacity_share_rms_Nm],4,9)';
subplot(2,1,1);bar(angle);grid on;ylabel('Angle RMSE (deg)');title('Frozen deterministic diagnostics; hypothetical parameters');
legend('master PI','v2 adapted','balance PI','candidate QP','Location','best');xticks(1:9);xticklabels(compose('C%02d',1:9));
subplot(2,1,2);bar(share/1000);grid on;ylabel('Actual capacity-share RMS (kNm)');xticks(1:9);xticklabels(compose('C%02d',1:9));
print(f,fullfile(outdir,'deterministic_comparison.png'),'-dpng','-r150');close(f);
f=figure('Visible','off','Color','w');plot([boundary.third_capacity_fraction],[boundary.nominal_static_bound_Nm]/1000,'o-');grid on;
xlabel('Third drive capacity fraction');ylabel('Nominal static necessary bound (kNm)');title('No dynamic / thermal sufficiency claim');
print(f,fullfile(outdir,'static_capacity_boundary.png'),'-dpng','-r150');close(f);
end
