function broker_loop(root,spool,contract)
% Short command clients use ONE original-MATLAB worker. This does not repair
% or certify the legacy one-MATLAB-process-per-trajectory native exit route.
addpath(fullfile(root,'src'));setup_repair();
inbox=fullfile(spool,'inbox');outbox=fullfile(spool,'outbox');
bweek2.write_json(fullfile(spool,'worker_ready.json'),struct('pid',feature('getpid'),'version',version,'matlabroot',matlabroot,'contract',contract,'status','READY'));
closing=false;started=tic;
while ~closing
 assert(toc(started)<900,'repair:brokerTimeout','Declared 15 min worker limit');
 jobs=dir(fullfile(inbox,'*.json'));
 for j=1:numel(jobs)
  path=fullfile(inbox,jobs(j).name);request=jsondecode(fileread(path));
  assert(strcmp(request.contract,contract),'repair:brokerContract','Client source contract mismatch');
  assert(~isempty(regexp(request.id,'^[a-f0-9]{32}$','once')),'repair:brokerId','Invalid request identifier');
  result=struct('id',request.id,'command',request.command,'contract',contract,'worker_pid',feature('getpid'),'status','SUCCESS');
  try
   switch request.command
    case 'probe'
     opts=optimoptions('linprog','Display','none');[x,~,flag]=linprog(1,-1,-1,[],[],0,2,opts);
     assert(flag>0&&abs(x-1)<1e-9);result.solution=x;
    case 'simulate_smoke'
     cfg=coord.case_config('C02');cfg.numerics.Tend=.25;
     cfg.scenario.reference_start=0;cfg.scenario.reference_duration=.1;
     cfg.scenario.load_schedule=[0 5000;.07 12000];cfg.scenario.events=[0 .07 .1];
     proto=jsondecode(fileread(fullfile(root,'source_g0/config/protocol.json')));
     o=struct('limit_Nm',80000,'margin_Nm',zeros(3,5),'guard',proto.guard,'diagnostics',proto.g0_diagnostics);
     r=bweek4.simulate(cfg,'window_cost',proto.nodes_s,o);
     target=fullfile(outbox,[request.id '.mat']);tmp=[target '.tmp.mat'];save(tmp,'r','-v7');movefile(tmp,target);
     result.mat_sha256=bweek4.sha256_file(target);result.samples=numel(r.t);result.actual_tau_peak_Nm=max(abs(r.tau),[],'all');
    case 'logical_error'
     error('repair:expectedShortClient','B_SHORT_CLIENT_EXPECTED_ERROR');
    case 'shutdown'
     closing=true;result.worker_exit_pending=true;
    otherwise
     error('repair:unknownCommand','Unknown command');
   end
  catch ME
   result.status='TASK_ERROR';result.error_identifier=ME.identifier;result.error_message=ME.message;
  end
  resultfile=fullfile(outbox,[request.id '.json']);temp=[resultfile '.tmp'];
  bweek2.write_json(temp,result);movefile(temp,resultfile);
  movefile(path,[path '.processed']);
 end
 if ~closing,pause(.1);end
end
end
