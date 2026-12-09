function q=intervention_metrics(U,Ub,blend,vector_tolerance,total_tolerance)
assert(numel(U)==3&&numel(Ub)==3&&all(isfinite([U(:);Ub(:)])));
q.vector_difference_max_Nm=max(abs(U(:)-Ub(:)));
q.total_difference_Nm=sum(U)-sum(Ub);
q.vector_intervened=blend>0&&q.vector_difference_max_Nm>vector_tolerance;
q.total_intervened=blend>0&&abs(q.total_difference_Nm)>total_tolerance;
end
