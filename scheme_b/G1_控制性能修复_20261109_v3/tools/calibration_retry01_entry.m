addpath('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/G1_控制性能修复_20261109_v3/src');
root=setup_g1();c=jsondecode(fileread(fullfile(root,'config/calibration_stage.json')));
g1final.verify_manifest(root,c.algorithm_manifest);
registry=jsondecode(fileread(fullfile(root,'config/split_registry.json')));
assert(iscell(registry.rows));
for stage={'calibration','validation','stress'}
 name=stage{1};expected=24;if strcmp(name,'validation'),expected=80;elseif strcmp(name,'stress'),expected=16;end
 for k=1:expected
  match=cellfun(@(q)strcmp(q.split,name)&&q.index==k,registry.rows);
  assert(nnz(match)==1);q=registry.rows{find(match,1)};
  assert(q.plant_seed==q.base+k&&q.noise_seed==q.base*1000+k);
 end
end
fprintf('PREFLIGHT PASS: heterogeneous registry, all 120 frozen tasks, source hashes\n');
g1final.run_cases('calibration','calibration_stage.json');
g1final.run_windows('calibration');
