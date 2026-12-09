function m=metrics(r)
% Protocol audit-v1, shared windows across all methods.
t=r.t; w=r.omega_rpm;
assert(all(isfinite(w(:)))&&all(isfinite(r.Te(:))),'journal:nonfinite','Invalid trajectory');
pre=t>=.15&t<.19; dist=t>=.20&t<=.25; rec=t>=.20&t<=.30; start=t<=.10;
assert(any(pre)&&any(dist)&&any(rec),'journal:window','Missing window');
n=size(w,2); E=[];
for i=1:n-1, for j=i+1:n, E(:,end+1)=w(:,i)-w(:,j); end, end %#ok<AGROW>
m.os=max(0,max(max(w(t<=.15,:)))-r.wref_rpm)/r.wref_rpm*100;
m.dip=max(mean(w(pre,:),1)-min(w(dist,:),[],1));
m.e_start=max(max(abs(E(start,:)))); m.e_dist=max(max(abs(E(dist,:))));
m.e_recovery=max(max(abs(E(rec,:))));
m.e12_dist=max(abs(r.e12_rpm(dist))); m.e13_dist=max(abs(r.e13_rpm(dist)));
m.e23_dist=max(abs(r.e23_rpm(dist))); m.e23_recovery=max(abs(r.e23_rpm(rec)));
m.i_peak=max(hypot(r.id(:),r.iq(:))); m.protocol='audit-v1';
m.pre_min_rpm=min(mean(w(pre,:),1));
m.final_max_error_rpm=max(abs(w(end,:)-r.wref_rpm));
m.track_rmse_rpm=sqrt(mean((w(:)-r.wref_rpm).^2));
end
