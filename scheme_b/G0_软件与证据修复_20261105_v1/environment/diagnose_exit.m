function diagnose_exit(outpath,cleanpath)
if nargin<2,cleanpath=false;end
r=struct();r.version=version;r.matlabroot=matlabroot;r.prefdir=prefdir;r.userpath=userpath;
r.MATLAB_PREFDIR_env=getenv('MATLAB_PREFDIR');r.initial_pwd=pwd;r.exit=which('exit','-all');
r.finish=which('finish','-all');r.startup=which('startup','-all');r.Settings=which('Settings','-all');
r.initial_path=path;r.cleanpath_requested=cleanpath;
if cleanpath
 restoredefaultpath;
 r.clean_path=path;r.clean_exit=which('exit','-all');r.clean_Settings=which('Settings','-all');
end
r.completed_body=true;
fid=fopen(outpath,'w');assert(fid>=0);fwrite(fid,jsonencode(r),'char');fclose(fid);
disp('DIAGNOSE_BODY_COMPLETED');
end
