function write_json(path,value)
fid=fopen(path,'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));
fwrite(fid,jsonencode(value),'char');
end

