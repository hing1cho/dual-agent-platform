# Specs — M4F1 行为规格（WHEN-THEN）

### S1 真模型边缘场景补跑（T01，D1=A 兑现）
- WHEN key 注入且 T00 核对 SET
  THEN gen_ai_edge_cases.py 真模型模式：DeepSeek 双档生成边缘场景 ≥10 条（MODEL_SYSTEM 三态口径+temperature=0），逐条规则 judge 自校验（判定==expected_status，不一致即弃并留痕），**替换** ai_edge_cases.json 规则模板集；旧集留 adr05/m4f1 raw 留痕；SIMLIB_MANIFEST.generator=model_generated_<date>；台账 total 重算。
- WHEN key 缺失（T00 核对 NOT SET）
  THEN **停止条件：交计划会话，不静默兜底**（D1=A 已拍板，兜底不得淹没拍板——0013 课一）。

### S2 文档数字机器对账（T02，AUD-01/D1）
- WHEN `scripts/check_doc_numbers.py` 运行（gate 新用例）
  THEN 5 真值（specs 目录数/CHANGE-*.md 数/复利笔记数/test_*.py 数/gate 用例数）从文件系统推；白名单活文档（CONSTRAINTS.md/G1-gate用例清单.md/README.md/demo IMPLEMENTATION_STATUS.md/切片路线图/阈值基线表/AGENTS.md）中 gate 用例计数与真值不一致 → FAIL 输出文件:行与两值；**故意写错→FAIL，改回→PASS（验收判据）**。白名单与匹配模式在脚本头登记（防误伤历史件——AUDIT/SIGNOFF/RETURN/CHANGE-*/handoffs/solutions 不入白名单）。
- WHEN checker 上线
  THEN 活文档过时数字已先行清零（CONSTRAINTS:31 等，本批次 T02 前置步骤）；gate 24→25（G1-gate用例清单+gate.sh 同步）。

### S3 学习曲线（T03，AUD-13/S-3）
- WHEN `scripts/learning_curve.py` 运行（--weeks N --seed 标准库可复现）
  THEN 6 周合成时间轴：每周回放当周库切片→三列（自动办结率/引用正确率/每单成本）+当周修复标注点（badcase fixed 事件）+**每点带 n 与口径版本号**；输出 reports/learning_curve.md（合成标注首行）；周报导出消费该文件（幕 9.6）。**分母冻结条款（AUD-15）：分母=当周会话数，四态各带 n，口径版本=曲线生成器版本；变更走变更单。**
- WHEN 注入一次修复（词表变更）
  THEN 指标可复现地变化（**变好变坏都如实显示**，不许挑样本）。

### S4 满意度代理指标（T04，D7）
- WHEN 计算 proxy
  THEN 会话内用户消息≥2 且关键词重叠→疑似未解决（启发式）；阈值表新增行"满意度代理（重开+二次追问）"**标注代理、不叫 CSAT**；口径文档化（定义/分母/局限）入曲线列与报告。

### S5 影子报告燃料刷新+双源预留（T05，AUD-14 第一步）
- WHEN 新库就绪（T01 后）
  THEN shadow_report 重跑（反事实统计刷新，accept_shadow 数值断言随库严格化重算）；报告新增"数据源清单"节（当前=仿真库合成（G2 60+真模型边缘 N）；人工已办结源=**接入点预留**，完整双源依赖 labels 批次——如实标注不冒充）。

### S6 通用
- pytest 全量+gate **25 项**+七验收+run_eval 零回归 ×2；manifest/protected 随任务重算；时钟注入 grep 维持（新增脚本零 datetime.now——时间轴切片用注入钟）；真模型调用走 keytrack 纪律（key 只走环境变量/usage 含缓存字段【厂商自报】）。
