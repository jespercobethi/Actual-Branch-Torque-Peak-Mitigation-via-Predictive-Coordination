function test_control_regression(root,o,nodes)
cfg=coord.case_config('C02');cfg.numerics.Tend=.25;
cfg.scenario.reference_start=0;cfg.scenario.reference_duration=.1;
cfg.scenario.load_schedule=[0 5000;.07 12000];cfg.scenario.capacity_schedule=[0 80 80 80;.15 80 80 50];
cfg.scenario.events=[0 .07 .1 .15];
a=bweek4.simulate(cfg,'window_cost',nodes,o);b=simulate_repair(cfg,'window_cost',nodes,o);
fields={'x','tau','Te','Ud','Uq','iq_ref','beta','beta_dot','energy','capacity_true','measurements'};
for j=1:numel(fields),assert(isequaln(a.(fields{j}),b.(fields{j})),['Baseline drift: ' fields{j}]);end
bweek2.write_json(fullfile(root,'evidence/baseline_regression_checks.json'),struct('status','PASS','exact_signal_arrays',numel(fields),'duration_s',.25,'load_and_capacity_events_exercised',true));
end
