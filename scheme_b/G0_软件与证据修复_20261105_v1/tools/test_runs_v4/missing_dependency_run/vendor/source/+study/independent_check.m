function [tests,raw]=independent_check(selected)
% Independent output-coordinate ODE45 vs original unified rotor-coordinate RK4.
tests=struct('name',{},'pass',{},'value',{},'criterion',{});raw=cell(2,4);
for ii=1:2
    method_index=3+ii;cfg=study.sample('pilot',4);cfg.controller=selected{method_index};
    cfg.method='coordinated_qp';cfg.method_id=sprintf('independent_%d',method_index);
    cfg.numerics.Tend=.6;cfg.scenario.reference_start=.03;
    cfg.scenario.reference_duration=.45;cfg.scenario.reference_amplitude=.7*pi/180;
    cfg.scenario.load_schedule=[0 0;.15 60000;.4 18000];
    cfg.scenario.capacity_schedule=[0 80 80 80;.25 80 80 48];cfg.scenario.report_delay=.01;
    cfg.scenario.events=[0 .15 .25 .26 .4];
    for j=1:3
        cfg.numerics.substeps=2^(j-1);raw{ii,j}=pitch.simulate(cfg);
    end
    cfg.numerics.substeps=1;cfg.numerics.solver='ode45_reference';raw{ii,4}=pitch.simulate(cfg);
    coarse=max(abs(raw{ii,1}.beta-raw{ii,2}.beta))*180/pi;
    fine=max(abs(raw{ii,2}.beta-raw{ii,3}.beta))*180/pi;
    independent=max(abs(raw{ii,3}.beta-raw{ii,4}.beta))*180/pi;
    current=max(abs(raw{ii,3}.x(:,3:4:12)-raw{ii,4}.x(:,3:4:12)),[],'all');
    current=max(current,max(abs(raw{ii,3}.x(:,4:4:12)-raw{ii,4}.x(:,4:4:12)),[],'all'));
    check(sprintf('method%d_fixed_sampling_refinement',method_index),fine<1e-4&&fine<=coarse+1e-12,fine,'angle h/2 vs h/4<1e-4deg and no increase');
    check(sprintf('method%d_independent_ode45_angle',method_index),independent<1e-4,independent,'independent output-coordinate variable step<1e-4deg');
    check(sprintf('method%d_independent_ode45_current',method_index),current<.02,current,'independent dq current max difference<0.02A');
end
    function check(name,pass,value,criterion)
        tests(end+1)=struct('name',name,'pass',logical(pass),'value',value,'criterion',criterion);
        fprintf('CHECK %s: %d (%.9g)\n',name,pass,value);
    end
end
