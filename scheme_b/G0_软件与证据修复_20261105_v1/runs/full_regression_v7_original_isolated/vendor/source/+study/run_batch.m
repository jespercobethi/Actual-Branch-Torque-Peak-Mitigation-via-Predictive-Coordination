function results=run_batch(jobs,labels,outdir,phase,maxworkers)
% Independent, bounded MATLAB processes when a local parpool is unavailable.
% Every task retains its raw run_one MAT; missing worker results become explicit
% numerical-failure rows, never omitted samples. No toolbox pool or global path.
assert(iscell(jobs)&&iscell(labels)&&numel(jobs)==numel(labels),'study:batchInput','jobs/labels must be equally sized cells');
assert(~isempty(jobs),'study:batchEmpty','Batch must contain at least one job');
assert(ischar(phase)&&~isempty(regexp(phase,'^[A-Za-z0-9_-]+$','once')),'study:phase','Unsafe phase filename');
for k=1:numel(labels)
    assert(ischar(labels{k})&&~isempty(regexp(labels{k},'^[A-Za-z0-9_-]+$','once')),'study:label','Unsafe task filename');
    assert(isfield(jobs{k},'method_id'),'study:methodId','Every job needs method_id');
end
assert(numel(unique(labels))==numel(labels),'study:labels','Task labels must be unique');
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
outdir=char(java.io.File(outdir).getCanonicalPath());
assert(isfolder(outdir),'study:outdir','Output directory must already exist');
assert(~contains(outdir,char(34))&&~contains(outdir,newline)&&~contains(root,char(34)),...
    'study:path','Paths containing quotes or newlines cannot be launched safely');
batchdir=fullfile(outdir,['batch_' phase '_' char(datetime('now','Format','yyyyMMdd_HHmmss_SSS'))]);
assert(~isfolder(batchdir),'study:collision','Batch path already exists');mkdir(batchdir);mkdir(fullfile(batchdir,'rows'));
% Snapshot before launching; the submitted jobs and running code have explicit provenance.
audit.code_manifest(root,batchdir);
manifest=readtable(fullfile(batchdir,'code_manifest.csv'),'TextType','string','Delimiter',',','VariableNamingRule','preserve');
files=cellstr(erase(manifest{:,1},string([root filesep])));
zip(fullfile(batchdir,'source_snapshot.zip'),files,root);
if nargin<5,maxworkers=2;end
assert(isscalar(maxworkers)&&maxworkers>=1&&maxworkers<=4&&mod(maxworkers,1)==0,'study:workers','1 to4 workers');
nworkers=min(maxworkers,numel(jobs));assigned=cell(1,nworkers);
for w=1:nworkers,assigned{w}=w:nworkers:numel(jobs);end
matlabexe=fullfile(matlabroot,'bin','matlab.exe');
meta=struct('phase',phase,'workers',nworkers,'task_count',numel(jobs),'version',version,...
    'matlab_executable',matlabexe,'launcher','PowerShell Start-Process -WindowStyle Hidden -wait',...
    'submitted_UTC',char(datetime('now','TimeZone','UTC')),'serial_fallback_workers',[],...
    'status','RUNNING','working_code_snapshot','source_snapshot.zip');
bundle=fullfile(batchdir,'jobs.mat');tmp=[bundle '.tmp.mat'];
save(tmp,'jobs','labels','assigned','outdir','root','phase','meta','-v7');movefile(tmp,bundle);
write_text(fullfile(batchdir,'metadata.json'),jsonencode(meta));
results=cell(size(jobs));active=false(1,nworkers);pids=zeros(1,nworkers);
for w=1:nworkers
    stem=sprintf('worker_%02d',w);logfile=fullfile(batchdir,[stem '.log']);
    pidfile=fullfile(batchdir,[stem '.pid']);psfile=fullfile(batchdir,[stem '_launch.ps1']);
    expr=sprintf('cd(''%s'');run_study_worker(''%s'',%d);',matlab_quote(root),matlab_quote(bundle),w);
    % Start-Process joins arguments: quote the batch expression and logfile explicitly.
    script=sprintf(['$ErrorActionPreference = ''Stop''\ntry {\n'...
        '  $p = Start-Process -FilePath %s -ArgumentList @(''-wait'', ''-batch'', %s, ''-logfile'', %s, ''-softwareopengl'') -WindowStyle Hidden -PassThru\n'...
        '  [IO.File]::WriteAllText(%s, [string]$p.Id, [Text.Encoding]::ASCII)\n'...
        '} catch {\n  [IO.File]::WriteAllText(%s, ($_ | Out-String), [Text.Encoding]::UTF8)\n  exit 1\n}\n'],...
        ps_quote(matlabexe),ps_quote(['"' expr '"']),ps_quote(['"' logfile '"']),ps_quote(pidfile),...
        ps_quote(fullfile(batchdir,[stem '_LAUNCH_FAILURE.txt'])));
    write_text(psfile,script);
    [status,output]=system(sprintf('powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%s"',psfile));
    write_text(fullfile(batchdir,[stem '_launch_output.txt']),output);
    if status==0&&isfile(pidfile)
        pids(w)=str2double(strtrim(fileread(pidfile)));active(w)=isfinite(pids(w))&&pids(w)>0;
    end
    if ~active(w)
        meta.serial_fallback_workers(end+1)=w;
        write_text(fullfile(batchdir,[stem '_SERIAL_FALLBACK.txt']),sprintf('Launch exit=%d; explicit serial fallback for this assigned group.\n%s',status,output));
        try,run_study_worker(bundle,w);
        catch ME,write_text(fullfile(batchdir,[stem '_SERIAL_FAILURE.txt']),getReport(ME,'extended','hyperlinks','off'));
        end
    end
end
write_text(fullfile(batchdir,'metadata.json'),jsonencode(meta));
lastpoll=tic;
while any(active)
    for w=find(active)
        stem=sprintf('worker_%02d',w);
        if isfile(fullfile(batchdir,[stem '_DONE.txt']))||isfile(fullfile(batchdir,[stem '_FAILURE.txt']))
            active(w)=false;
        end
    end
    if any(active)&&toc(lastpoll)>=10
        alive=live_pids(pids(active),batchdir);lastpoll=tic;
        for w=find(active)
            if ~ismember(pids(w),alive)
                % -wait keeps the launcher alive until MATLAB finishes. Recheck markers.
                stem=sprintf('worker_%02d',w);
                if ~isfile(fullfile(batchdir,[stem '_DONE.txt']))&&~isfile(fullfile(batchdir,[stem '_FAILURE.txt']))
                    write_text(fullfile(batchdir,[stem '_FAILURE.txt']),sprintf('MATLAB process PID %.0f exited without a completion marker. Partial task rows retained.\n',pids(w)));
                end
                active(w)=false;
            end
        end
    end
    if any(active),pause(2);end
end
for k=1:numel(jobs)
    rowfile=fullfile(batchdir,'rows',sprintf('task_%06d.mat',k));
    if isfile(rowfile)
        saved=load(rowfile,'row');results{k}=saved.row;
    else
        row=study.empty_row(jobs{k});row.wall_seconds=NaN;
        failure=sprintf('Batch %s task %d (%s): no complete atomic worker row. See worker launch/error logs in %s.',phase,k,labels{k},batchdir);
        cfg=jobs{k};save(fullfile(batchdir,'rows',sprintf('task_%06d_FAILED.mat',k)),'cfg','row','failure','-v7');
        write_text(fullfile(outdir,[labels{k} '_BATCH_FAILURE.txt']),failure);results{k}=row;
    end
end
% Serial retry for missing atomic rows (worker crash / hang recovery).
retry_idx=[];
for k=1:numel(jobs)
    rowfile=fullfile(batchdir,'rows',sprintf('task_%06d.mat',k));
    if ~isfile(rowfile),retry_idx(end+1)=k;end %#ok<AGROW>
end
if ~isempty(retry_idx)
    write_text(fullfile(batchdir,'RETRY_SERIAL.txt'),sprintf('Retrying %d missing tasks serially in main process.\n',numel(retry_idx)));
    for k=retry_idx
        rowfile=fullfile(batchdir,'rows',sprintf('task_%06d.mat',k));
        try
            write_text(fullfile(batchdir,'retry_progress.txt'),sprintf('RETRY %d %s\n',k,labels{k}));
            row=study.run_one(jobs{k},outdir,labels{k});
            label=labels{k};job_index=k;tmp=[rowfile '.tmp.mat'];
            save(tmp,'row','label','job_index','-v7');movefile(tmp,rowfile);
            results{k}=row;
            if isfile(fullfile(outdir,[labels{k} '_BATCH_FAILURE.txt'])),delete(fullfile(outdir,[labels{k} '_BATCH_FAILURE.txt']));end
        catch ME
            write_text(fullfile(batchdir,sprintf('retry_%06d_FAILURE.txt',k)),getReport(ME,'extended','hyperlinks','off'));
        end
    end
end
summary=vertcat(results{:});tmp=fullfile(batchdir,'batch_results.tmp.mat');
save(tmp,'results','summary','labels','-v7');movefile(tmp,fullfile(batchdir,'batch_results.mat'));
meta.status='COMPLETE';meta.numeric_failure_count=sum([summary.numeric_failure]);
meta.completed_UTC=char(datetime('now','TimeZone','UTC'));meta.pids=pids;
enddir=fullfile(batchdir,'code_at_completion');mkdir(enddir);audit.code_manifest(root,enddir);
endmanifest=readtable(fullfile(enddir,'code_manifest.csv'),'TextType','string','Delimiter',',','VariableNamingRule','preserve');
meta.code_unchanged_during_batch=isequal(manifest,endmanifest);
write_text(fullfile(batchdir,'metadata.json'),jsonencode(meta));
write_text(fullfile(batchdir,'DONE.txt'),sprintf('%d/%d rows retained; %d numeric failures (included in returned rows).\n',numel(results),numel(jobs),meta.numeric_failure_count));
fprintf('BATCH %s retained %d rows; numeric failures=%d; evidence=%s\n',phase,numel(results),meta.numeric_failure_count,batchdir);
end

function ids=live_pids(pids,batchdir)
psfile=fullfile(batchdir,'poll_processes.ps1');
write_text(psfile,sprintf('$ids = @(%s)\nforeach ($id in $ids) { if (Get-Process -Id $id -ErrorAction SilentlyContinue) { [Console]::WriteLine($id) } }\n',strjoin(arrayfun(@(x)sprintf('%.0f',x),pids,'UniformOutput',false),',')));
[status,output]=system(sprintf('powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%s"',psfile));
if status~=0
    % Failure to query is not evidence that workers died: preserve them and log.
    write_text(fullfile(batchdir,'POLL_FAILURE.txt'),output);ids=pids;
else,ids=sscanf(output,'%f')';end
end
function s=ps_quote(s),s=['''' strrep(s,'''','''''') ''''];end
function s=matlab_quote(s),s=strrep(strrep(s,'\','/'),'''','''''');end
function write_text(pathname,value)
tmp=[pathname '.tmp'];fid=fopen(tmp,'w');assert(fid>=0,'study:write','Cannot write %s',tmp);
c=onCleanup(@()fclose(fid));fprintf(fid,'%s',value);clear c;movefile(tmp,pathname,'f');
end
