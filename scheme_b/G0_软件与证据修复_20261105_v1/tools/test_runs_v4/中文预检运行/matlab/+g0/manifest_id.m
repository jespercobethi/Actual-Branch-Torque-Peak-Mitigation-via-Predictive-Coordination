function id=manifest_id(root)
f=fullfile(root,'evidence/run_manifest.json');assert(isfile(f),'g0:manifest','Missing run manifest');
z=jsondecode(fileread(f));id=z.manifest_id;assert(ischar(id)&&~isempty(id));
end
