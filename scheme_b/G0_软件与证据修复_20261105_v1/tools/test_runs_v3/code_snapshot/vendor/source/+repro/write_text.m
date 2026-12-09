function write_text(pathname,value)
fid=fopen(pathname,'w','n','UTF-8');assert(fid>=0,'repro:write','Cannot write %s',pathname);
cleanup=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s',value);
end
