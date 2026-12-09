function report=compare_replay(rNew,rOld,cfg,Tend,mNew,mOld)
%COMPARE_REPLAY Verify a complete frozen trajectory, never finite-only replay.
% Metrics are supplied by the caller after independently evaluating both raws.
% A missing reference is NOT_VERIFIED, with NaN errors (not a zero difference).
tol=struct('time',1e-12,'state',1e-9,'tau',1e-6,'angle',1e-9,'share',1e-6);
checks=struct('name',{},'pass',{},'value',{},'criterion',{});
report=struct('ok',false,'status','NOT_VERIFIED','state_err',NaN,'tau_err',NaN,...
    'time_err',NaN,'angle_metric_err',NaN,'share_metric_err',NaN,...
    'duration_s',NaN,'reference_duration_s',NaN,'finite',false,...
    'config_ok',false,'time_grid_ok',false,'duration_ok',false,...
    'state_ok',false,'tau_ok',false,'metrics_ok',false,'tolerances',tol,'checks',checks);
rawFields={'t','x','tau','cfg'};
oldPresent=isstruct(rOld)&&isscalar(rOld)&&all(isfield(rOld,rawFields));
newPresent=isstruct(rNew)&&isscalar(rNew)&&all(isfield(rNew,rawFields));
check('reference_raw_available',oldPresent,double(oldPresent),'full frozen t/x/tau/cfg reference exists');
check('new_raw_available',newPresent,double(newPresent),'full regenerated t/x/tau/cfg exists');
if ~oldPresent||~newPresent
    report.checks=checks;return;
end
report.status='FAIL';
cfgPresent=isstruct(cfg)&&isscalar(cfg)&&isfield(cfg,'numerics')&&...
    all(isfield(cfg.numerics,{'Ts','Tend'}))&&isfield(cfg,'plant')&&isfield(cfg.plant,'n');
report.config_ok=cfgPresent&&isequal(rNew.cfg,cfg)&&isequal(rOld.cfg,cfg);
check('frozen_configuration_equal',report.config_ok,double(report.config_ok),'new and reference full cfg equal the selected frozen job');
dataFinite=isnumeric(rNew.t)&&isnumeric(rOld.t)&&isnumeric(rNew.x)&&isnumeric(rOld.x)&&...
    isnumeric(rNew.tau)&&isnumeric(rOld.tau)&&~isempty(rNew.t)&&~isempty(rOld.t)&&...
    all(isfinite(rNew.t(:)))&&all(isfinite(rOld.t(:)))&&...
    all(isfinite(rNew.x(:)))&&all(isfinite(rOld.x(:)))&&...
    all(isfinite(rNew.tau(:)))&&all(isfinite(rOld.tau(:)));
metricFields={'angle_rmse_deg','capacity_share_rms_Nm'};
metricPresent=isstruct(mNew)&&isscalar(mNew)&&isstruct(mOld)&&isscalar(mOld)&&...
    all(isfield(mNew,metricFields))&&all(isfield(mOld,metricFields));
metricFinite=metricPresent;
if metricPresent
    for k=1:numel(metricFields)
        a=mNew.(metricFields{k});b=mOld.(metricFields{k});
        metricFinite=metricFinite&&isnumeric(a)&&isscalar(a)&&isfinite(a)&&...
            isnumeric(b)&&isscalar(b)&&isfinite(b);
    end
end
report.finite=dataFinite&&metricFinite;
check('raw_and_primary_metrics_finite',report.finite,double(report.finite),'both complete raw arrays and both primary metrics are finite');
newShape=iscolumn(rNew.t)&&ismatrix(rNew.x)&&ismatrix(rNew.tau)&&...
    size(rNew.x,1)==numel(rNew.t)&&size(rNew.tau,1)==numel(rNew.t);
oldShape=iscolumn(rOld.t)&&ismatrix(rOld.x)&&ismatrix(rOld.tau)&&...
    size(rOld.x,1)==numel(rOld.t)&&size(rOld.tau,1)==numel(rOld.t);
shapeOK=newShape&&oldShape&&isequal(size(rNew.x),size(rOld.x))&&...
    isequal(size(rNew.tau),size(rOld.tau))&&isequal(size(rNew.t),size(rOld.t));
if cfgPresent
    shapeOK=shapeOK&&size(rNew.x,2)==4*cfg.plant.n+2&&size(rNew.tau,2)==cfg.plant.n;
else
    shapeOK=false;
end
check('complete_array_shapes_equal',shapeOK,double(shapeOK),'entire t/x/tau arrays have equal sizes and expected plant widths');
if dataFinite&&~isempty(rNew.t)&&~isempty(rOld.t)
    report.duration_s=rNew.t(end)-rNew.t(1);
    report.reference_duration_s=rOld.t(end)-rOld.t(1);
end
validTarget=isnumeric(Tend)&&isscalar(Tend)&&isfinite(Tend)&&Tend>0;
validNumerics=cfgPresent&&isnumeric(cfg.numerics.Ts)&&isscalar(cfg.numerics.Ts)&&...
    isfinite(cfg.numerics.Ts)&&cfg.numerics.Ts>0&&isnumeric(cfg.numerics.Tend)&&...
    isscalar(cfg.numerics.Tend)&&isfinite(cfg.numerics.Tend);
report.duration_ok=validTarget&&validNumerics&&dataFinite&&...
    abs(cfg.numerics.Tend-Tend)<=tol.time&&...
    abs(rNew.t(1))<=tol.time&&abs(rOld.t(1))<=tol.time&&...
    abs(report.duration_s-Tend)<=tol.time&&abs(report.reference_duration_s-Tend)<=tol.time;
check('requested_full_duration_verified',report.duration_ok,report.duration_s,'cfg Tend and both actual durations equal requested Tend; both start at t=0');
if shapeOK&&dataFinite&&validTarget&&validNumerics
    report.time_err=max(abs(rNew.t-rOld.t));
    count=round(Tend/cfg.numerics.Ts);grid=(0:count)'*cfg.numerics.Ts;
    report.time_grid_ok=numel(rNew.t)==numel(grid)&&...
        report.time_err<=tol.time&&max(abs(rNew.t-grid))<=tol.time&&...
        max(abs(rOld.t-grid))<=tol.time&&all(diff(rNew.t)>0)&&all(diff(rOld.t)>0);
    report.state_err=max(abs(rNew.x(:)-rOld.x(:)));
    report.tau_err=max(abs(rNew.tau(:)-rOld.tau(:)));
end
check('complete_time_grid_equal',report.time_grid_ok,report.time_err,'all saved times match each other and the complete frozen Ts grid within 1e-12 s');
report.state_ok=shapeOK&&dataFinite&&isfinite(report.state_err)&&report.state_err<=tol.state;
report.tau_ok=shapeOK&&dataFinite&&isfinite(report.tau_err)&&report.tau_err<=tol.tau;
check('complete_state_within_tolerance',report.state_ok,report.state_err,'all state samples max absolute error <=1e-9');
check('actual_branch_torque_within_tolerance',report.tau_ok,report.tau_err,'all actual branch torque samples max absolute error <=1e-6 Nm');
metricIdentity=true;
if metricPresent&&cfgPresent&&isfield(cfg,'method_id')&&isfield(cfg,'scenario')&&isfield(cfg.scenario,'name')
    for key={'case_id','method_id'}
        if isfield(mNew,key{1})||isfield(mOld,key{1})
            expected=cfg.method_id;if strcmp(key{1},'case_id'),expected=cfg.scenario.name;end
            metricIdentity=metricIdentity&&isfield(mNew,key{1})&&isfield(mOld,key{1})&&...
                strcmp(mNew.(key{1}),expected)&&strcmp(mOld.(key{1}),expected);
        end
    end
end
if metricFinite
    report.angle_metric_err=abs(mNew.angle_rmse_deg-mOld.angle_rmse_deg);
    report.share_metric_err=abs(mNew.capacity_share_rms_Nm-mOld.capacity_share_rms_Nm);
end
report.metrics_ok=metricFinite&&metricIdentity&&...
    report.angle_metric_err<=tol.angle&&report.share_metric_err<=tol.share;
check('primary_metrics_and_identity_equal',report.metrics_ok,max([report.angle_metric_err,report.share_metric_err]),...
    'angle error <=1e-9 deg and share error <=1e-6 Nm; case/method identities match frozen cfg');
report.ok=all([checks.pass]);
if report.ok,report.status='PASS';end
report.checks=checks;
    function check(name,pass,value,criterion)
        checks(end+1)=struct('name',name,'pass',logical(pass),'value',value,'criterion',criterion);
    end
end
