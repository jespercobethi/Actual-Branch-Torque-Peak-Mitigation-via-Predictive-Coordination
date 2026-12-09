function root=setup()
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'dependency/week2_matlab'));
addpath(fullfile(root,'dependency/week3_matlab'));addpath(fullfile(root,'matlab'));
end
