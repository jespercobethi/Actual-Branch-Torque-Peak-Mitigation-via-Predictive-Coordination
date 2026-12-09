function a=artifacts(folder,label,kind)
a.mat=fullfile(folder,[label '.mat']);a.done=fullfile(folder,[label '_DONE.json']);a.failed=fullfile(folder,[label '_FAILED.json']);
if strcmp(kind,'trajectory'),suffix='_metrics.csv';else,assert(strcmp(kind,'window'));suffix='_errors.csv';end
a.csv=fullfile(folder,[label suffix]);a.csvpartial=fullfile(folder,[label '.partial' suffix]);
end
