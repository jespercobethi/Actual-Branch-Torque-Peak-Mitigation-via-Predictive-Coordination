function test_mex_session(session)
root=fileparts(fileparts(fileparts(mfilename('fullpath'))));plan=jsondecode(fileread(fullfile(root,'config/g1_v37_validation_protocol.json')));interface=jsondecode(fileread(fullfile(root,'evidence/g1_reverse_repair_20261112_v36/matlab_interface_frozen.json')));development=jsondecode(fileread(fullfile(plan.evidence,'mex_expected_frames.json')));groups={{'S001','S005','S009'},{'S013','V039','V067'}};cases=groups{session};rows={};
for j=1:numel(cases)
 caseid=cases{j};artifact=development.artifacts(strcmp({development.artifacts.case},caseid));assert(numel(artifact)==1);assert(strcmpi(g1v37.sha256_file(artifact.output),artifact.sha256));a=g1v37.read_actor_output(artifact.output);q=load(fullfile('E:/B_scheme_workspaces_C_to_E_20261111_v1/future_experiments/B_G1_reverse_repair_20261112_v36/inputs',[caseid '_metadata.mat']),'cfg');cfg=q.cfg;count=size(a.packet,1);t=(0:count-1)'*.001;s=cfg.scenario;v=(t-s.reference_start)/s.reference_duration;z=min(max(v,0),1);
 angle=s.reference_amplitude*(10*z.^3-15*z.^4+6*z.^5);speed=s.reference_amplitude/s.reference_duration*(30*z.^2-60*z.^3+30*z.^4);speed(v<=0|v>=1)=0;
 cap=repmat(s.capacity_schedule(1,2:end),count,1);delayed=max(0,t-s.report_delay);for k=2:size(s.capacity_schedule,1),mask=delayed>=s.capacity_schedule(k,1);cap(mask,:)=repmat(s.capacity_schedule(k,2:end),sum(mask),1);end
 state=zeros(0,1);erriq=0;errdiag=0;times=zeros(count,1);idx=setdiff(1:size(a.packet,2),75);
 for k=1:count
  timer=tic;[iq,state,d]=g1v37.step(double(a.measurements(1+10*(k-1),:))',[angle(k);speed(k)],double(cap(k,:))',state);times(k)=toc(timer)*1000;expectediq=a.iq_requested(1+10*(k-1),:);erriq=max(erriq,max(abs(iq(:)-expectediq(:))));expected=a.packet(k,:)';assert(isequal(isnan(d(idx)),isnan(expected(idx))));finite=idx(isfinite(expected(idx)));errdiag=max(errdiag,max(abs(d(finite)-expected(finite))));
 end
 assert(erriq<=interface.frame_tolerances.iq_A&&errdiag<=interface.frame_tolerances.diagnostics&&all(isfinite(state)));rows{end+1}=struct('case_id',caseid,'outer_updates',count,'maximum_iq_difference_A',erriq,'maximum_diagnostic_difference',errdiag,'actor_call_p99_ms',prctile(times,99),'actor_call_max_ms',max(times),'cold_first_call_ms',times(1));fprintf('ROUND_MEX_EQUIVALENT %s iq=%.12g diagnostics=%.12g\n',caseid,erriq,errdiag); %#ok<AGROW>
end
report=struct('status','PASS_18000_MEX_FRAME_REPLAY','session',session,'version',version,'matlabroot',matlabroot,'rows',{rows},'timing_scope','ActorMATLABgatewayonly, notfull1mschain','new_statistical_units',0,'natural_exit_pending',true);fid=fopen(fullfile(plan.reports,sprintf('mex_session%d.json',session)),'w','n','UTF-8');assert(fid>=0);c=onCleanup(@()fclose(fid));fwrite(fid,jsonencode(report),'char');
end
