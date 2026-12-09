b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));
[a,cfg,info]=load_optimization_case('interval80','H001');assert(info.interval_gamma>1&&size(a.x,1)==60001&&all(isfinite(a.calibrated_lower(:))));
T=readtable(fullfile(root,'reports/interval80_node_rows.csv'));T=T(strcmp(T.case_id,'H001'),:);c=load_interval_coefficients();maximum=0;
for k=1:height(T)
 mi=1+round(T.start_s(k)/.001);j=find(abs(c.nodes_s-T.node_s(k))<1e-12,1);ix=3*(j-1)+(1:3);
 maximum=max(maximum,max(abs(a.calibrated_lower(mi,ix)-[T.lower_1_Nm(k) T.lower_2_Nm(k) T.lower_3_Nm(k)])));
 maximum=max(maximum,max(abs(a.calibrated_upper(mi,ix)-[T.upper_1_Nm(k) T.upper_2_Nm(k) T.upper_3_Nm(k)])));
end
assert(maximum<1e-7);
[b,~,meta]=load_optimization_case('development_v7','S003','share_e05_g75');assert(~isfield(b,'calibrated_lower')&&~meta.calibrated_interval_validated_for_original_actor);
rejected=false;try,calibrated_interval(zeros(3,5),0,c);catch ex,rejected=strcmp(ex.identifier,'v6interval:Context');end;assert(rejected);
result=struct('status','PASS_CASE_READER_AND_EMPIRICAL_BOUND_FORMULA','compared_node_rows',height(T),'maximum_endpoint_difference_Nm',maximum,'unknown_context_rejected',rejected,'changed_controller_not_silently_assigned_original_interval',true);
save(fullfile(root,'evidence/user_reader_numeric_v2.mat'),'result','-v7');fprintf('USER_READER_PASS rows=%d max=%.12g\n',height(T),maximum);
