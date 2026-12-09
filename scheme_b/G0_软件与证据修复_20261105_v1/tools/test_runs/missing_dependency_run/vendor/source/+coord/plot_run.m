function plot_run(r,outdir,label)
f=figure('Visible','off','Color','w','Position',[80 80 1100 850]);
subplot(3,2,1);plot(r.t,[r.beta_ref r.beta]*180/pi);grid on;ylabel('Pitch (deg)');legend('requested','actual');title([label ' / hypothetical shared blade']);
subplot(3,2,2);plot(r.t,r.tau/1000);grid on;ylabel('Actual branch torque (kNm)');
subplot(3,2,3);plot(r.t,hypot(r.x(:,3:4:12),r.x(:,4:4:12)));hold on;plot(r.t,r.capacity_true,'--');grid on;ylabel('Actual dq magnitude / true limit (A)');
subplot(3,2,4);plot(r.t,r.x(:,2:4:12)*30/pi);grid on;ylabel('Motor speed (rpm)');
if strcmp(r.cfg.method,'coordinated_qp')
    d=r.motion;tt=[d.t];
    subplot(3,2,5);plot(tt,[[d.request];[d.feasible]]'/1000);grid on;ylabel('Total U (kNm)');legend('request','feasible');xlabel('Time (s)');
    subplot(3,2,6);plot(tt,[d.authority]);hold on;plot(tt,([d.beta_governed]-r.beta_ref(1:10:end-1)')*180/pi);grid on;legend('authority','governed-reference error (deg)');xlabel('Time (s)');
end
print(f,fullfile(outdir,[label '.png']),'-dpng','-r130');close(f);
end
