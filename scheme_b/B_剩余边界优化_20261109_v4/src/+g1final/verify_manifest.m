function verify_manifest(root,file)
m=jsondecode(fileread(fullfile(root,file)));
for i=1:numel(m.files)
 f=m.files(i);p=fullfile(root,f.path);
 assert(isfile(p)&&strcmpi(bweek4.sha256_file(p),f.sha256),'g1final:sourceChanged','Frozen source/config changed: %s',f.path);
end
end
