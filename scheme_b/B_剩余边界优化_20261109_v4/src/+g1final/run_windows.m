function run_windows(stage)
root=setup_g1();p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));
stage_config=jsondecode(fileread(fullfile(root,'config',[stage '_stage.json'])));
g1final.verify_manifest(root,stage_config.algorithm_manifest);
in=fullfile(root,'results',stage);out=fullfile(root,'results',[stage '_windows']);
assert(~isfolder(out),'g1final:overwrite','Fresh window audit directory required');mkdir(out);
files=dir(fullfile(in,'*.mat'));assert(~isempty(files));count=0;window_count=0;node_count=0;
for i=1:numel(files)
 file=fullfile(in,files(i).name);[~,label]=fileparts(file);
 receipt=jsondecode(fileread(fullfile(in,[label '.DONE.json'])));
 assert(strcmp(receipt.sha256,bweek4.sha256_file(file)));
 z=load(file,'r');r=z.r;[rows,windows,checks]=g1audit.held_error(r,p.nodes_s(:)');
 T=struct2table([rows{:}]);C=struct2table([checks{:}]);assert(all(C.passed));
 context=zeros(height(T),1);
 for j=1:height(T),mi=round(T.start_s(j)/r.cfg.numerics.motion_period)+1;context(j)=r.motion(mi).w4_context;end
 T.context=context;T.variant=repmat({r.b_variant},height(T),1);
 partial=fullfile(out,[label '.partial.mat']);final=fullfile(out,[label '.mat']);
 save(partial,'T','C','windows','-v7');movefile(partial,final);
 writetable(T,fullfile(out,[label '_errors.csv']));writetable(C,fullfile(out,[label '_current_checks.csv']));
 count=count+1;window_count=window_count+height(C);node_count=node_count+height(T);
 bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('status','COMMITTED','mat_sha256',bweek4.sha256_file(final),'source_mat_sha256',receipt.sha256,'windows',height(C),'node_rows',height(T)));
 bweek2.write_json(fullfile(root,'evidence',[stage '_windows_progress.json']),struct('status','RUNNING','completed_trajectories',count,'current',label,'windows',window_count,'node_rows',node_count));
 fprintf('WINDOW %s %d/%d %s rows=%d\n',stage,count,numel(files),label,height(T));
end
g1final.verify_manifest(root,stage_config.algorithm_manifest);
bweek2.write_json(fullfile(root,'evidence',[stage '_windows_progress.json']),struct('status','AUDIT_COMPLETE_NATURAL_EXIT_PENDING','completed_trajectories',count,'windows',window_count,'node_rows',node_count));
end
