function hex=sha256_file(path)
f=fopen(path,'rb');assert(f>=0,'bweek4:file','Cannot read %s',path);c=onCleanup(@()fclose(f));bytes=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(bytes);v=typecast(md.digest(),'uint8');hex=lower(reshape(dec2hex(v,2)',1,[]));
end
