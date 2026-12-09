function cfg=stress_case(cfg,index,root)
% Named boundary cases remain a separate cohort; no tuning on their outcomes.
spec=jsondecode(fileread(fullfile(root,'config/stress_spec.json')));group=floor((index-1)/4)+1;
nom=pitch.parameters();cfg.scenario.reference_amplitude=spec.reference_amplitude_deg*pi/180;
cfg.scenario.reference_duration=spec.reference_duration_s;cfg.scenario.reference_start=spec.reference_start_s;
if group==1
 cfg.plant.J=nom.plant.J.*[.8 1.2 .8];cfg.plant.k=nom.plant.k.*[.75 1.25 .75];cfg.plant.c=nom.plant.c.*[.8 .8 1.2];
elseif group==2
 cfg.scenario.report_delay=spec.maximum_report_delay_s;cfg.measurement.std=cfg.measurement.std*1.5;
elseif group==3
 cfg.plant.Udc=190;cfg.plant.psi=nom.plant.psi.*[.97 1.03 .97];cfg.plant.Jbeta=nom.plant.Jbeta*.85;
else
 cfg.plant.J=nom.plant.J.*[1.2 .8 1.2];cfg.plant.k=nom.plant.k.*[1.25 .75 1.25];cfg.plant.Jbeta=nom.plant.Jbeta*1.15;
end
loadtime=cfg.scenario.load_schedule(2,1);cfg.scenario.load_schedule=[0 0;loadtime spec.base_load_Nm;2.55 180000;3.20 spec.base_load_Nm;4.1 18000];
cfg.scenario.capacity_schedule=[0 80 80 80;1.8 80 80 40];
cfg.scenario.events=unique([cfg.scenario.reference_start;cfg.scenario.load_schedule(:,1);cfg.scenario.capacity_schedule(:,1);cfg.scenario.capacity_schedule(:,1)+cfg.scenario.report_delay])';
cfg.sample.stress_group=group;cfg.sample.stress_evidence='HYPOTHETICAL_NAMED_BOUNDARY_CASE';pitch.validate_config(cfg);
end
