function model = load_G2_N38AH_verified()
% Read-only finite numerical reference. Does not assign Mf or modify G1.
model = load(fullfile(fileparts(mfilename('fullpath')), 'G2_N38AH_verified_model.mat'));
assert(strcmp(strtrim(model.design_id), 'H36P6_N38AH_DW465_310x180_G2_20261113_V2'), 'G2 design mismatch');
assert(logical(model.G2_final_pass), 'G2 numerical reference has not passed');
assert(~logical(model.G3_pass) && ~logical(model.G4_pass), 'Inspect separate G3/G4 evidence');
end
