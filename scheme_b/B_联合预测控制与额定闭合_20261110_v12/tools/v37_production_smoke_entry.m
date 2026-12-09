b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));
r=run_g1_v37_production('promotion_smoke_20261112',{'V003','V059','S012'});
assert(r.cases==3);
for k=1:numel(r.rows)
 p=r.rows{k}.output;
 assert(strcmpi(p(1:2),'E:'));assert(strcmpi(g1v37.sha256_file(p),r.rows{k}.sha256));delete(p);assert(~isfile(p));
end
r.temporary_dense_outputs_removed=true;
fid=fopen(fullfile(root,'reports/g1_reverse_repair_20261112_v36/production_entry_smoke.json'),'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));fwrite(fid,jsonencode(r),'char');
