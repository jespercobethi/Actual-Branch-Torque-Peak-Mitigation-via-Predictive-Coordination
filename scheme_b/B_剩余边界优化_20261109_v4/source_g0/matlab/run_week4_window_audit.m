function run_week4_window_audit(stage,worker,nworkers)
if nargin<2,worker=1;end;if nargin<3,nworkers=1;end
root=bweek4.setup();z=load(fullfile(root,'config/prepared_jobs.mat'));tasks=z.stages.(stage);h=z.protocol.nodes_s(:)';
out=fullfile(root,'results',[stage '_windows']);if ~isfolder(out),mkdir(out);end
for k=1:numel(tasks)
 if mod(k-1,nworkers)~=worker-1,continue;end
 q=tasks{k};dest=fullfile(out,[q.label '.mat']);if g0.task_ready(root,out,q.label,'window'),continue;end
 try
 src=fullfile(root,'results',stage,[q.label '.mat']);a=load(src,'r');r=a.r;
 [rows,windows,checks]=bweek3.held_error(r,h);T=struct2table([rows{:}]);C=struct2table([checks{:}]);assert(all(C.passed));
 context=zeros(height(T),1);applied=zeros(height(T),1);
 for j=1:height(T)
  mi=round(T.start_s(j)/r.cfg.numerics.motion_period)+1;node=find(abs(h-T.node_s(j))<1e-12);
  context(j)=r.motion(mi).w4_context;applied(j)=r.motion(mi).w4_margin_Nm(1,node);
 end
 T.context=context;T.applied_margin_Nm=applied;T.applied_margin_covered=T.max_abs_error_Nm<=applied+.02;
 tmp=fullfile(out,[q.label '.partial.mat']);save(tmp,'T','C','windows','src','-v7');movefile(tmp,dest,'f');
 g0.commit_task(root,out,q.label,'window');
 fprintf('WINDOW_AUDIT %s %d/%d %s rows=%d\n',stage,k,numel(tasks),q.label,height(T));
 catch ME
  g0.write_json(fullfile(out,[q.label '_FAILED.json']),struct('status','FAILED','manifest_id',g0.manifest_id(root),'identifier',ME.identifier,'report',getReport(ME,'extended','hyperlinks','off')));
  rethrow(ME);
 end
end
end
