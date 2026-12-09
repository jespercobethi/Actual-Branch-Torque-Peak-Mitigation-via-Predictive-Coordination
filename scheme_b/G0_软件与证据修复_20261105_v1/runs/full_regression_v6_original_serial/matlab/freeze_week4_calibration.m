function freeze_week4_calibration()
root=bweek4.setup();p=jsondecode(fileread(fullfile(root,'config/protocol.json')));h=p.nodes_s(:)';out=fullfile(root,'config/context_calibration.json');
assert(~isfile(out),'bweek4:frozen','Do not overwrite frozen calibration');parts={};residuals={};
for i=1:8
 label=sprintf('calibration_K%03d__window_cost',i);z=load(fullfile(root,'results/calibration_windows',[label '.mat']));parts{end+1}=z.T;
 a=load(fullfile(root,'results/calibration',[label '.mat']),'r');d=a.r.motion;
 for j=2:numel(d)
  residuals{end+1}=struct('case_id',a.r.cfg.b_case_id,'time_s',d(j).t,'context',d(j).w4_context,'consistency_Nm',d(j).w4_consistency_residual_Nm);
 end
end
T=vertcat(parts{:});R=struct2table([residuals{:}]);globalmax=arrayfun(@(x)max(T.max_abs_error_Nm(T.node_s==x)),h);mx=zeros(2,5);threshold=zeros(1,2);counts=zeros(1,2);
for c=1:2
 mask=T.context==c;counts(c)=sum(mask);
 for j=1:5
  v=T.max_abs_error_Nm(mask&T.node_s==h(j));if isempty(v),mx(c,j)=globalmax(j);else,mx(c,j)=max(v);end
 end
 v=R.consistency_Nm(R.context==c);if isempty(v),v=R.consistency_Nm;end
 threshold(c)=p.guard.monitor_inflation*max(v);
end
report=struct('status','FROZEN_FROM_CALIBRATION_ONLY','nodes_s',h,'margin_Nm',p.empirical_margin_inflation*mx,'global_margin_Nm',p.empirical_margin_inflation*globalmax,...
 'consistency_threshold_Nm',threshold,'node_window_rows_per_context',counts,'calibration_trajectories',8,...
 'scope','Empirical context envelopes and observable consistency thresholds only. No safety or probability guarantee; future validation does not update these values.');
writetable(T,fullfile(root,'results/calibration_window_errors.csv'));writetable(R,fullfile(root,'results/calibration_observable_residuals.csv'));
bweek2.write_json(out,report);
binding=struct('guard_signature',bweek4.contract_signature(p),'context_sha256',bweek4.sha256_file(out),...
 'week3_margin_sha256',bweek4.sha256_file(fullfile(root,'config/week3_margin.json')),'provenance','EXPLICIT_NEW_CALIBRATION');
bweek2.write_json(fullfile(root,'config/calibration_contract.json'),binding);disp(report);
end
