function cfg=sample(split,index,nominal_controller,seed_base)
% Same hypothetical parameter ranges as frozen study, new disjoint seeds and event times.
seeds=struct('calibration',3360100,'validation',3360200);
if nargin>=4,seeds.(split)=seed_base;end
assert(isfield(seeds,split));stream=RandStream('mt19937ar','Seed',seeds.(split)+index);
cfg=coord.case_config('C02');cfg.version='week3_hypothetical_v1';cfg.numerics.Tend=6;
nom=pitch.parameters();p=nom.plant;
widths=struct('J',.2,'k',.25,'c',.2,'b',.3,'Rs',.1,'Ld',.05,'Lq',.05,'psi',.03);
for key=fieldnames(widths)'
 p.(key{1})=p.(key{1}).*(1+widths.(key{1})*(2*rand(stream,1,3)-1));
end
p.Jbeta=p.Jbeta*(1+.15*(2*rand(stream)-1));p.bbeta=p.bbeta*(1+.2*(2*rand(stream)-1));
p.Udc=p.Udc*(1+.05*(2*rand(stream)-1));cfg.plant=p;cfg.controller=nominal_controller;
s=cfg.scenario;s.reference_start=round((.15+.2*rand(stream))*1000)/1000;
s.reference_duration=2+.6*rand(stream);s.reference_amplitude=(2+rand(stream))*pi/180;
cls=mod(index-1,4)+1;load=60000+40000*rand(stream);
loadtime=round((1.2+.6*rand(stream))*1000)/1000;
droptime=round((1.8+.4*rand(stream))*1000)/1000;
heavytime=round((2.55+.3*rand(stream))*1000)/1000;
heavyend=heavytime+round((.45+.2*rand(stream))*1000)/1000;
unload=round((4.1+.4*rand(stream))*1000)/1000;
s.load_schedule=[0 0;loadtime load;unload 18000];s.capacity_schedule=[0 80 80 80];s.report_delay=0;
if cls>=2,s.capacity_schedule=[0 80 80 80;droptime 80 80 80*(.5+.2*rand(stream))];end
if cls==3,s.load_schedule=[0 0;loadtime load;heavytime 180000;heavyend load;unload 18000];end
if cls==4,s.report_delay=round((.005+.02*rand(stream))*1e4)/1e4;end
cfg.measurement.seed=seeds.(split)*1000+index;assert(cfg.measurement.seed<2^32);
cfg.measurement.std=[repmat([1e-4 .03 .03 .03],1,3) 1e-6 5e-5]*(.5+rand(stream));
if cls==1,cfg.measurement.std=zeros(1,14);end
s.events=unique([s.reference_start;s.load_schedule(:,1);s.capacity_schedule(:,1);s.capacity_schedule(:,1)+s.report_delay])';
prefix='C';if strcmp(split,'validation'),prefix='V';end
label=sprintf('%s%03d',prefix,index);s.name=label;
cfg.scenario=s;cfg.sample=struct('split',split,'index',index,'class',cls,'seed',seeds.(split)+index);
cfg.method='coordinated_qp';cfg.method_id='dynamic_capacity_ladrc';
cfg.b_source_index=-1;cfg.b_case_id=label;cfg.w3_split=split;cfg.w3_eval_limit_Nm=80000;
pitch.validate_config(cfg);
end

