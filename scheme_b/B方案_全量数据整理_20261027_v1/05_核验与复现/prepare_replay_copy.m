function prepare_replay_copy(version_folder,destination)
% Make a new replay copy and rewrite ONLY the obsolete root prefix in copied configs.
bundle=fileparts(fileparts(mfilename('fullpath')));current_root=fileparts(bundle);
allowed={'week2_20261025_v1','week3_20261026_v1','week3_20261026_v2','week4_20261026_v1'};
assert(ismember(version_folder,allowed),'catalog:version','Choose an existing week version');
assert(~isfolder(destination)&&~isfile(destination),'catalog:destination','Destination must not exist');
source=fullfile(current_root,version_folder);assert(isfolder(source));mkdir(destination);
old_root='D:\三电机设计与实际支路峰值约束';
for name={'matlab','config','vendor','dependency'}
 p=fullfile(source,name{1});if isfolder(p),copyfile(p,fullfile(destination,name{1}));end
end
for name={'results','logs','reports','evidence'},mkdir(fullfile(destination,name{1}));end
files=dir(fullfile(destination,'config','*'));changed={};
for k=1:numel(files)
 if files(k).isdir,continue;end
 p=fullfile(files(k).folder,files(k).name);[~,~,ext]=fileparts(p);
 if strcmp(ext,'.mat')
  a=load(p);b=rebase(a,old_root,current_root);if ~isequaln(a,b),save(p,'-struct','b','-v7');check=load(p);assert(isequaln(check,b));changed{end+1}=files(k).name;end
 elseif strcmp(ext,'.json')
  a=jsondecode(fileread(p));b=rebase(a,old_root,current_root);if ~isequaln(a,b),write(p,b);changed{end+1}=files(k).name;end
 end
end
receipt=struct('operation','NEW_COPY_ONLY','original_root',source,'destination',destination,'old_prefix',old_root,...
 'new_prefix',current_root,'changed_config_files',{changed},'numeric_and_nonmatching_values_preserved',true,...
 'simulation_run',false,'scope','Original frozen source unchanged; historical MAT/JSON provenance retained in source archive.');
write(fullfile(destination,'evidence/path_rebase_receipt.json'),receipt);disp(receipt);
end
function out=rebase(in,old,new)
out=in;
if isstruct(in)
 fields=fieldnames(in);for i=1:numel(in),for j=1:numel(fields),out(i).(fields{j})=rebase(in(i).(fields{j}),old,new);end;end
elseif iscell(in)
 for i=1:numel(in),out{i}=rebase(in{i},old,new);end
elseif ischar(in)
 out=strrep(strrep(in,old,new),strrep(old,'\','/'),strrep(new,'\','/'));
elseif isstring(in)
 out=replace(replace(in,string(old),string(new)),string(strrep(old,'\','/')),string(strrep(new,'\','/')));
end
end
function write(file,data)
fid=fopen(file,'w','n','UTF-8');assert(fid>0);fprintf(fid,'%s',jsonencode(data));fclose(fid);
end
