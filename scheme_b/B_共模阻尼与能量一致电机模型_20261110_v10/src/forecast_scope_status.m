function [scope,confirmedOutside,unknown]=forecast_scope_status(domain_code)
% Domain membership is an empirical applicability check, not a safety proof.
assert(ismatrix(domain_code)&&size(domain_code,2)==10&&all(ismember(domain_code(:),[0 1 2])),'B10:DomainCodes','Expected10explicit feature codes0/1/2');
confirmedOutside=any(domain_code==1,2);unknown=any(domain_code==2,2);scope=zeros(size(domain_code,1),1);scope(unknown)=2;scope(confirmedOutside)=1;
end
