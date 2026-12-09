function root=setup_repair()
root=fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'source_g0/vendor/source'));
addpath(fullfile(root,'source_g0/dependency/week2_matlab'));
addpath(fullfile(root,'source_g0/dependency/week3_matlab'));
addpath(fullfile(root,'source_g0/matlab'));
addpath(fullfile(root,'src'));
end
