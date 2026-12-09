from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'src/+g1audit';folder.mkdir(exist_ok=True)
s=(ROOT/'source_g0/dependency/week3_matlab/+bweek3/held_error.m').read_text(encoding='utf-8-sig')
old="[at,~]=bweek2.predict_nodes(y,di.estimated_branch_torque,-J*di.disturbance_accel,P,model);\n pred=at;for j=1:numel(h),pred(:,j)=pred(:,j)+model.Btau(:,:,j)*di.U_requested';end"
assert old in s
new="""Mhat=-J*di.disturbance_accel;
 if ~strcmp(r.b_variant,'window_cost')
  Mhat=(1-di.g1_activation)*Mhat+di.g1_activation*di.g1_blade_load_est_Nm;
 end
 [at,~]=bweek2.predict_nodes(y,di.estimated_branch_torque,Mhat,P,model);
 independent=at;for j=1:numel(h),independent(:,j)=independent(:,j)+model.Btau(:,:,j)*di.U_requested';end
 pred=di.b_node_predictions;
 assert(max(abs(pred-independent),[],'all')<1e-4,'g1audit:predictor','Stored executed predictor differs from its declared nominal/support model');"""
s=s.replace(old,new)
(folder/'held_error.m').write_text(s,encoding='utf-8')
print('offline held-input auditor uses the executed policy predictor; true future events remain offline only')
