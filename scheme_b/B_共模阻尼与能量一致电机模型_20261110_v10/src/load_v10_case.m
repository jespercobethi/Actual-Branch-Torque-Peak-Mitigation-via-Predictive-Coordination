function [a,cfg,info]=load_v10_case(stage,caseid,variant)
if nargin<3,variant='';end
assert(~isempty(regexp(caseid,'^[SVWTRQHZ][0-9]{3}$','once')),'Invalid case id');assert(isempty(variant)||~isempty(regexp(variant,'^[a-zA-Z0-9_]+$','once')),'Invalid variant');
work='E:/B_commonmode_energy_model_20261110_v10';root=fileparts(fileparts(mfilename('fullpath')));original=false;cached=false;
switch stage
 case 'modal_pilot',folder='pilot';build='modal_build.json';
 case 'modal_development',folder='extension';build='modal_build.json';
 case 'lead_pilot',folder='lead_pilot';build='lead_build.json';
 case 'lead_development',folder='lead_extension';build='lead_build.json';
 case 'production',folder='merged';original=true;
 case 'cached_history',folder='merged_cached';original=true;cached=true;
 case 'MATLAB1',folder='matlab_merged_v2_1';original=true;
 case 'MATLAB2',folder='matlab_merged_v2_2';original=true;
 otherwise,error('v10:Stage','Unknown stage');
end
if original
 assert(isempty(variant));a=read_b10_output(fullfile(work,folder,[caseid '.bin']));[scope,outside,unknown]=forecast_scope_status(a.domain_code);a.empirical_scope_code=scope;
 inputs='E:/B_remaining_optimization_20261109_v4/csim/inputs';if any(caseid(1)=='HZ'),inputs='E:/B_five_optimization_20261110_v6/inputs_interval_v2';end
else
 assert(~isempty(variant));a=read_legacy_output(fullfile(work,folder,[caseid '__' variant '.bin']));inputs='E:/B_five_optimization_20261110_v6/inputs_observed96';
end
q=load(fullfile(inputs,[caseid '_metadata.mat']),'cfg','job');cfg=q.cfg;info=struct('stage',stage,'case_id',caseid,'variant',variant,'job',q.job,'new_independent_control_unit',false,'production_actor_original',original,'cached_timer_rejected',cached,'calibrated_interval_accepted_for_this_actor',original);
if original
 info.confirmed_domain_exit_periods=sum(outside);info.unknown_periods=sum(unknown);info.domain0_is_not_safety_certification=true;
else
 b=jsondecode(fileread(fullfile(root,'evidence',build)));if iscell(b.builds),names=cellfun(@(s)s.name,b.builds,'UniformOutput',false);k=find(strcmp(names,variant),1);assert(~isempty(k));info.algorithm=b.builds{k};else,k=find(strcmp({b.builds.name},variant),1);assert(~isempty(k));info.algorithm=b.builds(k);end
end
end
