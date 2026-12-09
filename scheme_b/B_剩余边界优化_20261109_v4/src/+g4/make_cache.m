function cache=make_cache(P,h,o,variant)
% Fixed nominal parameters/propagators only. Never reads a plant or schedule.
assert(strcmp(variant,'modal_credit'));index=2;
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
schema=jsondecode(fileread(fullfile(root,'config/g4_layout.json')));
nodes=g1fast.prepare_nodes(P,h);assert(numel(h)==5&&P.n==3);
assert(max(abs(P.Kt-1.5*P.p*P.psi))<1e-12,'g1native:parameterGroup','Nominal torque constant inconsistent');
J=P.Jbeta+sum(P.J.*P.N.^2);mm=sum(P.J.*P.N.^2);
wn=sqrt(sum(P.k)*(1/mm+1/P.Jbeta));zeta=sum(P.c)*(1/mm+1/P.Jbeta)/(2*wn);
dt=.001;
derived=struct('DT',dt,'JEQ',J,'SCALE',max(1,max(P.N.*P.Kt.*P.Imax)),...
 'ALPHA_OBS',exp(-P.observer_bandwidth*dt),'MOM_GAIN',-expm1(-P.observer_bandwidth*dt)/dt,...
 'ALPHA_LOAD',exp(-o.blade_load_bandwidth(index)*dt),'BETA_WINDOW',max(1,round(o.blade_window_s(index)/dt)),...
 'SHAPE_DELAY',max(1,round(o.modal_delay_scale*pi/(wn*sqrt(1-zeta^2))/dt)),'SHAPE_K',exp(-zeta*pi/sqrt(1-zeta^2)),...
 'NEGATIVE_CREDIT',J*o.credit_deficit_deg_s*pi/180,'RESERVE_NMS',J*o.credit_reserve_speed_deg_s*pi/180,'GUARD_REVERSE_RAD',o.guard.reverse_speed_deg_s*pi/180,'NODES',numel(h));
params=[];
for i=1:numel(schema.parameters)
 f=schema.parameters(i);parts=strsplit(f.source,'.');
 switch parts{1},case 'P',v=P;case 'o',v=o;case 'derived',v=derived;otherwise,error('g1native:schema','Invalid parameter source');end
 for j=2:numel(parts),assert(isstruct(v)&&isfield(v,parts{j}));v=v.(parts{j});end
 assert(numel(v)==f.count&&all(isfinite(double(v(:)))),'g1native:schema','Parameter size/value mismatch');params=[params;double(v(:))]; %#ok<AGROW>
end
dg=struct();for i=1:numel(schema.diagnostic_layout),f=schema.diagnostic_layout(i);dg.(f.name)=f.start+(1:f.count);end
model=[nodes.free_tau(:);nodes.free_velocity(:);nodes.load_tau(:);nodes.load_velocity(:);nodes.Btau(:);nodes.Bvel(:)];
cache=struct('params',params,'model',model,'diag',dg,'nominal_parameters',P,'variant',variant,'nodes_s',h(:)',...
 'output_limit_Nm',o.limit_Nm,'vector_tolerance_Nm',o.diagnostics.vector_tolerance_Nm,'total_tolerance_Nm',o.diagnostics.total_tolerance_Nm,...
 'sensor_order',[1 5 9 2 6 10 3 7 11 4 8 12 13 14],...
 'schema_signature',bweek4.sha256_file(fullfile(root,'config/g4_layout.json')));
end
