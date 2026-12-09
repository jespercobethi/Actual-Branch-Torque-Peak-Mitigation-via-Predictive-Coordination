function [iq,state,diagnostics]=step(raw14,reference2,received3,state)
persistent cache verified
if isempty(verified)
 root=fileparts(fileparts(fileparts(mfilename('fullpath'))));interface=jsondecode(fileread(fullfile(root,'evidence/g1_reverse_repair_20261112_v36/matlab_interface_frozen.json')));
 assert(strcmpi(g1v37.sha256_file(interface.mex),interface.mex_sha256));assert(strcmpi(g1v37.sha256_file(interface.nominal_cache),interface.nominal_cache_sha256));q=load(interface.nominal_cache,'cache');cache=q.cache;addpath(fileparts(interface.mex),'-begin');assert(strcmpi(which(interface.mex_function),interface.mex));verified=true;
end
assert(isa(raw14,'double')&&isreal(raw14)&&numel(raw14)==14&&numel(reference2)==2&&numel(received3)==3);
[iq,state,diagnostics]=g1_v37_actor_mex(raw14(cache.sensor_order),reference2(:),received3(:),cache.params,cache.model,state);
end
