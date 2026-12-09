b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'src'));
test_stable_main_after_olddata_cleanup();
