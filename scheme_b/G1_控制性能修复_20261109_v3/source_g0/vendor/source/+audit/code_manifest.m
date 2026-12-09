function code_manifest(root,outdir)
files=dir(fullfile(root,'**','*.m')); records=struct('path',{},'sha256',{});
for k=1:numel(files)
    name=fullfile(files(k).folder,files(k).name);
    fid=fopen(name,'rb'); bytes=fread(fid,Inf,'*uint8'); fclose(fid);
    md=java.security.MessageDigest.getInstance('SHA-256'); md.update(typecast(bytes,'int8'));
    hash=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
    records(end+1)=struct('path',name,'sha256',hash); %#ok<AGROW>
end
writetable(struct2table(records),fullfile(outdir,'code_manifest.csv'));
end
