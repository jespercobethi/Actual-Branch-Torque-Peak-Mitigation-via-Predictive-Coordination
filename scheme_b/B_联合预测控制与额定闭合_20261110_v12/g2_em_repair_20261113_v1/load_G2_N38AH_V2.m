function model = load_G2_N38AH_V2()
% Read-only G2 numerical bundle. Does not assign Mf or any controller variable.
model = load(fullfile(fileparts(mfilename('fullpath')), 'G2_N38AH_V2_model.mat'));
assert(strcmp(strtrim(model.design_id), 'H36P6_N38AH_DW465_310x180_G2_20261113_V2'), 'G2 design mismatch');
assert(~logical(model.G2_final_pass), 'Inspect root final certificate separately');
end
