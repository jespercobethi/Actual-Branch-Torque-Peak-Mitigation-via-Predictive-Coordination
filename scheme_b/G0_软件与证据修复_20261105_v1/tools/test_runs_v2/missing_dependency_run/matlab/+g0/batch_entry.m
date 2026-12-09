function batch_entry(command,receipt)
try
 evalin('base',command);
 if ~isempty(receipt),g0.write_json(receipt,struct('completed',true,'command',command));end
 return;
catch ME
 fprintf(2,'%s\n',getReport(ME,'extended','hyperlinks','off'));
 if ~isempty(receipt),g0.write_json([receipt '.FAILED.json'],struct('completed',false,'identifier',ME.identifier,'report',getReport(ME,'extended','hyperlinks','off')));end
 rethrow(ME);
end
end
