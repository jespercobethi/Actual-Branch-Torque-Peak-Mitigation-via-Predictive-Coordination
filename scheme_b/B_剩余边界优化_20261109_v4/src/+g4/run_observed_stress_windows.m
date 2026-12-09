function run_observed_stress_windows()
root=setup_g1();cd(root);old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');h=[.001 .005 .01 .02 .03];out=fullfile(root,'results/expanded_cal_stress_windows');assert(~isfolder(out));mkdir(out);
for i=1:16
 label=sprintf('S%03d__blade_handoff',i);file=fullfile(old,'results/stress',[label '.mat']);done=jsondecode(fileread(fullfile(old,'results/stress',[label '.DONE.json'])));assert(strcmp(done.sha256,bweek4.sha256_file(file)));
 q=load(file,'r');r=q.r;[rows,windows,checks]=g1audit.held_error(r,h);T=struct2table([rows{:}]);C=struct2table([checks{:}]);assert(all(C.passed));context=zeros(height(T),1);
 for j=1:height(T),mi=round(T.start_s(j)/.001)+1;context(j)=r.motion(mi).w4_context;end
 T.context=context;T.variant=repmat({'blade_handoff'},height(T),1);target=fullfile(out,[label '.mat']);save(target,'T','C','windows','-v7');writetable(T,fullfile(out,[label '_errors.csv']));
 bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('mat_sha256',bweek4.sha256_file(target),'source_mat_sha256',done.sha256,'windows',height(C),'node_rows',height(T),'role','observed-only expanded monitor calibration'));
 bweek2.write_json(fullfile(root,'evidence/stress_cal_windows_progress.json'),struct('completed',i,'total',16));fprintf('OBSERVED STRESS WINDOWS %d/16\n',i);
end
end
