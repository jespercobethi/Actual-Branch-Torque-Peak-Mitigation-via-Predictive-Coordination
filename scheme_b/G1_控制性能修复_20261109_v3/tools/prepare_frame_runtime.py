from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=(ROOT/'source_g0/matlab/+bweek4/simulate.m').read_text(encoding='utf-8-sig')
s=s.replace('pitch.validate_config(cfg); p=cfg.plant; P=cfg.controller; n=p.n;',"pitch.validate_config(cfg); p=cfg.plant; P=cfg.controller; n=p.n;\nnative=~strcmp(variant,'window_cost');\nif native,cache=g1native.make_cache(P,nodes,options,variant);end\nnative_state=zeros(0,1);native_integral=zeros(2,3);")
old="y=pitch.measurements(x,n);\n    if extended,y=pitch.measurements(Y(k,:)',n);end"
assert old in s
s=s.replace(old,"if ~native||mod(k-1,every)==0\n    y=pitch.measurements(x,n);if extended,y=pitch.measurements(Y(k,:)',n);end\n    end")
old="[iq,s,di]=bweek4.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options);\n            di.b_full_control_seconds=toc(full_control_timer);"
assert old in s
s=s.replace(old,"""if native
            [iq,native_state,packet]=g1native.step_frame(Y(k,:)',[r.beta;r.speed],cr,cache,native_state);
            native_online_seconds=toc(full_control_timer);
            di=g1native.format_diag(packet,cache,variant); % offline trace formatting, no decision/diagnostic calculation deferred
            di.b_full_control_seconds=native_online_seconds;
            else
            [iq,s,di]=g1e.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options);
            di.b_full_control_seconds=toc(full_control_timer);
            end""")
old='[u,si,ci]=pitch.current_controller(y,applied,P,si,dt);'
assert old in s
s=s.replace(old,"""if native
    [u,native_integral,current_raw,current_saturated]=g1_current_mex(Y(k,:)',double(applied(:)),cache.params,native_integral,dt);
    current_saturated=logical(current_saturated);
    else
    [u,si,ci]=pitch.current_controller(y,applied,P,si,dt);current_raw=ci.raw;current_saturated=ci.saturated;
    end""")
s=s.replace('si.integral=si.integral+dt*P.Kaw_i*(u-before); % measured/applied voltage tracking',"if native,native_integral=native_integral+dt*P.Kaw_i*(u-before);else,si.integral=si.integral+dt*P.Kaw_i*(u-before);end % same applied-voltage tracking")
s=s.replace('ci.saturated=ci.saturated|factor<1-1e-12;','current_saturated=current_saturated|factor<1-1e-12;')
s=s.replace('ci.raw(1,:)','current_raw(1,:)').replace('ci.raw(2,:)','current_raw(2,:)').replace('sat(k,:)=ci.saturated;','sat(k,:)=current_saturated;')
(ROOT/'src/+g1native/simulate.m').write_text(s,encoding='utf-8')
old=(ROOT/'tests/benchmark_full_native.m').read_text(encoding='utf-8')
s=old.replace('benchmark_full_native(root,protocolfile,variant)','benchmark_native_frame(root,protocolfile,variant)',1)
s=s.replace("'reports/full_native_latency_10000.csv'","'reports/native_frame_latency_10000.csv'").replace("'evidence/full_native_latency_10000.json'","'evidence/native_frame_latency_10000.json'")
s=s.replace("'MEASURED_FULL_NATIVE_CONTROL_STACK_LATENCY'","'MEASURED_NATIVE_FRAME_CONTROL_STACK_LATENCY'")
s=s.replace("'Input assembly, original reference evaluation, all outer control/online diagnostics, plus ten sequential 100us current-PI computations per 1ms block'","'Raw sensor-frame assembly, original reference, full native decisions plus complete numeric diagnostic packet, and ten chronological raw-frame current PI updates. Only text/legacy-struct logger presentation is offline.'")
start=s.index('P=r.cfg.controller;P.g1_native_cache=');end=s.index('outer=zeros(count,1);',start)
s=s[:start]+"P=r.cfg.controller;cache=g1native.make_cache(P,h,o,variant);state=zeros(0,1);integral=zeros(2,3);\n"+s[end:]
start=s.index(' y=pitch.measurements(r.measurements(ix,:)');end=s.index(' whole=toc(timer)',start)
s=s[:start]+""" frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
 [~,state,packet]=g1native.step_frame(frame,[ref.beta;ref.speed],reported,cache,state); %#ok<NASGU>
 elapsed=toc(timer)*1000;
 for q=0:9
  frame=r.measurements(ix+q,:)';
  [~,integral,raw,saturated]=g1_current_mex(frame,r.iq_ref(ix+q,:)',cache.params,integral,r.cfg.numerics.Ts); %#ok<NASGU>
 end
"""+s[end:]
(ROOT/'tests/benchmark_native_frame.m').write_text(s,encoding='utf-8')
print('numeric online runtime and actual simulator now use the same raw-frame interfaces')
