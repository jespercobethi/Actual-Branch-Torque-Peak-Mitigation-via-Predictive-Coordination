b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin/msvc3'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);o.monitor_weight=1;old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
cases={'S001','S005','S009','S013','V039','V067'};fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
out=fullfile(root,'results/msvc_backend_regression');assert(~isfolder(out));mkdir(out);checks=0;rows={};
for k=1:numel(cases)
 id=cases{k};stage='stress';if id(1)=='V',stage='validation';end
 q=load(fullfile(old,'results',stage,[id '__blade_handoff.mat']),'r');fprintf('MSVC_REGRESSION BEGIN %s\n',id);
 r=gmonmsvc.simulate(q.r.cfg,'blade_handoff',p.nodes_s,o);
 for j=1:numel(fields),assert(isequaln(r.(fields{j}),q.r.(fields{j})),['MSVC_changed_physical_array:' id ':' fields{j}]);checks=checks+1;end
 row=bweek4.evaluate(r,'blade_handoff',o);rows{end+1}=row;save(fullfile(out,[id '__blade_handoff.mat']),'r','row','-v7');writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
 bweek2.write_json(fullfile(root,'evidence/msvc_backend_regression_progress.json'),struct('completed',k,'case',id,'exact_physical_arrays',checks));fprintf('MSVC_REGRESSION DONE %s\n',id);
end
bweek2.write_json(fullfile(root,'evidence/msvc_backend_regression_done.json'),struct('cases',6,'exact_physical_arrays',checks,'new_statistical_units',0,'native_exit_pending',true));
