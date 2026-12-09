b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));
[a,cfg,info]=load_v10_case('production','H001');assert(size(a.x,1)==60001&&size(a.domain_code,2)==10&&info.production_actor_original&&isfield(a,'calibrated_lower'));
[b,~,meta]=load_v10_case('lead_development','S003','lead_f1000_p1');assert(~meta.calibrated_interval_accepted_for_this_actor&&~isfield(b,'calibrated_lower'));
[c,~,legacy]=load_v10_case('cached_history','W001');assert(legacy.cached_timer_rejected&&size(c.x,1)==60001);
[scope,outside,unknown]=forecast_scope_status([zeros(1,10);1 2 zeros(1,8);0 2 zeros(1,8)]);assert(isequal(scope,[0;1;2])&&outside(2)&&unknown(2)&&unknown(3));
result=struct('status','PASS_TYPED_READER_ALGORITHM_SCOPE_AND_DOMAIN_PRECEDENCE','B10_current_case_read',true,'changed_controller_interval_not_reused',true,'rejected_cache_explicitly_identified',true,'confirmed_outside_not_hidden_by_unknown',true);
save(fullfile(root,'evidence/user_interface_numeric.mat'),'result','-v7');fprintf('V10_USER_INTERFACE_PASS\n');
