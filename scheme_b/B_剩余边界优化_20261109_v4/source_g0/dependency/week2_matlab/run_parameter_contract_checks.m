function run_parameter_contract_checks()
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'matlab'));
[jobs,protocol]=bweek2.make_jobs(root);P=jobs{1}.controller;rows={};
base=bweek2.validate_nominal_contract(P);model=bweek2.predictor_nodes(P,protocol.nodes_s(:)');
rows{end+1}=item('frozen_Kp_consistency',base.current_Kp_error,1e-12);
rows{end+1}=item('frozen_Ki_consistency',base.current_Ki_error,1e-12);
PJ=P;PJ.J=1.1*PJ.J;changed=bweek2.validate_nominal_contract(PJ);
expected=.1*sum(P.J.*P.N.^2);
rows{end+1}=item('inertia_to_equivalent_mass',abs((changed.Jeq-base.Jeq)-expected),1e-8);
modelJ=bweek2.predictor_nodes(PJ,protocol.nodes_s(:)');
rows{end+1}=item('inertia_changes_predictor',double(norm(modelJ.A-model.A,'fro')<1e-8),0);
bad=P;bad.psi=1.05*bad.psi;rejected=false;
try,bweek2.validate_nominal_contract(bad);catch ME,rejected=strcmp(ME.identifier,'bweek2:KtMismatch');end
rows{end+1}=item('inconsistent_flux_Kt_rejected',double(~rejected),0);
good=bad;good.Kt=1.5*good.p*good.psi;g=bweek2.validate_nominal_contract(good);
rows{end+1}=item('flux_capacity_scaling',max(abs(g.nominal_capacity_Nm-1.05*base.nominal_capacity_Nm)),1e-8);
PR=P;PR.Rs=1.02*PR.Rs;PR.Ki_i=PR.current_bandwidth*PR.Rs;
rr=bweek2.validate_nominal_contract(PR);rows{end+1}=item('resistance_current_integral_gain',rr.current_Ki_error,1e-10);
q=struct2table([rows{:}]);out=fullfile(root,'results','parameter_contract_v1');mkdir(out);
writetable(q,fullfile(out,'checks.csv'));bweek2.write_json(fullfile(out,'report.json'),...
 struct('checks',height(q),'all_passed',all(q.passed),'base_contract',base,...
 'scope','Hypothetical perturbations test consistent parameter plumbing only. No geometry model, rated-route selection, or new motor design.'));
assert(all(q.passed));disp(q);
end
function x=item(name,error,tol)
x=struct('name',name,'error',error,'tolerance',tol,'passed',isfinite(error)&&error<=tol);
end

