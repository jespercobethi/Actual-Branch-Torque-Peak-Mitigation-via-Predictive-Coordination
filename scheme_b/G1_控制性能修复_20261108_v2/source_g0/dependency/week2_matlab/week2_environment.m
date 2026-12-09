function week2_environment()
root=fileparts(fileparts(mfilename('fullpath')));
info=struct('matlab',version,'optimization_license',license('test','Optimization_Toolbox'),...
 'quadprog_path',which('quadprog'),'linprog_path',which('linprog'),...
 'finish_paths',{which('finish','-all')},'products',{ver});
fid=fopen(fullfile(root,'evidence/environment.json'),'w','n','UTF-8');
fwrite(fid,jsonencode(info),'char');fclose(fid);
fprintf('ENVIRONMENT_COMPLETE optimization=%d quadprog=%s\n',info.optimization_license,info.quadprog_path);
end
