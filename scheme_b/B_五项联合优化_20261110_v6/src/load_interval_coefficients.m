function c=load_interval_coefficients()
% Load once outside a control period. Empirical monitoring coefficients only.
root=fileparts(fileparts(mfilename('fullpath')));g=jsondecode(fileread(fullfile(root,'config/calibrated_interval.json')));q=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');
c=struct('gamma',g.gamma,'margins_Nm',q.c.complementary,'nodes_s',[.001 .005 .01 .02 .03],'scope','Original frozen blade_handoff; finite held-input node evidence; checked_not_enforced');
assert(isequal(size(c.margins_Nm),[2 5])&&all(isfinite(c.margins_Nm(:)))&&c.gamma>0);
end
