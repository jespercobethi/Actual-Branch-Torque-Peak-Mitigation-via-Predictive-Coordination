function [iq,state,diagnostics]=step(raw14,reference2,received_capacity3,state)
% Original Mf public nominal controller; no true model or future schedule.
% raw14: theta1,omega1,id1,iq1,...,theta3,omega3,id3,iq3,beta,beta_dot.
% reference2: raw angle [rad], raw speed [rad/s]. Capacity: phase peak A.
persistent cache verified
if isempty(verified)
 root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
 interface=jsondecode(fileread(fullfile(root,'config/final_MATLAB_interface.json')));
 mexspec=jsondecode(fileread(fullfile(root,'evidence/final_mex_build.json')));assert(mexspec.actual_exit_code==0);
 assert(strcmpi(bfinal.sha256_file(mexspec.path),mexspec.sha256),'bfinal:MEXIntegrity','MEX checksum mismatch');
 cachefile=fullfile(root,'config/frozen_nominal_controller_cache.mat');assert(strcmpi(bfinal.sha256_file(cachefile),interface.nominal_cache_sha256),'bfinal:CacheIntegrity','Nominal cache checksum mismatch');
 data=load(cachefile,'cache');cache=data.cache;addpath(fileparts(mexspec.path),'-begin');assert(strcmpi(which('b_final_controller_v25_mex'),mexspec.path));verified=true;
end
assert(isreal(raw14)&&isa(raw14,'double')&&numel(raw14)==14);
assert(isreal(reference2)&&isa(reference2,'double')&&numel(reference2)==2);
assert(isreal(received_capacity3)&&isa(received_capacity3,'double')&&numel(received_capacity3)==3);
[iq,state,diagnostics]=b_final_controller_v25_mex(raw14(cache.sensor_order),reference2(:),received_capacity3(:),cache.params,cache.model,state);
end
