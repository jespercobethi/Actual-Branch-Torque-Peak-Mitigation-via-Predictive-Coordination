function [signature,payload]=contract_signature(p)
required={'raw_error_deg','reverse_speed_deg_s','load_utilization_max','max_fraction_of_base_total_change','nominal_common_velocity_degradation_deg_s','monitor_inflation'};
assert(all(isfield(p.guard,required)),'bweek4:guardContract','Missing guard configuration');
values=struct2cell(p.guard);assert(all(cellfun(@(v)isnumeric(v)&&isscalar(v)&&isfinite(v)&&v>=0,values)));
assert(p.guard.load_utilization_max>0&&p.guard.max_fraction_of_base_total_change<=1&&p.guard.monitor_inflation>=1);
assert(isfield(p,'empirical_margin_inflation')&&p.empirical_margin_inflation>=1);
payload=struct('schema','G0_guard_calibration_v1','guard',orderfields(p.guard),'nodes_s',p.nodes_s(:)',...
 'empirical_margin_inflation',p.empirical_margin_inflation);
bytes=unicode2native(jsonencode(payload),'UTF-8');engine=System.Security.Cryptography.SHA256.Create();cleanup=onCleanup(@()engine.Dispose());
signature=lower(reshape(dec2hex(uint8(engine.ComputeHash(uint8(bytes))),2)',1,[]));
end
