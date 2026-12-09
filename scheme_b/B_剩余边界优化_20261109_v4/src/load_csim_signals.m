function [r,cache,job]=load_csim_signals(caseid,expand_motion)
% Read canonical Csignals. Expand legacy logger structs only for a chosen case.
if nargin<2,expand_motion=false;end
root=fileparts(fileparts(mfilename('fullpath')));assert(~isempty(regexp(caseid,'^[WTRQ][0-9]{3}$','once')));
q=load(fullfile(root,'results/csim_numeric_v2',[caseid '.mat']));r=q.r;cache=q.cache;job=q.job;
for name={'t','beta','beta_dot','beta_ref','load','energy'},r.(name{1})=r.(name{1})(:);end
verified=fullfile(root,'reports/csim_verified_timings.mat');
if isfile(verified)
 tv=load(verified,'timings');
 for k=1:numel(tv.timings)
  if iscell(tv.timings),item=tv.timings{k};else,item=tv.timings(k);end
  if strcmp(item.case_id,caseid),r.unverified_original_timing_ms=r.full_numeric_period_ms;r.full_numeric_period_ms=item.period_ms(:);r.timing_provenance='VerifiedCchecksumbarrier; see reports/C仿真生产后端_最终数值验收.json';break;end
 end
end
if expand_motion
 records=cell(1,size(r.controller_packet,1));
 for k=1:numel(records)
  d=g1switch.format_diag(r.controller_packet(k,:)',cache,'blade_handoff');d.t=r.t(1+(k-1)*10);d.g4_monitor_predictions=reshape(r.monitor_predictions_flat(k,:),3,5);d.g4_monitor_correction=reshape(r.monitor_correction_flat(k,:),3,5);d.g4_monitor_weight=1;d.b_full_control_seconds=NaN;d.csim_full_numeric_period_s=r.full_numeric_period_ms(k)/1000;
  if job.outer_interval,d.g4_outer_lower_Nm=reshape(r.outer_lower_flat(k,:),3,5);d.g4_outer_upper_Nm=reshape(r.outer_upper_flat(k,:),3,5);end
  records{k}=d;
 end
 r.motion=[records{:}];
end
end
