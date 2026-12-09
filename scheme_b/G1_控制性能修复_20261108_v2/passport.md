## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run
- Origin Date: 2026-11-08; continuation 2026-11-09 (Asia/Tokyo)
- Verification Status: UNVERIFIED for final G1 until all frozen independent-validation evidence is complete; individual numerical checks separately recorded
- Version Label: G1_repair_20261108_v2 / selected frozen blade_5 native-frame implementation

用户任务：开始修复G1控制性能，在同资源和原始任务下通过新独立验证的降峰与不退化门槛。
计划DOCX和JSON均为目标与证据边界参考，用户直接请求确定本轮执行范围。现有G0数据/通过范围不改写；M_f、原始参考、三电机硬件资源、保护/电压/电流模型、参数随机范围、测量与报告信息合同均保持原值。

原有外层1ms控制器计算范围和额外完整同线程串行电流环核查分列。所有在线诊断数值在C核返回前完成；只有日志文字/兼容结构体呈现离线。任何原生硬实时或真实电机安全保证均未由这些桌面数字产生。

开发数据只用于开发选型。24组专用校准用于各策略自己的保持输入预测误差与域审计；80组独立验证只在控制器、校准、评价代码、容差和任务全部封存后运行。验证后不能按其结果改参数后继续使用同一“独立验证”标签。
