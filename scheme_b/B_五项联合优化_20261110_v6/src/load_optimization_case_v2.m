function [a,cfg,info]=load_optimization_case_v2(stage,caseid,variant)
% Read immutable raw Csignals and the actual algorithm override receipt.
if nargin<3,variant='';end
assert(~isempty(regexp(caseid,'^[SVWTRQHZ][0-9]{3}$','once')),'Invalid case id');
assert(isempty(variant)||~isempty(regexp(variant,'^[a-zA-Z0-9_]+$','once')),'Invalid variant');
root=fileparts(fileparts(mfilename('fullpath')));work='E:/B_five_optimization_20261110_v6';oldinputs='E:/B_remaining_optimization_20261109_v4/csim/inputs';original=false;build='';
switch stage
 case 'pilot_v6',out='outputs_development';inputs='inputs_development';build='control_build.json';
 case 'pilot_v7',out='v7_pilot_outputs';inputs='inputs_development';build='share_v7_build.json';
 case 'pilot_v8',out='v8_pilot_outputs';inputs='inputs_development';build='near_v8_build.json';
 case 'pilot_v9',out='v9_pilot_outputs';inputs='inputs_development';build='weights_v9_build.json';
 case 'development_v6',out='outputs_extension';inputs='inputs_observed96';build='control_build.json';
 case 'development_v7',out='v7_outputs_extension';inputs='inputs_observed96';build='share_v7_build.json';
 case 'development_v8',out='v8_outputs_extension';inputs='inputs_observed96';build='near_v8_build.json';
 case 'interval80',out='outputs_interval';inputs='inputs_interval_v2';original=true;
 case 'fast96',out='outputs_fast96';inputs=oldinputs;original=true;
 case 'matlab_api1',out='matlab_api_session1';inputs=oldinputs;original=true;
 case 'matlab_api2',out='matlab_api_session2';inputs=oldinputs;original=true;
 otherwise,error('v6reader:Stage','Unknown stage');
end
if original,assert(isempty(variant));name=caseid;else,assert(~isempty(variant));name=[caseid '__' variant];end
if ~startsWith(inputs,'E:'),inputs=fullfile(work,inputs);end
file=fullfile(work,out,[name '.bin']);a=read_csim_output(file);q=load(fullfile(inputs,[caseid '_metadata.mat']),'cfg','job');cfg=q.cfg;
info=struct('raw_file',file,'stage',stage,'case_id',caseid,'variant',variant,'job',q.job,'new_independent_control_unit',false,'calibrated_interval_validated_for_original_actor',original);
if ~isempty(build)
 b=jsondecode(fileread(fullfile(root,'evidence',build)));
 if iscell(b.builds)
  names=cellfun(@(item)item.name,b.builds,'UniformOutput',false);ix=find(strcmp(names,variant),1);assert(~isempty(ix));info.algorithm_override=b.builds{ix};
 else
  ix=find(strcmp({b.builds.name},variant),1);assert(~isempty(ix));info.algorithm_override=b.builds(ix);
 end
end
if original
 c=load_interval_coefficients();a.calibrated_lower=zeros(size(a.monitor));a.calibrated_upper=zeros(size(a.monitor));
 for k=1:size(a.monitor,1)
  [lo,hi]=calibrated_interval(reshape(a.monitor(k,:),3,5),a.packet(k,38),c);a.calibrated_lower(k,:)=lo(:)';a.calibrated_upper(k,:)=hi(:)';
 end
 info.interval_gamma=c.gamma;info.interval_scope=c.scope;
end
end
