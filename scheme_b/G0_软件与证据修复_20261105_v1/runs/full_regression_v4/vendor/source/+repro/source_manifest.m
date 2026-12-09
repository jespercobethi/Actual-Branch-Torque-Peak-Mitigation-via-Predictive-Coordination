function T=source_manifest(paths)
%SOURCE_MANIFEST Hash only declared consumed inputs, never modify source data.
paths=sort(unique(cellstr(string(paths(:)))));records=struct('path',{},'bytes',{},'sha256',{});
for k=1:numel(paths)
    pathname=paths{k};assert(isfile(pathname),'repro:sourceMissing','Missing source %s',pathname);
    fid=fopen(pathname,'rb');assert(fid>=0,'repro:read','Cannot read source %s',pathname);
    closer=onCleanup(@()fclose(fid));md=java.security.MessageDigest.getInstance('SHA-256');count=0;
    while true
        bytes=fread(fid,1024*1024,'*uint8');if isempty(bytes),break;end
        md.update(typecast(bytes,'int8'));count=count+numel(bytes);
    end
    clear closer
    hash=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
    records(end+1)=struct('path',pathname,'bytes',count,'sha256',hash); %#ok<AGROW>
end
T=struct2table(records);
end
