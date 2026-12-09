function [lambda,L,info]=energy_flux_model(id_A,iq_A)
% Electrical current-to-flux model at one frozen rotor angle, not a torque map.
assert(isscalar(id_A)&&isscalar(iq_A)&&isreal(id_A)&&isreal(iq_A)&&all(isfinite([id_A iq_A])),'energyModel:Current','Finite scalar dq currents required');
assert(id_A>=-40&&id_A<=40&&iq_A>=0&&iq_A<=82,'energyModel:Box','Outside fitted current-map box');
assert(hypot(id_A,iq_A)<=80+1e-10,'energyModel:Resource','Identification points above80A do not enlarge the control-resource limit');
root=fileparts(fileparts(mfilename('fullpath')));q=jsondecode(fileread(fullfile(root,'config/frozen_energy_map.json')));x=id_A/80;y=iq_A/80;lambda=zeros(2,1);L=zeros(2);potential=0;
for k=1:numel(q.coefficients)
 a=q.powers(k,1);b=q.powers(k,2);c=q.coefficients(k);potential=potential+80*c*x^a*y^b;
 if a>=1,lambda(1)=lambda(1)+a*c*x^(a-1)*y^b;end
 if b>=1,lambda(2)=lambda(2)+b*c*x^a*y^(b-1);end
 if a>=2,L(1,1)=L(1,1)+a*(a-1)*c*x^(a-2)*y^b/80;end
 if b>=2,L(2,2)=L(2,2)+b*(b-1)*c*x^a*y^(b-2)/80;end
 if a>=1&&b>=1,L(1,2)=L(1,2)+a*b*c*x^(a-1)*y^(b-1)/80;end
end
L(2,1)=L(1,2);
info=struct('normalized_potential_change_J',potential,'dq_coenergy_change_J',1.5*potential,'unknown_additive_constant',true,'flux_four_point_validation_pass',true,'torque_validated',false,'full_incremental_inductance_validation',false,'fixed_rotor_angle_only',true,'temperature_curve_verified',false,'original_Mf_replaced',false);
end
