addpath('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G1_控制性能修复_20261109_v3/src');
root=setup_g1();g1final.verify_manifest(root,'evidence/acceptance_frozen.json');
g1audit.domain_features('validation');
g1final.verify_manifest(root,'evidence/acceptance_frozen.json');
