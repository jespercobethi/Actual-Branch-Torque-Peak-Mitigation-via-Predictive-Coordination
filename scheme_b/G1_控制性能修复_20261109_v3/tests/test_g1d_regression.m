function test_g1d_regression(root,o,h)
cfg=coord.case_config('C02');cfg.numerics.Tend=.25;
cfg.scenario.reference_start=0;cfg.scenario.reference_duration=.1;
cfg.scenario.load_schedule=[0 5000;.07 12000];cfg.scenario.events=[0 .07 .1];
ref=bweek4.simulate(cfg,'window_cost',h,o);checks=0;
for variant={'window_cost','shape_fixed','shape_credit'}
 r=g1d.simulate(cfg,variant{1},h,o);
 for field={'x','tau','Te','Ud','Uq','iq_ref','beta','beta_dot','energy','capacity_true','measurements'}
  assert(isequaln(ref.(field{1}),r.(field{1})),['Unexpected inactive drift: ' variant{1} '/' field{1}]);checks=checks+1;
 end
 assert(all([r.motion.g1_credit_Nms]>=0));
end
bweek2.write_json(fullfile(root,'evidence/shaper_fix_regression_checks.json'),struct('status','PASS','exact_signal_array_checks',checks,'scope','unchanged original task/plant/resource, inactive equality and nonnegative account'));
end
