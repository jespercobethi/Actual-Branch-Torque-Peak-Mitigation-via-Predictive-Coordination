function ready=task_ready(root,folder,label,kind)
% A filename alone never means completed. No FAILED task is silently retried.
a=g0.artifacts(folder,label,kind);ready=false;
assert(~isfile(a.failed),'g0:failedTask','FAILED receipt exists; explicit reviewed retry/new run required: %s',a.failed);
if isfile(a.done)
 r=jsondecode(fileread(a.done));assert(strcmp(r.manifest_id,g0.manifest_id(root)),'g0:manifestMismatch','Task manifest mismatch');
 assert(isfile(a.mat)&&isfile(a.csv),'g0:committedMissing','Committed artifact missing; do not silently skip or rerun');
 assert(strcmp(r.mat_sha256,g0.sha256(a.mat))&&strcmp(r.csv_sha256,g0.sha256(a.csv)),'g0:committedCorrupt','Committed artifact hash mismatch');
 g0.validate_pair(a.mat,a.csv,kind);ready=true;return
end
if isfile(a.mat)
 % Interrupted AFTER atomic MAT commit but BEFORE CSV/DONE: regenerate from MAT.
 try,g0.read_artifact_table(a.mat,kind);
 catch ME
  error('g0:uncommittedCorrupt','Uncommitted MAT invalid; preserve for reviewed recovery: %s (%s)',a.mat,ME.message);
 end
 g0.commit_task(root,folder,label,kind);ready=true;fprintf('RECOVERED_ARTIFACTS %s\n',label);
elseif isfile(a.csv)
 error('g0:orphanCSV','CSV without durable MAT; preserve for reviewed recovery: %s',a.csv);
end
end
