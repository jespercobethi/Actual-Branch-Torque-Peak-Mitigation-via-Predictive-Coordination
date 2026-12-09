function r=load_trace(file)
bundle=load(file);names=fieldnames(bundle);r=[];
for k=1:numel(names)
 v=bundle.(names{k});
 if isstruct(v)&&isscalar(v)&&isfield(v,'tau')&&isfield(v,'motion'),r=v;break;end
end
assert(~isempty(r),'bweek2:trace','Missing trajectory in %s',file);
end

