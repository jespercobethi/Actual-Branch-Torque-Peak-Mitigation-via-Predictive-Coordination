function [root,outdir,cleanup]=start_run(stage)
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));
outdir=fullfile(root,'results',[stage '_' char(datetime('now','Format','yyyyMMdd_HHmmss_SSS'))]);mkdir(outdir);
diary(fullfile(outdir,'run.log'));cleanup=onCleanup(@()diary('off'));
audit.code_manifest(root,outdir);
manifest=readtable(fullfile(outdir,'code_manifest.csv'),'TextType','string','Delimiter',',','VariableNamingRule','preserve');
files=cellstr(erase(manifest{:,1},string([root filesep])));
zip(fullfile(outdir,'source_snapshot.zip'),files,root);
fid=fopen(fullfile(root,'results',['LATEST_' upper(stage) '.txt']),'w');fprintf(fid,'%s',outdir);fclose(fid);
end
