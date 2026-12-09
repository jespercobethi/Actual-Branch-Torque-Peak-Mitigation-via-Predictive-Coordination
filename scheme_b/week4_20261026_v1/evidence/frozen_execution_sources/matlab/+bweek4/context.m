function q=context(y,ref,P,tauhat,disturbance,previous_prediction,reported)
J=P.Jbeta+sum(P.J.*P.N.^2);friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
support=-J*disturbance+friction;capacity=sum(abs(reported).*P.N.*P.Kt);
q.raw_error_deg=abs(ref.beta-y.beta)*180/pi;q.speed_deg_s=y.beta_dot*180/pi;
q.support_Nm=support;q.capacity_Nm=capacity;q.utilization=abs(support)/max(capacity,1);
q.id=1+double(q.utilization>.85||q.raw_error_deg>.05||q.speed_deg_s<-.05);
q.consistency_Nm=NaN;
if ~isempty(previous_prediction),q.consistency_Nm=max(abs(tauhat(:)-previous_prediction(:)));end
end
