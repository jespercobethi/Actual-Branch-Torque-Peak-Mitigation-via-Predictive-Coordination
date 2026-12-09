function g0_clean_batch_entry(command,receipt)
error('g0:RejectedExperimentalEntry','Experimental function entry is rejected after native exit failures. Use base-level g0_runtime_settings=settings; CODE with natural -batch exit.');
% Work-side batch entry. Initialize settings and let -batch exit naturally.
% No installation or user preference files are modified.
report=struct('schema_version','g0_batch_v3','command',command,'status','STARTED',...
 'exit_route','natural -batch return after settings initialization and receipt commit');
exitcode=0;timer=tic;failure=[];
try
 runtime_settings=settings; % MathWorks R2021b headless exit workaround; initialize only.
 report.settings_initialization_class=class(runtime_settings);
 evalin('base',command);
 report.status='COMPLETED';
catch ME
 exitcode=1;failure=ME;report.status='FAILED';report.identifier=ME.identifier;
 report.message=ME.message;report.error_report=getReport(ME,'extended','hyperlinks','off');
 fprintf(2,'%s\n',report.error_report);
end
report.wall_seconds=toc(timer);report.requested_exit_code=exitcode;
temporary=[receipt '.partial'];fid=fopen(temporary,'w');
if fid<0,error('g0:receipt','Cannot write batch receipt');end
fwrite(fid,jsonencode(report),'char');fclose(fid);movefile(temporary,receipt,'f');
if ~isempty(failure),rethrow(failure);end
end
