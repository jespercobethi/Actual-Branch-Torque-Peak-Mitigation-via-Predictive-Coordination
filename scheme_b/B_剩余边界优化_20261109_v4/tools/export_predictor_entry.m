root='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B_剩余边界优化_20261109_v4';addpath([root '/src']);setup_g1();
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');q=load(fullfile(old,'results/calibration/K001__blade_handoff.mat'),'r');r=q.r;P=r.cfg.controller;
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);cache=g1switch.make_cache(P,p.nodes_s,o,'blade_handoff');model=bweek2.predictor_nodes(P,p.nodes_s);
ix=5001;di=r.motion(501);y=pitch.measurements(r.measurements(ix,:)',3);[at,av,x0]=bweek2.predict_nodes(y,di.estimated_branch_torque,di.g1_predictor_load_Nm,P,model);
save(fullfile(root,'evidence/matlab_predictor_export.mat'),'P','cache','model','di','y','x0','at','av','-v7');fprintf('MODEL EXPORT COMPLETE\n');
