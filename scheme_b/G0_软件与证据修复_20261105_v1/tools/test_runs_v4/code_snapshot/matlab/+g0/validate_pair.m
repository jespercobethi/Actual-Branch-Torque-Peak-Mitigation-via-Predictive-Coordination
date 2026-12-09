function validate_pair(matpath,csvpath,kind)
T=g0.read_artifact_table(matpath,kind);C=readtable(csvpath,'VariableNamingRule','preserve');
assert(height(C)==height(T)&&isequal(C.Properties.VariableNames,T.Properties.VariableNames),'g0:csv','MAT/CSV shape or fields differ');
for key=T.Properties.VariableNames
 a=T.(key{1});b=C.(key{1});
 if isnumeric(a)||islogical(a)
  assert((isnumeric(b)||islogical(b))&&isequal(size(a),size(b)),'g0:csv','CSV numeric type mismatch');
  aa=double(a);bb=double(b);ok=(isnan(aa)&isnan(bb))|(isinf(aa)&aa==bb)|(abs(aa-bb)<=2e-12*max(1,abs(aa)));
  assert(all(ok(:)),'g0:csv','MAT/CSV numeric mismatch in %s',key{1});
 else
  assert(isequal(string(a),string(b)),'g0:csv','MAT/CSV text mismatch in %s',key{1});
 end
end
end
