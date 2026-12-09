function signature=validate_calibration_contract(root,p)
signature=bweek4.contract_signature(p);
file=fullfile(root,'config/calibration_contract.json');assert(isfile(file),'bweek4:calibrationContract','Calibration binding is missing; explicit migration/calibration required');
q=jsondecode(fileread(file));
assert(strcmp(signature,q.guard_signature),'bweek4:calibrationContract','Guard/context configuration changed: recalibration required');
assert(strcmp(bweek4.sha256_file(fullfile(root,'config/context_calibration.json')),q.context_sha256),...
 'bweek4:calibrationContract','Context calibration data changed');
assert(strcmp(bweek4.sha256_file(fullfile(root,'config/week3_margin.json')),q.week3_margin_sha256),...
 'bweek4:calibrationContract','Legacy margin data changed');
end
