function [actor_state,monitor_state]=initialize(cache)
root=setup_g1();schema=jsondecode(fileread(fullfile(root,'config/handoff_layout.json')));
fields=schema.parameter_layout;w=fields(strcmp({fields.name},'BETA_WINDOW'));d=fields(strcmp({fields.name},'SHAPE_DELAY'));
n=sum([schema.state_layout.count])+cache.params(w.start+1)+cache.params(d.start+1)+1;
actor_state=zeros(n,1);monitor_state=zeros(3,1);
end
