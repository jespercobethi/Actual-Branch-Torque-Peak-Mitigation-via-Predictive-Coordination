addpath('D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\复跑与程序审计_20261105_v1\replay_week4/matlab');
run_week4_window_audit('calibration',2,2);run_week4_window_audit('validation',2,2);
bweek2.write_json('D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\复跑与程序审计_20261105_v1\replay_week4\logs\window_audits_2_COMPLETE.json',struct('completed',true,'phase','window_audits','worker',2));