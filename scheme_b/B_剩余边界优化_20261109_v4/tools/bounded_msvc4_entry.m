b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));assert(batchStartupOptionUsed);addpath(fullfile(root,'src'));setup_g1();
chunk=str2double(getenv('B4_BOUND_CHUNK'));runid=getenv('B4_BOUND_RUN_ID');gbatch4.run_chunk(root,chunk,runid);
% Complete all output writes, release numerical temporaries and unload our
% unlocked native modules before MATLAB tears down its broader process state.
clear mex;
[~,loaded]=inmem('-completenames');assert(~any(contains(loaded,'frozen_msvc_')),'Controller MEX remained loaded');
bweek2.write_json(fullfile(root,'results',runid,'chunks',sprintf('%03d_CLEANUP_DONE.json',chunk)),struct('controller_modules_unloaded',true,'pre_exit_audit_wait',false,'natural_exit_pending',true));
fprintf('BOUNDED_CHUNK_RETURNING_FOR_NATURAL_EXIT\n');
