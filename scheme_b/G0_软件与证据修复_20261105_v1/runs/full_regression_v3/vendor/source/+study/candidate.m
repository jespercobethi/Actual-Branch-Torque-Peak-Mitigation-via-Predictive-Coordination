function [P,method]=candidate(index,choice)
% Equal 12-candidate budgets: 4 bandwidths x 3 position gains.
[~,base]=study.methods();method=base{index};cfg=pitch.parameters();P=cfg.controller;
band=[6 12 18 24];pos=[1.6 2.4 3.2];[ii,jj]=ind2sub([4 3],choice);
P.position_gain=pos(jj);P.capacity_projection=true;
if index==2
    gains=[14 28 42 56];P.adrc_wc=gains(ii);P.adrc_wo=2.5*gains(ii);
elseif index<=3
    P.wc=band(ii);
else
    P=coord.defaults(P);P.position_gain=pos(jj);P.common_wc=band(ii);P.common_wo=2.5*band(ii);
    P.use_prediction=index==5;
end
end
