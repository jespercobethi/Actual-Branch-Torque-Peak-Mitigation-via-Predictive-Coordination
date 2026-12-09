function bootstrap_g0_contract()
base=fileparts(fileparts(mfilename('fullpath')));root=fullfile(base,'work');addpath(fullfile(root,'matlab'));bweek4.setup();
p=jsondecode(fileread(fullfile(root,'config/protocol.json')));
frozen=fullfile(fileparts(base),'week4_20261026_v1');old=jsondecode(fileread(fullfile(frozen,'config/protocol.json')));
assert(isequaln(p.guard,old.guard)&&isequaln(p.nodes_s,old.nodes_s)&&p.empirical_margin_inflation==1.1,'g0:contract','Legacy calibration cannot be bound to changed rules');
for file={'context_calibration.json','week3_margin.json'}
 assert(strcmp(bweek4.sha256_file(fullfile(root,'config',file{1})),bweek4.sha256_file(fullfile(frozen,'config',file{1}))));
end
binding=struct('guard_signature',bweek4.contract_signature(p),...
 'context_sha256',bweek4.sha256_file(fullfile(root,'config/context_calibration.json')),...
 'week3_margin_sha256',bweek4.sha256_file(fullfile(root,'config/week3_margin.json')),...
 'provenance','EXPLICIT_G0_MIGRATION_OF_FROZEN_CALIBRATION_UNCHANGED_THRESHOLDS_NODES_VALUES');
file=fullfile(root,'config/calibration_contract.json');
if isfile(file),assert(isequaln(jsondecode(fileread(file)),binding));else,bweek2.write_json(file,binding);end
signature=bweek4.validate_calibration_contract(root,p);
bweek2.write_json(fullfile(base,'evidence/calibration_binding.json'),struct('passed',true,'signature',signature,'legacy_values_unchanged',true));
disp(binding);
end
