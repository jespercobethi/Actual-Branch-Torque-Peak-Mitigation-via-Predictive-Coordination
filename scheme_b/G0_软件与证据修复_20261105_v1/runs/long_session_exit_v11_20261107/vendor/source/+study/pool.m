function p=pool(outdir)
% Bounded local computational parallelism; no agent delegation, no global config.
p=gcp('nocreate');
if isempty(p)
    cluster=parcluster('local');folder=fullfile(outdir,'parallel_jobs');mkdir(folder);cluster.JobStorageLocation=folder;
    p=parpool(cluster,6);
end
end
