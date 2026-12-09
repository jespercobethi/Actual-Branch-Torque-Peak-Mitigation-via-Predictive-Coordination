function rec=commit_task(root,folder,label,kind)
% Commit marker is written LAST. The MAT is the durable transaction payload.
a=g0.artifacts(folder,label,kind);assert(~isfile(a.done),'g0:overwrite','Refuse overwrite committed task');
[T,z]=g0.read_artifact_table(a.mat,kind);writetable(T,a.csvpartial);movefile(a.csvpartial,a.csv,'f');g0.validate_pair(a.mat,a.csv,kind);
rec=struct('status','DONE','label',label,'kind',kind,'manifest_id',g0.manifest_id(root));
if strcmp(kind,'trajectory')
 rec.wall_seconds=z.row.wall_seconds;rec.regression=z.regression;rec.numeric_failure_steps=z.row.numeric_failure_steps;
 rec.candidate_numeric_failures=z.row.candidate_numeric_failures;rec.legacy_failure=z.row.legacy_software_failure;
else,rec.rows=height(T);end
rec.mat_sha256=g0.sha256(a.mat);rec.csv_sha256=g0.sha256(a.csv);rec.mat_bytes=dir(a.mat).bytes;rec.csv_bytes=dir(a.csv).bytes;
g0.write_json(a.done,rec);
end
