function [P,id]=ablation(P,index)
% Same frozen dynamic gains; all variants retain local physical limits and measured-input ESO.
ids={'no_capacity_no_prediction','capacity_only','prediction_only','full','no_movement','no_upper_backcalc'};
P.use_capacity=true;P.use_prediction=true;P.use_movement=true;P.use_antiwindup=true;
if index==1,P.use_capacity=false;P.use_prediction=false;end
if index==2,P.use_prediction=false;end
if index==3,P.use_capacity=false;end
if index==5,P.use_movement=false;end
if index==6,P.use_antiwindup=false;end
id=ids{index};
end
