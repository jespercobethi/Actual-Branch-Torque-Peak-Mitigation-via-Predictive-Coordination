function test_final_MEX_session(session)
root=fileparts(fileparts(mfilename('fullpath')));assert(ismember(session,[1 2]));
groups={{'S001','S005','S009'},{'S013','V039','V067'}};cases=groups{session};rows={};alltimes=[];
for j=1:numel(cases)
 caseid=cases{j};q=load(fullfile('E:/B_five_optimization_20261110_v6/inputs_observed96',[caseid '_metadata.mat']),'cfg');cfg=q.cfg;
 a=read_final_output(fullfile('D:/B_final_equivalence_20261111_v25_v3',[caseid '.bin']));count=size(a.packet,1);t=(0:count-1)'*.001;s=cfg.scenario;v=(t-s.reference_start)/s.reference_duration;z=min(max(v,0),1);
 angle=s.reference_amplitude*(10*z.^3-15*z.^4+6*z.^5);speed=s.reference_amplitude/s.reference_duration*(30*z.^2-60*z.^3+30*z.^4);speed(v<=0|v>=1)=0;
 cap=repmat(s.capacity_schedule(1,2:end),count,1);delayed=max(0,t-s.report_delay);for k=2:size(s.capacity_schedule,1),mask=delayed>=s.capacity_schedule(k,1);cap(mask,:)=repmat(s.capacity_schedule(k,2:end),sum(mask),1);end
 state=zeros(0,1);erriq=0;errdiag=0;times=zeros(count,1);idx=setdiff(1:80,75);
 for k=1:count
  timer=tic;[iq,state,d]=bfinal.step(double(a.measurements(1+10*(k-1),:))',[angle(k);speed(k)],double(cap(k,:))',state);times(k)=toc(timer)*1000;
  expectediq=a.iq_requested(1+10*(k-1),:);erriq=max(erriq,max(abs(iq(:)-expectediq(:))));expected=a.packet(k,:)';assert(isequal(isnan(d(idx)),isnan(expected(idx))));finite=idx(isfinite(expected(idx)));errdiag=max(errdiag,max(abs(d(finite)-expected(finite))));
 end
 assert(erriq<=1e-6&&errdiag<=1e-3&&all(isfinite(state)),'bfinal:FrameEquivalence','MEX frame mismatch');
 rows{end+1}=struct('case_id',caseid,'outer_updates',count,'maximum_iq_difference_A',erriq,'maximum_diagnostic_difference',errdiag,'p99_MATLAB_actor_call_ms',prctile(times,99),'maximum_MATLAB_actor_call_ms',max(times),'cold_first_call_ms',times(1));alltimes=[alltimes;times]; %#ok<AGROW>
 fprintf('FINAL_MEX_EQUIVALENT %s iq=%.12g diagnostic=%.12g\n',caseid,erriq,errdiag);
end
report=struct('status','PASS_3_OLD_TASKS_18000_MEX_FRAMES','session',session,'matlabroot',matlabroot,'version',version,'rows',{rows},'total_updates',numel(alltimes),'pure_actor_timing_includes_MATLAB_gateway',true,'full_stack_1ms_certified_by_this_test',false,'new_statistical_control_units',0);
fid=fopen(fullfile(root,'reports',sprintf('final_MEX_session%d.json',session)),'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));fwrite(fid,jsonencode(report),'char');
end
