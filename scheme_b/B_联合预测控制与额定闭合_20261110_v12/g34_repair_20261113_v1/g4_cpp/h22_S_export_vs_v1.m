function h22_S_export_vs_v1(tag)
assert(batchStartupOptionUsed && usejava('jvm'),'Use the declared JVM batch entry');
assert(~isempty(regexp(tag,'^[A-Za-z0-9_]+$','once')),'Invalid output tag');
work='E:/B_G34_20261113_v1/g4_cpp';
normalize=@(path) regexprep(strrep(path,char(92),'/'),'/+$','');
assert(strcmpi(normalize(tempdir),[work '/_temp']),'Unexpected MATLAB temporary folder');
assert(strcmpi(normalize(prefdir),[work '/_matlabprefs/' tag]),'Unexpected MATLAB preferences');
export_stage('validation',tag);
export_stage('stress',tag);
accept=fullfile(work,'tasks',[tag '_audit_ok.flag']); reject=fullfile(work,'tasks',[tag '_audit_failed.flag']);
timer=tic;
while ~isfile(accept)
    assert(~isfile(reject),'Independent task audit failed');
    assert(toc(timer)<300,'Independent task audit timed out');
    pause(.25);
end
fprintf('H22_VS_EXPORT_AUDITED_RETURN\n');
end

function export_stage(stage,tag)
% Registered V and S exogenous profiles for the frozen H22 comparison.
assert(any(strcmp(stage,{'validation','stress'})),'Stage must match the independent seed registration');
assert(~isempty(regexp(tag,'^[A-Za-z0-9_]+$','once')),'Invalid output tag');
here=fileparts(mfilename('fullpath'));d34=fileparts(here);root=fileparts(d34);parent=fileparts(root);
work='E:/B_G34_20261113_v1/g4_cpp';
protocolpath=fullfile(d34,'g4_experiment_protocol_root_v2.json');
seedpath=fullfile(root,'evidence/g34_repair_20261113_v1/g4_new_seed_registration_root_v1.json');
protocol=jsondecode(fileread(protocolpath));assert(isfile(seedpath));
entries=protocol.random_seeds;entry=entries(strcmp({entries.stage},stage));assert(isscalar(entry));
count=entry.count;seedbase=entry.base;
if strcmp(stage,'validation'),prefix='V';assert(count==80&&seedbase==3403100);T=protocol.temperatures.validation_C;
else,prefix='S';assert(count==16&&seedbase==3404100);T=protocol.temperatures.stress_C;end
assert(isscalar(T)&&any(T==[40 100])&&seedbase*1000+count<2^32);
g1=fullfile(parent,'G1_控制性能修复_20261109_v3');old=fullfile(parent,'B_剩余边界优化_20261109_v4');
addpath(fullfile(g1,'src'));setup_g1();addpath(fullfile(old,'src'));
assert(startsWith(which('bweek3.sample'),[fullfile(g1,'source_g0') filesep],'IgnoreCase',true));
base=coord.case_config('C02');reference_original=pitch.parameters();P0=reference_original.plant;
destination=fullfile(work,'tasks',[stage '_' tag]);assert(~isfolder(destination),'Refuse overwrite');mkdir(destination);
sourcepaths={ [mfilename('fullpath') '.m'],which('bweek3.sample'),which('coord.case_config'),...
    which('pitch.parameters'),which('pitch.reference'),which('pitch.scenario_at')};
sources=cellfun(@(path)struct('path',path),sourcepaths,'UniformOutput',false);
receipts={};
for index=1:count
    % Preserve the complete original RandStream draw order. Sampled magnetic
    % Ld/Lq/psi are deliberately discarded, never copied into a field map.
    cfg=bweek3.sample('validation',index,base.controller,seedbase);
    expected=entry.cases(index);assert(cfg.sample.seed==expected.plant_seed&&cfg.measurement.seed==expected.noise_seed);
    cls=mod(index-1,4)+1;assert(cls==cfg.sample.class&&cls==expected.original_class);
    dt=cfg.numerics.Ts;n=round(cfg.numerics.Tend/dt)+1;every=round(cfg.numerics.motion_period/dt);no=(n-1)/every;
    assert(n==60001&&every==10&&dt==.0001&&cfg.numerics.Tend==6&&cfg.numerics.substeps==1);
    time=(0:n-1)'*dt;s=cfg.scenario;
    assert(~isfield(s,'reference_segments'));
    v=(time-s.reference_start)/s.reference_duration;q=min(max(v,0),1);
    reference=s.reference_amplitude*(10*q.^3-15*q.^4+6*q.^5);
    speedall=s.reference_amplitude/s.reference_duration*(30*q.^2-60*q.^3+30*q.^4);speedall(v<=0|v>=1)=0;
    speed=speedall(1:every:n-1);
    load=held(s.load_schedule,time);truecap=held(s.capacity_schedule,time);
    received=held(s.capacity_schedule,max(0,time-s.report_delay));
    friction=repmat(cfg.plant.b,n,1);
    if isfield(s,'friction_time'),mask=time>=s.friction_time;friction(mask,:)=friction(mask,:).*s.friction_factor;end
    friction_ratio=friction./P0.b;
    stream=RandStream('mt19937ar','Seed',cfg.measurement.seed);
    noise=randn(stream,n,14).*cfg.measurement.std;
    x0=zeros(14,1);if isfield(cfg,'initial_state'),x0=cfg.initial_state;end
    check=unique([1;n;(1:2500:n)';1+round(s.events(:)/dt);round(s.events(:)/dt);2+round(s.events(:)/dt)]);
    check=check(check>=1&check<=n);maxreference=0;
    for k=check(:)'
        r=pitch.reference(time(k),s);[pp,M,ct,cr]=pitch.scenario_at(time(k),cfg);
        maxreference=max(maxreference,max(abs([reference(k)-r.beta speedall(k)-r.speed])));
        assert(maxreference<1e-13&&abs(M-load(k))<1e-9&&max(abs(ct-truecap(k,:)))<1e-10&&max(abs(cr-received(k,:)))<1e-10);
        assert(max(abs(pp.b./P0.b-friction_ratio(k,:)))<1e-12);
    end
    label=sprintf('%s%03d',prefix,index);path=fullfile(destination,[label '.bin']);assert(~isfile(path));
    fid=fopen(path,'w','ieee-le');assert(fid>=0);cleanup=onCleanup(@()fclose(fid));
    fwrite(fid,uint8('G4TASK01'),'uint8');fwrite(fid,uint32([n no cfg.numerics.substeps index cls]),'uint32');fwrite(fid,dt,'double');
    for value={x0,time,reference,speed,noise,load,truecap,received,friction_ratio},fwrite(fid,double(value{1}),'double');end
    clear cleanup;
    info=dir(path);assert(info.bytes==36+8*(14+26*n+no),'Binary layout/size mismatch');
    ratio=struct('R20',cfg.plant.Rs./P0.Rs,'rotor_J',cfg.plant.J./P0.J,'k',cfg.plant.k./P0.k,...
        'c',cfg.plant.c./P0.c,'b_initial',cfg.plant.b./P0.b,'Jbeta',cfg.plant.Jbeta/P0.Jbeta,...
        'bbeta',cfg.plant.bbeta/P0.bbeta,'bus',cfg.plant.Udc/P0.Udc);
    row=struct('case_id',label,'stage',stage,'index',index,'source_class',cls,'original_predeclared_heavy',cls==3,...
        'plant_seed',cfg.sample.seed,'noise_seed',cfg.measurement.seed,'temperature_scenarios_C',T,'path',path,...
        'bytes',info.bytes,'transferred_ratios',ratio,...
        'friction_ratio_is_time_profile',true,'sampled_Ld_Lq_psi_discarded',true,...
        'magnetic_manufacturing_uncertainty_validated',false,'original_RNG_draw_order_preserved',true,...
        'maximum_vector_reference_difference',maxreference,'scenario',s,...
        'controller_or_motor_outcomes_generated',false,'formal_G4_pass',false);
    write_utf8(fullfile(destination,[label '_draft.json']),row);receipts{end+1}=row; %#ok<AGROW>
    fprintf('G4_PRIVATE_PROFILE_EXPORTED %s %d/%d\n',label,index,count);
end
manifest=struct('schema','B_H22_PRIVATE_EXOGENOUS_VS_DRAFT_V1','stage',stage,'tag',tag,'cases',{receipts},...
    'count',count,'protocol_path',protocolpath,'tempdir',tempdir,'prefdir',prefdir,'release',version('-release'),...
    'seed_registration_path',seedpath,'sources',{sources},...
    'byte_order','little endian','matrix_order','MATLAB column major',...
    'binary_header','G4TASK01,uint32[n,no,substeps,index,source_class],double dt',...
    'binary_double_arrays','x0[14],time[n],reference[n],speed[no],noise[n,14],load[n],truecap[n,3],received[n,3],friction_ratio[n,3]',...
    'task_physics','6s, 0.1ms physical and 1ms outer; one independent exogenous profile at its registered stage temperature',...
    'transferred_uncertainty','paired R20/J/k/c/b/Jbeta/bbeta/bus ratios; deterministic accepted coenergy map',...
    'formal_V_or_S_generated',true,'new_motor_selected_from_control_performance',false,'G4_pass',false);
write_utf8(fullfile(destination,'matlab_draft_manifest.json'),manifest);
fprintf('H22_VS_EXPORT_COMPLETE %s %d\n',stage,count);
end

function value=held(table,time)
value=repmat(table(1,2:end),numel(time),1);
for j=2:size(table,1),mask=time>=table(j,1);value(mask,:)=repmat(table(j,2:end),sum(mask),1);end
end

function write_utf8(path,value)
fid=fopen(path,'w'); assert(fid>=0); cleanup=onCleanup(@()fclose(fid));
fwrite(fid,unicode2native(jsonencode(value),'UTF-8'),'uint8');
end
