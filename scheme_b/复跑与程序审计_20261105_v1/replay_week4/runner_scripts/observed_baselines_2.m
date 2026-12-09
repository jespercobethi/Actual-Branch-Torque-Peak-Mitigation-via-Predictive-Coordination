addpath('D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\复跑与程序审计_20261105_v1\replay_week4/matlab');
run_week4_batch('observed_baselines',2,2);
bweek2.write_json('D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\复跑与程序审计_20261105_v1\replay_week4\logs\observed_baselines_2_COMPLETE.json',struct('completed',true,'phase','observed_baselines','worker',2));