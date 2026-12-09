function diagnose_exit_call(outpath,mode)
r=struct('mode',mode,'body_completed',false,'prefdir',prefdir);
if strcmp(mode,'settings_preload')
 try,s=settings;r.settings_class=class(s);r.settings_preload='PASS';catch ME,r.settings_preload='FAILED';r.preload_report=getReport(ME,'extended','hyperlinks','off');end
elseif strcmp(mode,'parallel_preload')
 try,s=parallel.Settings;r.settings_class=class(s);r.settings_preload='PASS';catch ME,r.settings_preload='FAILED';r.preload_report=getReport(ME,'extended','hyperlinks','off');end
elseif strcmp(mode,'without_parallel')
 parts=strsplit(path,pathsep);for i=1:numel(parts),if contains(parts{i},[filesep 'parallel' filesep]),rmpath(parts{i});end;end
 r.Settings_after=which('Settings','-all');
end
r.body_completed=true;writeit(outpath,r);disp('EXPLICIT_EXIT_NEXT');
try
 exit;
catch ME
 r.explicit_exit_returned_error=true;r.exit_identifier=ME.identifier;r.exit_message=ME.message;
 r.exit_report=getReport(ME,'extended','hyperlinks','off');r.exit_stack=ME.stack;writeit(outpath,r);disp(r.exit_report);
end
end
function writeit(file,r)
f=fopen(file,'w');assert(f>=0);fwrite(f,jsonencode(r),'char');fclose(f);
end
