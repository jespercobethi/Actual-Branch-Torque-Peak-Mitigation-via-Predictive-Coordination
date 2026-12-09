b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));q=jsondecode(fileread(fullfile(root,'config/energy_MATLAB_test_vectors.json')));maxFlux=0;maxL=0;minEig=Inf;
for k=1:size(q.currents_A,1)
 [lambda,L,info]=energy_flux_model(q.currents_A(k,1),q.currents_A(k,2));expected=q.flux_Wb(k,:)';maxFlux=max(maxFlux,max(abs(lambda-expected)));
 % jsondecode preserves tensor indices; compare each stored matrix directly.
 expectedL=squeeze(q.L_H(k,:,:));maxL=max(maxL,max(abs(L-expectedL),[],'all'));minEig=min(minEig,min(eig(L)));assert(~info.torque_validated);
end
assert(maxFlux<1e-12&&maxL<1e-12&&minEig>0);
torqueBlocked=false;try,energy_torque(0,80);catch ex,torqueBlocked=strcmp(ex.identifier,'energyModel:TorqueUnvalidated');end;assert(torqueBlocked);
outsideBlocked=false;try,energy_flux_model(40,80);catch ex,outsideBlocked=strcmp(ex.identifier,'energyModel:Resource');end;assert(outsideBlocked);
result=struct('status','PASS_MATLAB_FLUX_HESSIAN_AND_UNSUPPORTED_CAPABILITY_GUARDS','maximum_flux_difference_Wb',maxFlux,'maximum_L_difference_H',maxL,'minimum_sampled_eigenvalue_H',minEig,'torque_blocked',torqueBlocked,'above_resource_blocked',outsideBlocked);save(fullfile(root,'evidence/energy_MATLAB_numeric.mat'),'result','-v7');fprintf('ENERGY_MATLAB_PASS flux=%.12g L=%.12g\n',maxFlux,maxL);
