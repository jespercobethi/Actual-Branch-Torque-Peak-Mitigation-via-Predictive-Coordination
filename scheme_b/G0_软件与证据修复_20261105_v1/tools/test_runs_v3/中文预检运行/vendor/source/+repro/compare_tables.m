function checks=compare_tables(actual,expected,label,atol,rtol)
%COMPARE_TABLES Fail on row/schema/order drift and compare finite numeric data.
if nargin<4,atol=1e-9;end;if nargin<5,rtol=1e-10;end
checks=struct('name',{},'pass',{},'value',{},'criterion',{});
schema=isequal(actual.Properties.VariableNames,expected.Properties.VariableNames)&&height(actual)==height(expected);
append([label '_schema'],schema,double(schema),'identical ordered columns and row count');
if ~schema,return;end
for k=1:width(actual)
    name=actual.Properties.VariableNames{k};a=actual.(name);b=expected.(name);
    if (isnumeric(a)||islogical(a))&&(isnumeric(b)||islogical(b))
        a=double(a);b=double(b);finite=isfinite(a)&isfinite(b);
        special=isequal(isnan(a),isnan(b))&&isequal(isinf(a),isinf(b))&&all(a(isinf(a))==b(isinf(b)));
        delta=abs(a(finite)-b(finite));tolerance=atol+rtol*abs(b(finite));
        pass=special&&all(delta<=tolerance);value=0;if ~isempty(delta),value=max(delta);end
        append([label '_' name],pass,value,sprintf('abs <= %.3g + %.3g*abs(reference); NaN/Inf masks identical',atol,rtol));
    else
        pass=isequal(string(a),string(b));append([label '_' name],pass,double(pass),'text values and order identical');
    end
end
    function append(name,pass,value,criterion)
        checks(end+1)=struct('name',name,'pass',logical(pass),'value',value,'criterion',criterion);
    end
end
