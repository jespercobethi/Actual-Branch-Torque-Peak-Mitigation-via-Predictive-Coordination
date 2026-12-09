function cfg=case_config(id)
cfg=pitch.parameters('train_ramp');cfg.controller=coord.defaults(cfg.controller);
cfg.method='coordinated_qp';cfg.extended=true;cfg.numerics.Tend=8;
cfg.measurement=struct('type','encoder_current','seed',2026092901,'std',zeros(1,14));
s=cfg.scenario;s.name=id;s.report_delay=0;s.events=[];
s.capacity_schedule=[0 80 80 80];s.load_schedule=[0 0;1.8 18000];
if ismember(id,{'C02','C05','C06','C07','C08','C09'})
    mis=pitch.parameters('validation_mismatch');cfg.plant=mis.plant;
end
switch id
    case 'C01'
        s.load_schedule=[0 12000];
    case 'C02'
    case 'C03'
        s.load_schedule=[0 0;1.8 35000;4.5 0];
    case 'C04'
        s.reference_segments=[.3 2.5 3*pi/180;3.2 2.5 -5*pi/180;6 1.7 2*pi/180];
        s.load_schedule=[0 12000];
    case 'C05'
        s.friction_time=2;s.friction_factor=[1 1 5];
    case 'C06'
        s.load_schedule=[0 0;1.8 85000];s.capacity_schedule=[0 80 80 80;2.4 80 80 48];
    case 'C07'
        s.load_schedule=[0 0;1.8 85000];
        s.capacity_schedule=[0 80 80 80;2 80 80 80;3.5 80 80 48;5 80 80 48;6.5 80 80 80];s.capacity_interpolation='linear';
    case 'C08'
        s.load_schedule=[0 0;1.8 85000;2.8 180000;3.4 85000;5 18000];
        s.capacity_schedule=[0 80 80 80;2.4 80 80 48];
    case 'C09'
        s.load_schedule=[0 0;1.8 85000];s.capacity_schedule=[0 80 80 80;2.4 80 80 48];s.report_delay=.02;
        cfg.measurement.std=repmat([1e-4 .03 .03 .03],1,3);
        cfg.measurement.std=[cfg.measurement.std 1e-6 5e-5];
    otherwise,error('coord:case','Unknown case');
end
s.events=unique([s.load_schedule(:,1);s.capacity_schedule(:,1);s.capacity_schedule(:,1)+s.report_delay])';
s.events=s.events(s.events<=cfg.numerics.Tend);cfg.scenario=s;
end
