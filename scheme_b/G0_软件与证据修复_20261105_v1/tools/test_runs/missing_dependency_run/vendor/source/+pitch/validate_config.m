function validate_config(cfg)
p=cfg.plant; n=p.n;
assert(n==3,'pitch:n','Current benchmark explicitly supports three motors');
for f={'Rs','Ld','Lq','psi','J','N','k','Imax'}
    v=p.(f{1}); assert(numel(v)==n&&all(isfinite(v)&v>0),'pitch:parameter','Invalid %s',f{1});
end
assert(all(p.c>=0)&all(p.b>=0)&p.bbeta>=0&&p.Jbeta>0,'pitch:damping','Invalid mechanics');
Ts=cfg.numerics.Ts; dt=cfg.numerics.motion_period; T=cfg.numerics.Tend;
assert(Ts>0&&dt>=Ts&&abs(dt/Ts-round(dt/Ts))<1e-8,'pitch:sample','Motion grid mismatch');
assert(T>0&&abs(T/Ts-round(T/Ts))<1e-8,'pitch:sample','End grid mismatch');
assert(cfg.numerics.substeps>=1&&mod(cfg.numerics.substeps,1)==0,'pitch:substep','Bad substeps');
assert(all(abs(cfg.scenario.events/Ts-round(cfg.scenario.events/Ts))<1e-8),'pitch:event','Events must align');
assert(ismember(cfg.method,{'master_torque_pi','legacy_v2_adapted','equal_torque_pi','coordinated_qp'}),'pitch:method','Unknown controller');
end
