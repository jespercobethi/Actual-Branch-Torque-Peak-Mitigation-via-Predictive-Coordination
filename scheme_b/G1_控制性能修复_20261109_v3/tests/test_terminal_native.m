function test_terminal_native(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/protocol_terminal.json')));o=g1term.options(p);
file=fullfile(root,'results/development_reference/C011__window_cost.mat');z=load(file,'r');r=z.r;P=r.cfg.controller;
cache=g1native.make_cache(P,p.nodes_s,o,p.selected_variant);state=zeros(0,1);s=[];max_command=0;max_predict=0;max_blend=0;terminal=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';y=pitch.measurements(frame,3);ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
 [a,s,da]=g1term.controller_step(y,ref,reported,P,s,.001,p.selected_variant,p.nodes_s,o);
 [b,state,packet]=g1native.step_frame(frame,[ref.beta;ref.speed],reported,cache,state);db=g1native.format_diag(packet,cache,p.selected_variant);
 max_command=max(max_command,max(abs(a-b)));max_predict=max(max_predict,max(abs(da.b_node_predictions-db.b_node_predictions),[],'all'));
 max_blend=max(max_blend,abs(da.g1_terminal_blend-db.g1_terminal_blend));terminal=terminal+(db.g1_terminal_blend>0);
 if max_command>1e-6||max_predict>1e-3||max_blend>1e-12
  save(fullfile(root,'evidence/terminal_native_mismatch.mat'),'k','a','b','da','db','s','state');error('g1term:equivalence','New terminal native/reference mismatch at %d',k);
 end
end
assert(terminal>0,'Terminal branch was not exercised');
report=struct('status','PASS_TERMINAL_NATIVE_REFERENCE_EQUIVALENCE','updates',6000,'terminal_branch_updates',terminal,'max_current_reference_difference_A',max_command,'max_prediction_difference_Nm',max_predict,'max_blend_difference',max_blend);
bweek2.write_json(fullfile(root,'evidence/terminal_native_equivalence.json'),report);disp(report);
end
