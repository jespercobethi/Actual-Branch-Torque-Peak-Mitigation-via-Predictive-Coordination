function [T,z]=read_artifact_table(path,kind)
if strcmp(kind,'trajectory')
 z=load(path,'r','row','regression');assert(isfield(z,'r')&&isfield(z,'row')&&isfield(z,'regression'),'g0:mat','Incomplete trajectory MAT');
 assert(isstruct(z.r)&&isfield(z.r,'x')&&isfield(z.r,'t')&&size(z.r.x,1)==numel(z.r.t)&&all(isfinite(z.r.x(:))),'g0:mat','Invalid physical trajectory');
 T=struct2table(z.row);assert(height(T)==1);
else
 z=load(path,'T','C','windows','src');assert(isfield(z,'T')&&isfield(z,'C')&&isfield(z,'windows')&&isfield(z,'src'),'g0:mat','Incomplete window MAT');
 assert(istable(z.T)&&height(z.T)>0&&all(z.C.passed),'g0:mat','Invalid window audit');T=z.T;
end
end
