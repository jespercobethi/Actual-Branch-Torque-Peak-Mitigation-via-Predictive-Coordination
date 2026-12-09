function q=context(y,ref,P,tauhat,disturbance,previous_prediction,reported,guard)
% Context and admission share one versioned guard configuration.
assert(nargin==8,'bweek4:guardContract','Pass the validated guard configuration');
J=P.Jbeta+sum(P.J.*P.N.^2);friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
support=-J*disturbance+friction;capacity=sum(abs(reported).*P.N.*P.Kt);
q.raw_error_deg=abs(ref.beta-y.beta)*180/pi;q.speed_deg_s=y.beta_dot*180/pi;
q.support_Nm=support;q.capacity_Nm=capacity;q.utilization=abs(support)/max(capacity,1);
q.task_block=q.utilization>guard.load_utilization_max||q.raw_error_deg>guard.raw_error_deg||q.speed_deg_s<-guard.reverse_speed_deg_s;
q.id=1+double(q.task_block);
q.consistency_Nm=NaN;
if ~isempty(previous_prediction),q.consistency_Nm=max(abs(tauhat(:)-previous_prediction(:)));end
end
