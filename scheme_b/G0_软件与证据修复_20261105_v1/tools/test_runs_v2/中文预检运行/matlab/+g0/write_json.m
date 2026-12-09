function write_json(path,data)
tmp=[path '.partial'];fid=fopen(tmp,'w','n','UTF-8');assert(fid>0);fprintf(fid,'%s',jsonencode(data));fclose(fid);movefile(tmp,path,'f');
end
