function test_native_qp(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
stream=RandStream('mt19937ar','Seed',26110803);max_error=0;max_objective=0;
Hlog=zeros(3,3,1000);glog=zeros(3,1000);lolog=glog;hilog=glog;Tlog=zeros(1,1000);xlog=glog;
for i=1:1000
 R=randn(stream,3);H=R'*R+.01*eye(3);g=10*randn(stream,3,1);
 lo=-abs(randn(stream,3,1));hi=abs(randn(stream,3,1));
 if mod(i,13)==0,lo(3)=hi(3);end
 total=sum(lo)+(sum(hi)-sum(lo))*rand(stream);
 if mod(i,10)==0,total=sum(hi);elseif mod(i,11)==0,total=sum(lo);end
 [a,fa]=qp_box3_mex(H,g,lo,hi,total);
 [b,~]=bweek2.solve_poly_qp3(H,g,lo,hi,total,[],[]);
 assert(~isempty(b)&&max(abs(a-b))<1e-6,'g1:nativeQP','Native/polygon solution mismatch');
 assert(abs(sum(a)-total)<1e-9&&all(a>=lo-1e-9)&all(a<=hi+1e-9));
 max_error=max(max_error,max(abs(a-b)));max_objective=max(max_objective,abs(fa-(.5*b'*H*b+g'*b)));
 Hlog(:,:,i)=H;glog(:,i)=g;lolog(:,i)=lo;hilog(:,i)=hi;Tlog(i)=total;xlog(:,i)=a;
end
invalid=0;
for type=1:5
 caught=false;
 try
  H=eye(3);g=zeros(3,1);lo=-ones(3,1);hi=ones(3,1);total=0;
  if type==1,H=sparse(H);elseif type==2,H(1,2)=.1;elseif type==3,H(:)=NaN;elseif type==4,total=4;else,H=-eye(3);end
  z=qp_box3_mex(H,g,lo,hi,total); %#ok<NASGU>
 catch ME,caught=startsWith(ME.identifier,'g1:');end
 assert(caught,'g1:nativeInvalid','Invalid native input was not refused');invalid=invalid+1;
end
report=struct('status','PASS_NATIVE_QP_CROSSCHECK','random_QPs',1000,'invalid_inputs_refused',invalid,...
 'maximum_vector_difference',max_error,'maximum_objective_difference',max_objective,...
 'reference','Independent MATLAB convex polygon solution; degenerate faces included','matlab_version',version);
bweek2.write_json(fullfile(root,'evidence/native_qp_checks.json'),report);
save(fullfile(root,'evidence/native_qp_independent_inputs.mat'),'Hlog','glog','lolog','hilog','Tlog','xlog','-v7');disp(report);
end
