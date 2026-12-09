function run_margin_audit(split)
root=bweek3.setup();p=jsondecode(fileread(fullfile(root,'config/protocol.json')));h=p.nodes_s(:)';
assert(ismember(split,{'calibration','validation','validation_fresh'}));out=fullfile(root,'results',[split '_margin']);if ~isfolder(out),mkdir(out);end
if strcmp(split,'calibration'),stage='calibration';prefix='C';else,stage='main';prefix='V';end
if strcmp(split,'validation_fresh'),prefix='W';end
for k=1:8
 label=sprintf('%s%03d',prefix,k);dest=fullfile(out,[label '.mat']);
 if isfile(dest),continue;end
 source=fullfile(root,'results',stage,[split '_' label '__window_cost.mat']);
 assert(isfile(source),'bweek3:marginSource','Missing complete source %s',source);
 z=load(source,'r');[rows,windows,checks]=bweek3.held_error(z.r,h);
 T=struct2table([rows{:}]);C=struct2table([checks{:}]);assert(all(C.passed));
 save(dest,'T','C','windows','source','-v7');writetable(T,fullfile(out,[label '_errors.csv']));
 fprintf('MARGIN %s %s windows=%d max30ms=%.3f\n',split,label,height(C),max(T.max_abs_error_Nm(T.node_s==h(end))));
end
parts={};checks={};for k=1:8,z=load(fullfile(out,sprintf('%s%03d.mat',prefix,k)));parts{end+1}=z.T;checks{end+1}=z.C;end
T=vertcat(parts{:});C=vertcat(checks{:});writetable(T,fullfile(out,'all_errors.csv'));writetable(C,fullfile(out,'checks.csv'));
mx=arrayfun(@(q)max(T.max_abs_error_Nm(T.node_s==q)),h);
frozen=fullfile(root,'config/calibrated_margin.json');
if strcmp(split,'calibration')
 assert(~isfile(frozen),'bweek3:frozen','Calibration file already frozen; do not overwrite.');
 report=struct('status','FROZEN_FROM_CALIBRATION_ONLY','nodes_s',h,'margin_Nm',p.margin_inflation*mx,...
  'calibration_max_absolute_error_Nm',mx,'inflation',p.margin_inflation,'trajectories',8,'windows',height(C),...
  'scope','Empirical held-input scheduled-external error envelope on window_cost policy; no deterministic or probabilistic coverage guarantee.');
 bweek2.write_json(frozen,report);
else
 m=jsondecode(fileread(frozen));covered=true(height(T),1);
 for j=1:numel(h),mask=T.node_s==h(j);covered(mask)=T.max_abs_error_Nm(mask)<=m.margin_Nm(j)+.02;end
 bycase=cell(1,8);for k=1:8,label=sprintf('%s%03d',prefix,k);mask=strcmp(T.case_id,label);bycase{k}=struct('case_id',label,'covered',all(covered(mask)),'uncovered_node_windows',sum(~covered(mask)));end
 report=struct('status','VALIDATED_WITHOUT_MARGIN_UPDATE','nodes_s',h,'validation_max_absolute_error_Nm',mx,...
  'frozen_margin_Nm',m.margin_Nm,'node_window_rows',height(T),'uncovered_node_windows',sum(~covered),...
  'trajectories',8,'covered_trajectories',sum(cellfun(@(x)x.covered,bycase)),'per_trajectory',[bycase{:}]);
 T.covered=covered;writetable(T,fullfile(out,'coverage.csv'));
end
bweek2.write_json(fullfile(out,'report.json'),report);disp(report);
end
