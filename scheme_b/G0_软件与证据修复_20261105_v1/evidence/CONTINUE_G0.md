# G0执行接续状态

## 当前最终状态：G0已按声明的长会话入口通过

权威根回执G0_ACCEPTANCE_DONE.json已生成，status=G0_PASS，范围仅为声明的原MATLAB单个完整长批生产及全量只读复核入口。原短进程路线仍不支持，厂商初始内存破坏位置仍未定位，不宣称任意MATLAB GUI/退出方式可靠；历史错误不删除不改写。

v11新目录runs/long_session_exit_v11_20261107，manifest 2bc07a057374aa0a135a8e136907822dbc4e880a81ae5987160987e12a62f9a4。全新176轨迹、214检查、104窗口、2992/2816数组、16544原非诊断字段、9974/840诊断更正/新误报0及完整派生核对通过。1个完整生产+2个独立全量MATLAB读取会话实际退出0，指定异常实际退出1，退出序列[0,0,0,1]已由OS回执保存。协议/源代码/配置/运行库哈希一致，原129份冻结源码未变；65类针对性检查通过。

退出证据run/evidence/exit_process_receipts.json、LONG_SESSION_EXIT_GATE_DONE.json，独立Python审计diagnostics_20261107/long_session_exit_audit。所有协议运行owner35984与MATLAB进程都已结束；旧工具会话35599可取完成结果，勿重启固定路径。最终sealer已核对自身预封存哈希及所有证据后原子生成G0_PASS。报告reports/G0验收报告_长会话入口_20261107.md；G0_CURRENT_STATUS.json、00_从这里开始、README_运行入口、缺陷状态及B根入口已更新。报告/00/缺陷状态属认证hash，不要随意改动。

已验收源码入口tools/run_long_session_exit_gate.ps1，下一次复现须新建输出和偏好目录、冻结新协议；旧短进程驱动仅诊断。最新通过交付包文件名/大小/SHA/成员数见G0通过交付包校验_20261107.json，旧版回执另外保留。轻量包不含大体积结果MAT、许可证、原始dump、分析venv；原始数据均在v11/results。所有包CRC/逐成员SHA已校验。

G1降峰、电磁几何、真实ANSYS电机/场求解、热额定仍未完成；控制性能没有改善，原综合门槛仍失败。G0通过只关闭本声明软件/证据入口，不把软件收益转写为工程/性能收益。以下为历史阶段。

## 当前最高优先：用户“先把G0通过”，真实退出门槛正在验收

原v10已完成完整数值子门槛，但常驻会话后续退出码未保存，不能补认0。用户现明确要求优先G0。新协议docs/G0长会话退出验收协议_20261107.md已在运行前封存：原E:/matlab/JVM=true，1个完整长批会话全新176+214+104并经Python独立审计后自然退出0；2个独立完整176对MATLAB只读会话各退出0；1个预定异常会话有指定错误文本且退出1。必须实际[0,0,0,1]，任何非零/超时/缺少证据不通过。旧短进程模式仍不支持，不宣称厂商所有退出方式修好，原数值/模型/种子/校准/性能门槛不变。

当前运行tools/run_long_session_exit_gate.ps1，owner PID35984，主launcher38908/child36380（启动时），工具会话35599。新目录runs/long_session_exit_v11_20261107，manifest 2bc07a057374aa0a135a8e136907822dbc4e880a81ae5987160987e12a62f9a4，pref E:/G0_Long_Session_Exit_Preferences_20261107。新数据不复用v10。源代码、验收脚本、协议和运行库哈希已封存，运行期勿修改验证源。

实时evidence/long_session_exit_gate_status.json、run/evidence/session_progress.json、logs/long_producer.log。主actor用推荐-batch自然返回，JVM=true，不用quit强行改返回结果；先等父summary，再等父Python完整数组/指标审计成功标记才返回。父WaitForExit真实码0后，自动启动两个完整只读比对（tests/verify_long_session_signals.m）及一个故意错误。所有exit记录run/evidence/exit_process_receipts.json，协议成功只先写LONG_SESSION_EXIT_GATE_DONE.json并full_G0_pass=false，仍需最终逐项G0核验封存才能生成根G0_ACCEPTANCE_DONE.json。

独立Python新审计脚本diagnostics_20261107/audit_long_session_exit.py、verify_long_session_exit_outputs.py，输出long_session_exit_audit。其数值子回执仍保留exit未评估表述，因为产生于主会话退出前，最终退出结论以4个OS回执为准。

65类针对性检查=49+11身份/entry/JVM拒绝+2异常传播+3中断恢复来源；已有v10全176/2992/2816数据、1205派生核对和全场景数值证明保留作历史。不要把那些子门槛单独改成G0_PASS。最终若4个退出全部满足，仅能封存“本协议声明长会话生产/复核入口”的G0验收，旧短进程故障须作为不支持路线明示，不抹掉负结果。

阶段更新工具tools/update_long_exit_status.py。当前G0整体尚未通过，以下为历史。

## 当前最终阶段 2026-11-07：完整数值子验收PASS，G0整体仍OPEN

常驻v10已完成176/176新积分、214/214控制器检查、104/104窗口、事件/逐点/汇总验证。Python独立审计2992物理+2816控制数组全部精确一致；16544原非计时非诊断字段差异0，379个有依据诊断字段值更正；9974/840旧错误可行标记正确识别，新误报0；1205派生内容/哈希检查通过。run/evidence/NUMERICAL_SUBGATE_DONE.json明确full_G0_pass=false，status NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN。

v10产出于2026-11-07 05:54 UTC，独立审计于06:00:54 UTC完成。原生产/审计owner21108与2016已经完成（工具会话75988/92499）。最新检查未发现MATLAB在运行；v10生产程序没有自动退出，后续退出码未保存，不能根据无新dump或用户关闭补认exit0。不要再把“MATLAB保持打开”当作当前事实。

最终报告reports/G0完整数值复验报告_退出门槛未关闭_20261107.md；00_从这里开始.md、README_运行入口.md、G0_PARTIAL_STATUS.json、01_缺陷状态更新.json、B根00_全部数据从这里开始.md已更新。原B01/B02/B03/B04/B19仅数值/代码子范围verified，B06/B20仍OPEN；EM几何/真实ANSYS电机/热额定/G1性能均未完成。全部6个方法物理/控制输出与冻结版一致，guard实质向量介入和未知数均0；完整治理重载4组峰值增加10.830522%，综合门槛仍未过。

轻量交付包及最新文件名/大小/SHA见数值子验收交付包校验_20261107.json；较早v1回执另保留，所有包都经过CRC与逐成员SHA校验。包不含大体积结果MAT、许可证、原始dump或诊断venv；原始176+104的MAT/CSV仍在runs/numerical_session_v10_20261107/results。不要把旧阶段包当作最新入口。

G0_ACCEPTANCE_DONE.json不存在，勿生成或宣称G0整体通过。后续退出可靠性需要单独闭合；不得把常驻数值子验收、一次短退出或无dump当作原始退出门槛。未经新证据，不继续同一短进程方式整批盲试，不改厂商DLL/许可证，不覆写历史。以下均为历史执行状态。

## 当前最高优先：常驻MATLAB数值验证，退出稳定性仍OPEN

v9恢复时ablation6在仅复核已有数据后又原生0xC0000005退出，旧user中断后的再失败不能再当人工中断。owner4208/session85672已FAILED。23份DONE和第24份完整MAT未丢；后续失败状态/日志/脚本复制至v9/resume_history/native_access_violation_20261107T044449Z。不要继续同样逐进程正式验收重试，不宣布guarded-r/JVM已解决原生故障。

当前采用全新独立数值目录runs/numerical_session_v10_20261107，一个常驻原E:/matlab会话，不自动quit、不按每任务重启，明确只做数值证据，绝不写G0_ACCEPTANCE_DONE。调用tools/run_persistent_numerical.ps1；父owner PID21108，MATLAB launcher PID41304，工具会话75988。会话私有偏好E:/G0_Persistent_Numerical_Preferences_20261107，JVM=true，非batch。已准备并由父侧封存source/config，schema g0_persistent_numerical_manifest_v1；所有176条从头新积分，不复用前轮/探针。

父状态evidence/persistent_numerical_status.json；run/evidence/session_progress.json、logs/persistent_session.log实时记录。MATLAB逐个函数调用6阶段任务、214检查、104窗口；任务异常新rethrow后由外层写NUMERICAL_SESSION_FAILED。完成轨迹/窗口/事件审计后写session_summary_requested，父运行Python summary并写done，MATLAB g0.validate_all后写NUMERICAL_PRODUCER_DONE，然后保持打开。未评估退出稳定性，因此即使数值完成，整体G0仍false。若session失败或进程退出，保留证据，不自动强杀后计成功。

完成producer后，用diagnostics_20261107/.venv/Scripts/python.exe运行diagnostics_20261107/audit_persistent_numeric.py：完整176新旧2992/2816精确数组、诊断检查，输出diagnostics_20261107/persistent_numerical_audit。之后同venv运行verify_persistent_outputs.py核对原非诊断指标/派生内容/源码哈希，成功只写run/evidence/NUMERICAL_SUBGATE_DONE，仍full_G0_pass=false。audit脚本需在producer完成后调用，勿提前创建结果目录。常驻MATLAB计算完成后先保留，由用户需要时操作；不要为得到exit0关闭或掩盖原生问题。

当前模型/任务/种子/校准仍冻结。下面的v9正式全验收与受控退出8探针均是历史，不能误当当前正在通过G0全门槛。

## 当前优先补充：2026-11-07用户确认中断后已授权恢复

v9原进程33960在第24条observed_W007__request_replay提交CSV/DONE时被用户关闭/停止；日志“操作被用户终止”，parent exit0但缺COMPLETE，入口正确FAILED。不是新增原生崩溃。用户已明确回复“我关闭或停止过，现在继续”。

已独立核验23条MAT/CSV/DONE全部字节哈希、1条完整未提交MAT（状态维度/完整时间轴匹配冻结参考），生产器源码/配置/runner全部与同一manifest一致。review=run/evidence/resume_review_20261107T043518Z.json。原evidence/logs/runner_scripts及11份关键源码、旧controller计划/日志已复制run/resume_history/user_interrupt_20261107T043518Z；还有首次shape检查用的较早历史目录，均保留。旧pipeline_failure已归档为evidence/pipeline_failure_user_interrupt_*.json，不删除TASK FAILED（本次没有task FAILED）。

发现最终报告只数DONE日志，无法覆盖合法skip/recover。仅修订验收来源审计，新增tools/verify_execution_provenance.py与tests/test_resume_provenance.py；未改生产器/模型/任务/种子/校准/数值门槛。3项合成元数据测试通过：纯新执行、23既有+1恢复+152新执行、改旧MAT且同步改DONE仍被拒绝。验收源码变更的哈希与理由记录run/evidence/acceptance_resume_amendment.json。所有原始日志保留，不伪造DONE计数。

当前重启同一个tools/run_original_guarded.ps1，owner PID4208，工具会话85672，v9目录及所有生产条件不变。当前先重验已有23条，预计从完整MAT恢复第24条，不再积分；然后继续152新任务。新的Source plan已加入来源审计helper并冻结。不要再用旧session33276/PID33960判断活性。

针对性类型65=原49+11身份/启动/JVM拒绝+2异常传播+3恢复来源检查。完整176/214/104及2992/2816精确比较、9974/840纠正仍全部要求。当前无G0_ACCEPTANCE_DONE，整体未通过。以下为此前阶段记录。

## 当前最高优先 2026-11-07：受控-r + 实际JVM启用

当前使用原E:/matlab 9.11.0.1769968；额外Update7目录当前已不存在，不重装，不要求本轮激活。v7在26条后原生0xC0000374失败（25积分退出0、1个写完数据后崩溃）。快照在evidence/native_failure_v7；实际子进程3716的dump与v6/16692、v4/7460三份已用Windows DbgHelp离线展开，DeclarativeServices1.dll的15个相对地址序列相同。无私有PDB，仅模块/RVA可靠，初始写坏位置未定位，不把XML访问异常与所有堆异常断言同因。diagnostics_20261107/native_stack_comparison.json保留依据，未上传dump。

独立Python读完176条冻结记录，复现64条guard验证中的9974/840误报；26对v7新旧数据442物理+416控制数组完全一致，新诊断差异0。包含那个原生失败进程的数据，不是176条完整新回归。结果diagnostics_20261107/readonly_audit_result.json。

新增代码修复：work/matlab/run_week4_batch.m的catch原来写FAILED后不抛出，现rethrow(ME)。坏cfg注入前后旧exit0/新exit1、都无MAT/DONE，2项检查通过；见tests/task_exception_propagation_20261107。改前文件在diagnostics_20261107/source_before_exception_rethrow。

guarded-r + quit(code,'force')探针8/8实际任务exit0、故意异常exit1、which finish为空。早期漏记JVM，后续预检查出该参数组合实际JVM=true而声明false，已退出1并阻止整批（v8无积分，保留）。现在按UseJvm=true重新通过13核心/LP/QP/故意失败1，验证目录tools/test_runs/original_guarded_jvm_runtime_20261107，current_runtime_validation.json指向它。

当前正式owner tools/run_original_guarded.ps1，PID33960，工具会话33276。运行runs/full_regression_v9_original_guarded_jvm_20261107；Workers1/MaxTasks1、EntryMode guarded_r、UseJvm、PreferenceIsolationRoot E:/G0_MATLAB_Preferences_Full_v9_20261107。schema7绑定以上条件；所有生产/比较进程回读batchStartupOptionUsed=false、JVM=true、root/version/prefdir；异常打印后quit(1,'force')，成功才quit(0,'force')，任何原生非零或超时都失败，不能用DONE抵消。不是强杀后计成功。预检exit0，正在执行全176条。

62项类型=原49+11运行身份/偏好/entry/JVM拒绝+2任务异常传播。最新检查tools/test_runs/runtime_binding_20261107_v8。完整门槛176任务/214控制器/104窗口、2992/2816精确数组、9974/840诊断、全部指标/派生检查及所有进程0不变。运行期间不要修改work或主入口/验收源码，Check-Sources已冻结。

优先看evidence/original_guarded_continuation_status.json、v9/evidence/pipeline_progress或failure；阶段更新tools/update_guarded_status.py。最新报告reports/G0修复与原MATLAB受控退出复验_20261107.md，00已指向它。G0_ACCEPTANCE_DONE.json未出现，整体未通过。PASS后核对认证hash，更新README/B根入口/旧partial展示，保留认证00/report字节，再做最终整理包，避免阶段文字混入最终交付。下方为历史。

## 当前最高优先：原MATLAB每进程独立偏好目录正式复验

默认偏好目录的串行单任务v6仍在第5个进程写完数据后发生0xC0000374，5条提交但仅4个积分进程正常，已FAILED并快照10份源码到evidence/native_failure_v6。不能宣称单任务串行本身解决故障。

官方MATLAB_PREFDIR按实例方案已完成8条基线探针，先测失败的task5，再1/2/3/4/6/7/8，全部退出0，原用户偏好目录前后hash相同；证据tests/isolated_preferences_probe_20261106/evidence/preference_probe_result.json。随后tools/test_runs/original_isolated_runtime_20261106通过核心13、LP/QP、故意失败退出1及其消息检查，current_runtime_validation.json指向这个成功目录。

当前正式工作为tools/run_original_isolated.ps1，owner PID39472，工具会话19683；运行runs/full_regression_v7_original_isolated。Workers1/MaxTasks1，积分和比较都每进程1条，并且每次启动独立MATLAB_PREFDIR英文目录，根E:/G0_MATLAB_Preferences_Full_v7_20261106；不改Windows用户/系统环境，不删除旧偏好。主入口已preflight退出0并实际回读prefdir正确。schema为g0_run_manifest_v6，绑定偏好策略和路径，source/runner/验收源码已冻结，正在运行期间不要修改。

新增9项运行身份/偏好拒绝检查位于tools/test_runs/runtime_binding_20261106_v6。总类型58=原49+新增9；8条探针另列，13核心重复执行不叠加。accept/merge/report按manifest实际分区，不固定26/22进程；完整数值门槛176/214/104、2992/2816精确数组、9974/840误报及派生数据检查未变。

优先看evidence/original_isolated_continuation_status.json、run/evidence/pipeline_progress或failure。只读阶段更新tools/update_isolated_status.py；整体PASS前不标完成。最新报告reports/G0原MATLAB偏好隔离串行复验进度_20261106.md。此前V6串行、U7许可和等待安装说明都是历史。用户问“不能用我现在的matlab跑嘛”，本轮正使用其原E:/matlab 9.11.0.1769968，不需要等新版激活。

## 当前优先：用户选择原MATLAB串行运行

用户问“不能用我现在的matlab跑嘛”，已按此切回E:/matlab，实测9.11.0.1769968 R2021b、Optimization许可1、13核心项和LP/QP均通过，故意失败退出1。新验证目录tools/test_runs/original_serial_runtime_20261106；current_runtime_validation.json指向该成功目录。

当前启动tools/run_original_serial.ps1，owner PID11136，工具会话9249。新运行runs/full_regression_v6_original_serial；Workers=1、MaxTasksPerProcess=1；积分176个单任务进程，独立比较也176个单任务进程。计划覆盖176任务恰好各一次，evidence/original_serial_plan_verified.json已校验。此前两并发≤8进程路线均失败，本轮是新的串行条件，不预先宣布解决。

accept_g0/merge/build_report已改为读取实际声明的分区数与并发数；2992/2816数组精确一致、9974/840纠正、176任务/104窗口/214检查门槛完全保留。运行期禁止修改work及主入口/验收源码。8项运行身份检查最新在tools/test_runs/runtime_binding_20261106_v4。状态更新工具tools/update_serial_status.py可以只读统计并写阶段报告，但G0_PASS出现后它会拒绝改写认证文件。

最新入口00_从这里开始.md与reports/G0原MATLAB串行复验进度_20261106.md。此轮不需要等Update7激活；官方安装成功、-1/-8许可失败和早期接续源码全保留为历史。新版激活窗口27656此前交给用户处理，勿代操作身份窗口。先查evidence/original_serial_continuation_status.json及运行目录pipeline_failure/progress，不重复启动owner。

## 当前最高优先：官方安装成功，待激活

MPM已于2026-11-06 20:17 JST成功完成，退出0。新目录E:/MATLAB_R2021b_U7_G0，版本9.11.0.2358333、Update 7，MATLAB+Optimization Toolbox。原9关键文件与备份一致，work157份文件未变。

首次新版smoke在许可检出前失败：默认-1；-c原许可证及ASCII完全相同副本均-8,523。不是原生堆崩溃，核心13/控制器214/176条均未开始；不能判断Update7是否解决崩溃。G0依旧未通过。

第一次激活启动超时，用户报告无窗口；重新RunAs成功，进程27656，已观察并置前标题“登录或提供许可证文件”。用户需要手动完成账户/有效许可证验证；不能代操作身份窗口。当前有异步激活状态问题待用户回复。

首次controller及11个源码文件快照已存official_update/continuation_attempt1_licensing_failed。原u7_runtime_validation失败目录保留。激活后使用continue_u7_g0.ps1 -ValidationOutputName u7_runtime_validation_v2；原计划runs/full_regression_v5_u7未创建。成功短验证会写current_runtime_validation.json指针，build/report/package据此读取成功的新检查目录。

最新报告为reports/G0官方更新与许可阻塞报告_20261106.md，状态为G0_PARTIAL_STATUS.json。不要再次下载或重装已成功的Update7，不要重复使用旧的“等待安装”阶段说明。以下为历史阶段记录。

## 当前优先读取 2026-11-06 官方更新阶段

用户已报告通过管理员确认；官方更新器重启成功，随后报`Failed to download release data`。当前不再是UAC取消阻塞。已按既有授权下载签名Valid的官方MPM，提升进程12136及其MPM子进程正在独立目录`E:/MATLAB_R2021b_U7_G0`安装R2021bU7 + MATLAB/Optimization Toolbox。先检查`official_update/mpm_install_status.json`、`mpm_install_u7.log`与当前进程，安装完成前不要从新目录启动MATLAB，也不要重复安装。原E:/matlab与备份保留。

运行器已补v5版本/二进制绑定；8项新增检查位于tools/test_runs/runtime_binding_20261106_v3。原49项检查和214控制器检查是旧环境下已通过，未自动宣称新版已通过。当前状态及新报告由tools/update_official_status.py生成。v1—v4不可用新入口续跑；新回归必须新目录和显式MatlabExe。accept_g0.ps1从v5清单读取同一MATLAB与Python，并校验实际根目录/版本；不要用旧硬编码验收入口。官方安装完成后先运行official_update/validate_u7_runtime.ps1；它会把新环境核心13项及LP/QP、版本/许可、故意失败退出验证单独存入official_update/u7_runtime_validation，保留旧证据。后续完整运行建议runs/full_regression_v5_u7，当前不存在。

目标仍是完整176条、2992/2816数组、9974/840误报纠正与全部派生表检查。G0_ACCEPTANCE_DONE.json尚不存在。官方更新不保证崩溃解决，数值变化不可悄悄放宽门槛。下方为较早阶段记录。

## 最新状态 2026-11-06

v4在calibration批次两个worker完成后仍以0xC0000374退出；四轮均FAILED。不得宣布G0整体通过，不再盲目重跑。代码修复与49项针对检查已交付，214原控制器检查通过，但完整2992/2816数组证明未完成。

用户已明确批准“允许检查并使用官方 MATLAB 更新／修复方案”。已核对本机仅R2021b基础版，MathWorks官方累积更新列至Update7；本机update_installer.exe签名Valid。原安装完整备份到E:/MATLAB_R2021b_before_G0_update_20261106，849998文件约28.13GiB，复制0失败且关键hash相等。RunAs启动官方更新器返回Windows“操作已被用户取消”，没有启动更新器或修改安装。需要人手完成系统管理员确认/MathWorks登录，不能自动操作身份窗口。

当前G0状态看G0_PARTIAL_STATUS.json、reports/G0阶段修复与环境阻塞报告.md；部分交付包G0_核心修复与阶段证据_未整体验收_20261106.zip。接续先看official_update/update_status.json和官方更新接续说明.md。用户若完成手动更新/提供官方包，再继续记录新版本和全G0验收；此前的更新授权不必重复申请。

## 以下为历史运行接续记录

当前目标：用户授权修复G0软件与证据。目录日期20261105为开始版本，实施延续至2026-11-06。

- 原始 `week4_20261026_v1` 保持冻结。
- `work/` 为修复源码，已通过13项核心检查；当前计算源和主入口已冻结，不要在运行中改动。
- 初次 `runs/full_regression_v1` 长会话原生0xC0000374失败；170份DONE的MAT/CSV哈希完整，未复用到最终轮。Windows事件/旧入口/日志在native_failure_v1及原运行目录保留。
- 第二次 `full_regression_v2` 虽限制8项/进程，仍在validation_batch3 worker2完成8项后原生0xC0000005失败，112条已提交数据保留。发现主入口仍存在自定义function/evalin包装，与环境已排除路线相同。
- 当前最终候选是 `runs/full_regression_v3`：直接base命令启动（无自定义function/evalin包装）、settings预初始化、自然退出，最多8任务/进程、2并发。先前出错的8任务批次使用直接命令后exit0，故意失败exit1。176条从新目录重新积分，不复用v1/v2。
- v3也在development_batch1 worker1完成6项后以0xC0000374失败，36条DONE保留。短批次/直接命令均不足；不能宣称已解决底层故障。
- 找到一份访问冲突文本栈：OrderedWorkQ线程位于addons_registry_core / HTTP client / libxml2路径，原始文本已复制到native_failure_v3。不是所有崩溃均已有完整栈，不能把唯一根因归咎给该组件。
- 当前新候选v4：`-nojvm`直接base命令+settings+≤8项/进程；所有活动哈希改为Windows .NET流式SHA256，无Java大块数据拷贝。3项Python对照哈希、13项核心检查均通过，16条真实任务双进程退出0，故意失败返回1。
- v4正在从新目录完整重新积分，工具会话12360。源码/work及主启动器已冻结，不要修改。
- v4等待验收会话43504，日志evidence/acceptance_controller_v4.log，已设置22个-nojvm短比较进程。build_g0_report已更新为v4/49项针对检查及前三轮失败边界。源预检测试4会话74417；其结果在tools/test_runs_v4/preflight_checks.json。
- 完整计算后会执行22个短比较批次，核对2992物理与2816控制数组、诊断、metrics、derived outputs和build_g0_report；最大8轨迹/比较进程。
- 软件S1范围B01—B06/B19；新增B20仅工作侧分批隔离验证，不能宣称厂商底层根因已解决。ANSYS仍为空设计，G1/G2/G3没有因此完成。

接续动作：
1. 核对v4 pipeline_progress/failure，不要对v1/v2/v3静默重跑覆盖。
2. 等独立验收完成；若有原生/断言失败，保留证据并调查，不能仅凭部分DONE判通过。
3. 必须存在G0_ACCEPTANCE_DONE.json（G0_PASS），且acceptance_progress=DONE；检查报告及49项检查、2992物理+2816控制精确比较、误报9974/840均纠正且新误报0。底层原因未确认，若v4仍失败则应停下全量盲跑，交付核心修复+G0整体PARTIAL/原生环境OPEN，不宣布全通过。
4. 若v4全验收通过，运行tools/package_g0.py生成ZIP并验证；raw MAT留在v4/results（v1/v2/v3失败尝试也保留）。
5. 将最新G0入口链接追加到B根数据入口，不改写历史冻结源码/论文。
6. 最终答复提供验收报告、代码包/运行说明；明确原性能未改善及MATLAB底层故障边界。
