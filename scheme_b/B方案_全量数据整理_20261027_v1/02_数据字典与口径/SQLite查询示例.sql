-- 1. 各版本的新执行记录数：40、98、84、176。
SELECT version, COUNT(*) AS execution_count
FROM executions GROUP BY version;

-- 2. 第四周最终验证的实际支路峰值；不与其他样本池直接拼均值。
SELECT e.case_id,e.variant,m.numeric_value AS tau_peak_Nm
FROM executions e JOIN metrics m USING(run_id)
WHERE e.version='W4' AND e.stage='validation' AND m.field='tau_peak_Nm'
ORDER BY e.case_id,e.variant;

-- 3. 所有带实际数值故障的执行。NaN/缺失不转成0。
SELECT e.run_id,e.source_mat,m.field,m.raw_text
FROM executions e JOIN metrics m USING(run_id)
WHERE m.field IN ('numeric_failure_steps','candidate_numeric_failures')
  AND m.numeric_value>0;

-- 4. 找到同一物理任务配置的所有算法/版本执行。
SELECT physical_task_id,version,case_id,variant,run_id
FROM executions ORDER BY physical_task_id,version,variant;

-- 5. CSV通用表：header_json保存列顺序，values_json保存原始字符串数组。
SELECT f.file_id,f.current_path,b.row_count,b.header_json
FROM files f JOIN csv_file_map m USING(file_id)
JOIN csv_blobs b ON m.sha256=b.sha256
WHERE f.current_path LIKE '%motor_task_spectrum.csv';

-- 6. 原始CSV某一行，列值为字符串，含空串/NaN/Inf原文。
SELECT f.current_path,r.row_number,r.values_json
FROM files f JOIN csv_file_map m USING(file_id)
JOIN csv_rows r ON r.sha256=m.sha256
WHERE replace(f.current_path,char(92),'/') LIKE '%week4_20261026_v1/results/motor_task_spectrum.csv'
  AND r.row_number<=3;

-- Windows current_path可能含反斜杠，通用查找可仅用文件名。
