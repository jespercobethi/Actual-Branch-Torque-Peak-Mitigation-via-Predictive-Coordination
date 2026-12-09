function cfg=sample(split,index)
% All ranges are explicit hypothetical sensitivities, not manufacturing data.
seeds=struct('train',930100,'validation',930200,'pilot',930300,'test',930400);
assert(isfield(seeds,split));stream=RandStream('mt19937ar','Seed',seeds.(split)+index);
cfg=coord.case_config('C02');cfg.version='synthetic_pitch_v1_sensitivity_v2';
cfg.numerics.Tend=6;cfg.scenario.name=sprintf('%s_%03d',split,index);
p=cfg.plant;nom=pitch.parameters();p=nom.plant;
for key={'J','k','c','b','Rs','Ld','Lq','psi'}
    widths=struct('J',.2,'k',.25,'c',.2,'b',.3,'Rs',.1,'Ld',.05,'Lq',.05,'psi',.03);
    p.(key{1})=p.(key{1}).*(1+widths.(key{1})*(2*rand(stream,1,3)-1));
end
p.Jbeta=p.Jbeta*(1+.15*(2*rand(stream)-1));p.bbeta=p.bbeta*(1+.2*(2*rand(stream)-1));
p.Udc=p.Udc*(1+.05*(2*rand(stream)-1));cfg.plant=p;
s=cfg.scenario;s.reference_start=.2;s.reference_duration=2+rand(stream)*.6;
s.reference_amplitude=(2+rand(stream))*pi/180;
class=mod(index-1,4)+1;load=60000+40000*rand(stream);
s.load_schedule=[0 0;1.5 load;4.3 18000];s.capacity_schedule=[0 80 80 80];s.report_delay=0;
if class>=2,s.capacity_schedule=[0 80 80 80;2 80 80 80*(.5+.2*rand(stream))];end
if class==3,s.load_schedule=[0 0;1.5 load;2.7 180000;3.25 load;4.3 18000];end
if class==4,s.report_delay=round((.005+.02*rand(stream))*1e4)/1e4;end
cfg.measurement.seed=seeds.(split)*1000+index;
cfg.measurement.std=[repmat([1e-4 .03 .03 .03],1,3) 1e-6 5e-5]*(.5+rand(stream));
if class==1,cfg.measurement.std=zeros(1,14);end
s.events=unique([s.load_schedule(:,1);s.capacity_schedule(:,1);s.capacity_schedule(:,1)+s.report_delay])';
cfg.scenario=s;cfg.sample=struct('split',split,'index',index,'class',class,'seed',seeds.(split)+index);
end
