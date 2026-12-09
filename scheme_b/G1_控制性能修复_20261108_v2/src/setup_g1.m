function root=setup_g1()
root=fileparts(fileparts(mfilename('fullpath')));
for d={'source_g0/vendor/source','source_g0/dependency/week2_matlab','source_g0/dependency/week3_matlab','source_g0/matlab','src','tests'}
 addpath(fullfile(root,d{1}));
end
end
