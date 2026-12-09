function results=resume_batch(batchdir)
% Resume interrupted exact bundle; retain previous task rows and logs.
b=load(fullfile(batchdir,'jobs.mat'));root=b.root;
history=fullfile(batchdir,['resume_' char(datetime('now','Format','yyyyMMdd_HHmmss_SSS'))]);mkdir(history);
audit.code_manifest(root,history);
original=readtable(fullfile(batchdir,'code_manifest.csv'),'Delimiter',',','TextType','string','VariableNamingRule','preserve');
current=readtable(fullfile(history,'code_manifest.csv'),'Delimiter',',','TextType','string','VariableNamingRule','preserve');
[found,loc]=ismember(original{:,1},current{:,1});same=all(found)&&all(original{:,2}==current{loc,2});
assert(same,'study:resumeCode','Original submitted code changed; cannot resume this bundle');
zip(fullfile(history,'source_snapshot.zip'),cellstr(erase(current{:,1},string([root filesep]))),root);
for f=dir(fullfile(batchdir,'worker*'))'
    if ~f.isdir,copyfile(fullfile(batchdir,f.name),fullfile(history,f.name));end
end
previous_meta=jsondecode(fileread(fullfile(batchdir,'metadata.json')));
resume_meta=struct('timestamp_UTC',char(datetime('now','TimeZone','UTC')),'original_existing_code_unchanged',same,...
    'original_jobs_bundle',fullfile(batchdir,'jobs.mat'),'history',history,'original_submitted_UTC',previous_meta.submitted_UTC);
write(fullfile(history,'metadata.json'),jsonencode(resume_meta));
active=false(1,numel(b.assigned));started=zeros(size(active));pids=zeros(size(active));
for w=1:numel(b.assigned)
    assigned=b.assigned{w};complete=true;
    for k=assigned,complete=complete&&isfile(fullfile(batchdir,'rows',sprintf('task_%06d.mat',k)));end
    if complete,continue;end
    stem=sprintf('worker_%02d',w);pidfile=fullfile(batchdir,[stem '.pid']);
    if isfile(pidfile)
        pid=str2double(strtrim(fileread(pidfile)));
        [status,~]=system(sprintf('powershell.exe -NoProfile -NonInteractive -Command "if(Get-Process -Id %.0f -ErrorAction SilentlyContinue){exit 0}else{exit 1}"',pid));
        assert(status~=0,'study:resumeAlive','Prior worker is still alive; do not duplicate it');
    end
    started(w)=now;
    [status,output]=system(sprintf('powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%s"',fullfile(batchdir,[stem '_launch.ps1'])));
    write(fullfile(history,[stem '_launch_output.txt']),output);assert(status==0,'study:resumeLaunch','Worker launch failed');
    pids(w)=str2double(strtrim(fileread(pidfile)));active(w)=true;
end
poll=tic;
while any(active)
    for w=find(active)
        stem=sprintf('worker_%02d',w);
        done=dir(fullfile(batchdir,[stem '_DONE.txt']));bad=dir(fullfile(batchdir,[stem '_FAILURE.txt']));
        if ~isempty(done)&&done.datenum>=started(w)-1/86400,active(w)=false;end
        if ~isempty(bad)&&bad.datenum>=started(w)-1/86400
            error('study:resumeWorker','Worker failed; all partial rows retained: %s',fullfile(batchdir,[stem '_FAILURE.txt']));
        end
    end
    if any(active)&&toc(poll)>20
        for w=find(active)
            [status,~]=system(sprintf('powershell.exe -NoProfile -NonInteractive -Command "if(Get-Process -Id %.0f -ErrorAction SilentlyContinue){exit 0}else{exit 1}"',pids(w)));
            assert(status==0,'study:resumeExited','Worker exited without marker; resume remains possible');
        end
        poll=tic;
    end
    if any(active),pause(2);end
end
results=cell(size(b.jobs));
for k=1:numel(results),v=load(fullfile(batchdir,'rows',sprintf('task_%06d.mat',k)),'row');results{k}=v.row;end
summary=vertcat(results{:});labels=b.labels;save(fullfile(batchdir,'batch_results.mat'),'results','summary','labels','-v7');
previous_meta.status='COMPLETE';previous_meta.numeric_failure_count=sum([summary.numeric_failure]);
previous_meta.resumed_UTC=char(datetime('now','TimeZone','UTC'));previous_meta.resume_history=history;
write(fullfile(batchdir,'metadata.json'),jsonencode(previous_meta));
write(fullfile(batchdir,'DONE.txt'),sprintf('%d/%d exact submitted rows retained after resume; numeric failures=%d',numel(results),numel(results),sum([summary.numeric_failure])));
fprintf('RESUMED BATCH %d rows; evidence=%s\n',numel(results),batchdir);
end
function write(p,t)
fid=fopen(p,'w');assert(fid>=0);c=onCleanup(@()fclose(fid));fprintf(fid,'%s',t);
end
