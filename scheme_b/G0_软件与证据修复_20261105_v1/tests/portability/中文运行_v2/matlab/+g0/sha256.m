function out=sha256(path)
fid=fopen(path,'rb');assert(fid>0,'g0:file','Cannot read %s',path);c=onCleanup(@()fclose(fid));b=fread(fid,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(typecast(b,'int8'));out=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2)',1,[]));
end
