function [iq,state,diagnostics]=step(raw14,reference2,received3,state)
persistent cache verified
if isempty(verified)
 root=fileparts(fileparts(fileparts(mfilename('fullpath'))));interface=jsondecode(fileread(fullfile(root,'evidence/round_20261112_r1/matlab_interface_frozen.json')));
 assert(strcmpi(bfinal.sha256_file(interface.mex),interface.mex_sha256));assert(strcmpi(bfinal.sha256_file(interface.nominal_cache),interface.nominal_cache_sha256));q=load(interface.nominal_cache,'cache');cache=q.cache;addpath(fileparts(interface.mex),'-begin');assert(strcmpi(which(interface.mex_function),interface.mex));verified=true;
end
assert(isa(raw14,'double')&&isreal(raw14)&&numel(raw14)==14&&numel(reference2)==2&&numel(received3)==3);
[iq,state,diagnostics]=b_round20261112_mex(raw14(cache.sensor_order),reference2(:),received3(:),cache.params,cache.model,state);
end
