function test_stable_main_after_relocation()
root=fileparts(fileparts(mfilename('fullpath')));v10=fullfile(fileparts(root),'B_共模阻尼与能量一致电机模型_20261110_v10');addpath(fullfile(v10,'src'));addpath(fullfile(root,'src'));
plan=jsondecode(fileread(fullfile(root,'config/data_cleanup_20261111.json')));spec=jsondecode(fileread(fullfile(v10,'config/merged_backend.json')));assert(strcmpi(bfinal.sha256_file(spec.exe),spec.exe_sha256));assert(strcmpi(bfinal.sha256_file(fullfile(v10,'src/run_merged_backend96_v2.m')),plan.protected(1).sha256));
plan.output='E:/B_scheme_workspaces_C_to_E_20261111_v1/post_migration_main_smoke';
cases=plan.stable_smoke_cases;rows={};
for k=1:numel(cases)
 caseid=cases{k};target=fullfile(plan.output,[caseid '.bin']);assert(~isfile(target));source=fullfile(plan.protected_input_directory,[caseid '.bin']);command=sprintf('"%s" "%s" "%s"',spec.exe,source,target);[status,output]=system(command);assert(status==0&&contains(output,'B10_FULL_CLOSED_LOOP_DONE'));
 a=read_b10_output(target);b=read_b10_output(fullfile(plan.protected_reference_directory,[caseid '.bin']));exact={'x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','monitor','correction','outer_lower','outer_upper','held_tau','held_current_check','calibrated_lower','calibrated_upper','domain_code'};
 for field=exact,assert(isequaln(a.(field{1}),b.(field{1})),['Stablemainreproductionmismatch:' field{1}]);end
 keep=true(1,size(a.packet,2));keep(75)=false;assert(isequaln(a.packet(:,keep),b.packet(:,keep)));
 q=load(fullfile(plan.protected_input_directory,[caseid '_metadata.mat']),'cfg');P=q.cfg.plant;N=P.N(:)';K=P.k(:)';C=P.c(:)';theta=a.x(:,[1 5 9]);omega=a.x(:,[2 6 10]);id=a.x(:,[3 7 11]);iq=a.x(:,[4 8 12]);beta=a.x(:,13);nu=a.x(:,14);
 tau=K.*(theta./N-beta)+C.*(omega./N-nu);Te=1.5*P.p*(P.psi(:)'.*iq+(P.Ld(:)'-P.Lq(:)').*id.*iq);E=.75*sum(P.Ld(:)'.*id.^2+P.Lq(:)'.*iq.^2,2)+.5*sum(P.J(:)'.*omega.^2+K.*(theta./N-beta).^2,2)+.5*P.Jbeta*nu.^2;
 dtau=max(abs(tau-a.tau),[],'all');dte=max(abs(Te-a.Te),[],'all');de=max(abs(E-a.energy),[],'all');assert(dtau<1e-6&&dte<1e-8&&de<1e-6);assert(max(hypot(a.voltage(:,[1 3 5]),a.voltage(:,[2 4 6])),[],'all')<=P.Udc/sqrt(3)+1e-8);
 rows{end+1}=struct('case_id',caseid,'C_actual_exit_code',status,'all_frozen_signals_exact',true,'tau_identity_Nm',dtau,'Te_identity_Nm',dte,'energy_identity_J',de,'outer_updates',size(a.packet,1),'current_updates',size(a.voltage,1));fprintf('STABLE_MAIN_AFTER_RELOCATION_PASS %s\n',caseid); %#ok<AGROW>
end
result=struct('status','PASS_STABLE_MAIN_C_PRODUCTION_AND_MATLAB_FULL_READBACK_AFTER_CLEANUP','rows',{rows},'MATLAB_version',version,'matlabroot',matlabroot,'accepted_entry_unmodified',true,'source_original_production',spec.exe,'new_statistical_control_units',0,'native_MEX_gateway_used',false,'natural_exit_pending',true);
fid=fopen(fullfile(root,'reports/stable_main_after_relocation.json'),'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));fwrite(fid,jsonencode(result),'char');
end
