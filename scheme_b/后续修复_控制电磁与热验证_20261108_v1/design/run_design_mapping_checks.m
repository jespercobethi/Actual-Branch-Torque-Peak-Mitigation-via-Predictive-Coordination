function run_design_mapping_checks(root)
addpath(fullfile(root,'src'));setup_repair();addpath(fullfile(root,'design'));
file=fullfile(root,'em/conditional_motor_grouped_export.json');cfg=coord.case_config('C02');
refused=false;try,motor_model_export(file,cfg);catch ME,refused=strcmp(ME.identifier,'repair:unacceptedDesign');end
assert(refused,'Unaccepted models must not silently enter a main comparison');
[new,info]=motor_model_export(file,cfg,'explicit_conditional_exploration');
for field={'Rs','Ld','Lq','psi','J'},key=field{1};assert(isequal(new.plant.(key),new.controller.(key)));end
assert(isequal(new.controller.Kt,1.5*new.controller.p*new.controller.psi));
assert(strcmp(new.plant.motor_design_id,info.design_id)&&strcmp(new.controller.motor_design_id,info.design_id));
old=coord.predictor(cfg.controller);assert(norm(old.A-info.prediction_A,'fro')>1);
oldJ=cfg.controller.Jbeta+sum(cfg.controller.J.*cfg.controller.N.^2);assert(abs(oldJ-info.Jeq_nominal_kg_m2)>1);
report=struct('status','PASS_CONDITIONAL_MAPPING_MODULE_ONLY','checks',5,'default_rejects_unaccepted_field_model',true,...
 'all_grouped_parameters_match',true,'same_design_id',true,'dependent_matrices_rebuilt',true,...
 'old_Jeq',oldJ,'new_Jeq',info.Jeq_nominal_kg_m2,'full_G2_design_export_accepted',false);
bweek2.write_json(fullfile(root,'evidence/design_mapping_checks.json'),report);disp(report);
end
