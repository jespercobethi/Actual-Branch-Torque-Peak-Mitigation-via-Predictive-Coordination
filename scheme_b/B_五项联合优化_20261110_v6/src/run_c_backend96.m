function run_c_backend96(run_id)
root=fileparts(fileparts(mfilename('fullpath')));old=fullfile(fileparts(root),'B_剩余边界优化_20261109_v4');addpath(fullfile(old,'src'));
spec=jsondecode(fileread(fullfile(root,'config/fast_monitor_protocol.json')));check=jsondecode(fileread(fullfile(root,'reports/fast_monitor96_equivalence.json')));assert(startsWith(check.status,'PASS96_'));
folder=fullfile('E:/B_five_optimization_20261110_v6',run_id);assert(~isfolder(folder));mkdir(folder);
inputs='E:/B_remaining_optimization_20261109_v4/csim/inputs';reference='E:/B_five_optimization_20261110_v6/outputs_fast96';files=dir(fullfile(inputs,'*.bin'));assert(numel(files)==96);rows=cell(1,96);
for k=1:96
 [~,caseid]=fileparts(files(k).name);assert(~isempty(regexp(caseid,'^[WTRQ][0-9]{3}$','once')));
 target=fullfile(folder,[caseid '.bin']);assert(~isfile(target));command=sprintf('"%s" "%s" "%s"',spec.exe,fullfile(inputs,files(k).name),target);
 [status,output]=system(command);assert(status==0&&contains(output,'CSIM_FULL_CLOSED_LOOP_DONE'));
 a=csimpost.read_output(target);b=csimpost.read_output(fullfile(reference,[caseid '.bin']));
 exact={'x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','monitor','correction','outer_lower','outer_upper','held_tau','held_current_check'};
 for field=exact,assert(isequaln(a.(field{1}),b.(field{1})),['Numerical reproduction failed: ' caseid ' ' field{1}]);end
 keep=true(1,size(a.packet,2));keep(75)=false;assert(isequaln(a.packet(:,keep),b.packet(:,keep)));
 q=load(fullfile(inputs,[caseid '_metadata.mat']),'cfg');P=q.cfg.plant;N=P.N(:)';K=P.k(:)';C=P.c(:)';
 theta=a.x(:,[1 5 9]);omega=a.x(:,[2 6 10]);id=a.x(:,[3 7 11]);iq=a.x(:,[4 8 12]);beta=a.x(:,13);nu=a.x(:,14);
 tau=K.*(theta./N-beta)+C.*(omega./N-nu);Te=1.5*P.p*(P.psi(:)'.*iq+(P.Ld(:)'-P.Lq(:)').*id.*iq);
 E=.75*sum(P.Ld(:)'.*id.^2+P.Lq(:)'.*iq.^2,2)+.5*sum(P.J(:)'.*omega.^2+K.*(theta./N-beta).^2,2)+.5*P.Jbeta*nu.^2;
 dtau=max(abs(tau-a.tau),[],'all');dte=max(abs(Te-a.Te),[],'all');de=max(abs(E-a.energy),[],'all');assert(dtau<1e-6&&dte<1e-8&&de<1e-6);
 assert(max(hypot(a.voltage(:,[1 3 5]),a.voltage(:,[2 4 6])),[],'all')<=P.Udc/sqrt(3)+1e-8);
 rows{k}=struct('case_id',caseid,'C_actual_exit_code',status,'tau_identity_max_Nm',dtau,'Te_identity_max_Nm',dte,'energy_identity_max_J',de,'peak_Nm',max(abs(a.tau),[],'all'),'controller_updates',size(a.packet,1),'current_updates',size(a.voltage,1));
 fprintf('MATLAB_C_API %s %d/96 %s\n',run_id,k,caseid);clear a b q theta omega id iq beta nu tau Te E;
end
writetable(struct2table([rows{:}]),fullfile(folder,'tasks.csv'));result=struct('status','ALL96_C_PRODUCTIONS_AND_FULL_MATLAB_READBACK_NUMERICALLY_COMPLETE','tasks',96,'controller_updates',576000,'current_updates',5760000,'no_MEX_gateways_loaded',true,'exit_acceptance_pending',true);save(fullfile(folder,'numeric_receipt.mat'),'result','rows','-v7');
end
