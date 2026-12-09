function [ordered,index]=phase_order(rows,ids,caseIDs)
%PHASE_ORDER Align by explicit case/method identities; reject duplicates/missing.
if isstruct(rows),rows=struct2table(rows);end
ids=string(ids(:));caseIDs=string(caseIDs(:));
assert(istable(rows)&&all(ismember({'case_id','method_id'},rows.Properties.VariableNames)),...
    'repro:phaseIdentityFields','Rows require case_id and method_id.');
assert(numel(unique(ids))==numel(ids)&&numel(unique(caseIDs))==numel(caseIDs),...
    'repro:phaseDuplicateDefinition','Method IDs and frozen case IDs must be unique.');
assert(height(rows)==numel(ids)*numel(caseIDs),'repro:phaseRowBudget','Every declared pair must have exactly one row.');
index=zeros(height(rows),1);j=0;
for n=1:numel(caseIDs)
    for m=1:numel(ids)
        match=find(string(rows.case_id)==caseIDs(n)&string(rows.method_id)==ids(m));
        assert(numel(match)==1,'repro:phasePairIdentity','Case %s / method %s must appear exactly once.',caseIDs(n),ids(m));
        j=j+1;index(j)=match;
    end
end
assert(numel(unique(index))==height(rows),'repro:phaseExtraIdentity','Unexpected or repeated row identities.');
ordered=rows(index,:);
end
