function res=simulate(cfg,variant,nodes,options)
assert(strcmp(cfg.method,'coordinated_qp')&&cfg.extended);
pitch.validate_config(cfg); p=cfg.plant; P=cfg.controller; n=p.n;
native=~strcmp(variant,'window_cost');
if native,cache=gpredv5b.make_cache(P,nodes,options,variant);end
native_state=zeros(0,1);native_integral=zeros(2,3);monitor_state=zeros(0,1);
dt=cfg.numerics.Ts; count=round(cfg.numerics.Tend/dt); every=round(cfg.numerics.motion_period/dt);
t=(0:count)'*dt; X=zeros(count+1,4*n+2); Ud=zeros(count,n); Uq=Ud; iqref=Ud;
tau=zeros(count+1,n); Te=tau; E=zeros(count+1,1); balance=zeros(count,3);
refrec=zeros(count+1,1); sat=false(count,n); x=zeros(4*n+2,1);
if isfield(cfg,'initial_state'), x=cfg.initial_state; end
s=[]; si=[]; iq=zeros(1,n);
extended=isfield(cfg,'extended')&&cfg.extended;
if extended
    captrue=zeros(count+1,n);capreport=captrue;requested=zeros(count,n);rawUd=requested;rawUq=requested;
    loadrec=zeros(count+1,1);motion=cell(1,ceil(count/every)); mi=0;Y=X;
    stream=RandStream('mt19937ar','Seed',cfg.measurement.seed);
    noise=randn(stream,count+1,14).*cfg.measurement.std;
end
for k=1:count+1
    assert(all(isfinite(x)),'pitch:nonfinite','Nonfinite state at sample %d',k);
    X(k,:)=x'; r=pitch.reference(t(k),cfg.scenario); refrec(k)=r.beta;
    M=cfg.scenario.load_amplitude*(t(k)>=cfg.scenario.load_time);
    if extended
        [p,M,ct,cr]=pitch.scenario_at(t(k),cfg);captrue(k,:)=ct;capreport(k,:)=cr;loadrec(k)=M;
        Y(k,:)=x'+noise(k,:); % Includes terminal measurement; no terminal control update.
    end
    [~,d]=pitch.plant_rhs(t(k),x,zeros(2,n),p,M); tau(k,:)=d.tau; Te(k,:)=d.Te;
    E(k)=pitch.energy(x,p);
    if k==count+1, break; end
    if ~native||mod(k-1,every)==0
    y=pitch.measurements(x,n);if extended,y=pitch.measurements(Y(k,:)',n);end
    end
    if mod(k-1,every)==0
        if strcmp(cfg.method,'coordinated_qp')
            PP=P;
            if isfield(cfg.scenario,'inject_fallback_time')
                PP.force_fallback=abs(t(k)-cfg.scenario.inject_fallback_time)<dt/2;
            end
            full_control_timer=tic;
            if native
            [iq,native_state,packet,monitor_state,mp,md,guard_packet]=gpredv5b.step_frame(Y(k,:)',[r.beta;r.speed],cr,cache,native_state,monitor_state,options.monitor_weight);
            native_online_seconds=toc(full_control_timer);
            di=g1switch.format_diag(packet,cache,variant);di.g4_monitor_predictions=mp;di.g4_monitor_correction=md;di.g4_monitor_weight=options.monitor_weight; % offline trace formatting, no decision/diagnostic calculation deferred
            di.b_full_control_seconds=native_online_seconds;
            di.v5_velocity_before_rad_s=guard_packet(1);di.v5_velocity_after_rad_s=guard_packet(2);di.v5_guard_delta_Nm=guard_packet(3);di.v5_guard_floor_rad_s=guard_packet(4);di.v5_guard_forecast_horizon_s=.03;
            else
            [iq,s,di]=g1e.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options);
            di.b_full_control_seconds=toc(full_control_timer);
            end
        else
            if extended&&isfield(P,'capacity_projection')&&P.capacity_projection
                [iq,s,di]=baselines.projected_step(cfg.method,y,r,cr,P,s,cfg.numerics.motion_period);
            else
                PP=P;if extended,PP.Imax=cr;end
                [iq,s,di]=baselines.step(cfg.method,y,r,PP,s,cfg.numerics.motion_period);
            end
        end
        if extended,mi=mi+1;di.t=t(k);motion{mi}=di;end
    end
    applied=iq;
    if extended,requested(k,:)=iq;applied=max(min(iq,ct),-ct);end
    if native
    [u,native_integral,current_raw,current_saturated]=frozen_msvc_current(Y(k,:)',double(applied(:)),cache.params,native_integral,dt);
    current_saturated=logical(current_saturated);
    else
    [u,si,ci]=pitch.current_controller(y,applied,P,si,dt);current_raw=ci.raw;current_saturated=ci.saturated;
    end
    if extended&&p.Udc~=P.Udc
        % Simulator-side physical bus limit. No true bus value enters controller.
        before=u;factor=min(1,(p.Udc/sqrt(3))./max(hypot(u(1,:),u(2,:)),eps));u=u.*factor;
        if native,native_integral=native_integral+dt*P.Kaw_i*(u-before);else,si.integral=si.integral+dt*P.Kaw_i*(u-before);end % same applied-voltage tracking
        current_saturated=current_saturated|factor<1-1e-12;
    end
    if extended,rawUd(k,:)=current_raw(1,:);rawUq(k,:)=current_raw(2,:);end
    Ud(k,:)=u(1,:); Uq(k,:)=u(2,:); iqref(k,:)=applied; sat(k,:)=current_saturated;
    [~,power]=pitch.plant_rhs(t(k),x,u,p,M);
    balance(k,:)=[power.electrical_power power.loss power.load_power];
    h=dt/cfg.numerics.substeps;
    if isfield(cfg.numerics,'solver')&&strcmp(cfg.numerics.solver,'ode45_reference')
        x=study.reference_interval(x,u,p,M,dt);
    else
    for j=1:cfg.numerics.substeps
        tk=t(k)+(j-1)*h;
        k1=pitch.plant_rhs(tk,x,u,p,M); k2=pitch.plant_rhs(tk+h/2,x+h*k1/2,u,p,M);
        k3=pitch.plant_rhs(tk+h/2,x+h*k2/2,u,p,M); k4=pitch.plant_rhs(tk+h,x+h*k3,u,p,M);
        x=x+h/6*(k1+2*k2+2*k3+k4);
    end
    end
end
res=struct('t',t,'x',X,'beta',X(:,end-1),'beta_dot',X(:,end),'beta_ref',refrec,...
    'tau',tau,'Te',Te,'Ud',Ud,'Uq',Uq,'iq_ref',iqref,'voltage_saturated',sat,...
    'energy',E,'sampled_power',[balance;nan(1,3)],'cfg',cfg,...
    'signal_timing','states/tau at t; input held on following interval, final state has no input');
if extended
    res.capacity_true=captrue;res.capacity_reported=capreport;res.iq_ref_requested=requested;
    res.ud_cmd=rawUd;res.uq_cmd=rawUq;res.measurements=Y;res.motion=[motion{:}];res.load=loadrec;
    res.event_log=cfg.scenario;res.b_variant=variant;res.b_nodes_s=nodes;
    res.b_timing_scope='Instrumented full controller including multi-node diagnostic predictions, not hardware WCET';
    res.capacity_semantics='True local dq reference limit; actual current has electrical transient, never state-clipped';
end
end
