# SIGNOFF — A M2 切片（知识管道行业化，A 侧内容首片）

> ⚠️ 合成演示数据 —— 本签收针对 Demo 合成口径交付；解析/检索/导入链路为确定性实现（零模型调用）；全部指标为 Demo 口径，不声称生产效果。

- **签字**：用户 2026-11-19（AskUserQuestion 拍板：M-2=①改 spec 括注、M-1=补登变更单第 5 项、"现在签收"）
- **审计结论**：**PASS——Critical=0 / Important=0，可提交签字**（specs/a-m2-knowledge/AUDIT.md，独立只读审计 agent 交付物；无沙箱隔离+串行净态复跑取证；三 Minor M-1/M-2/M-3 一行登记不修，M-1/M-2 处置见下；17 项偏差/设计裁定逐条定性=15 项接受+2 项降 Minor）
- **Minor 处置（用户拍板 2026-11-19）**：M-1=CHANGE-PLAN-A2-BASE-v1 补登第 5 项（LEGAL 加 process_card，账实一致）；M-2=specs.md S7 括注改为「knowledge_engineer/admin_f1」（与 A M1 签收矩阵一致，spec 文本与已签收矩阵对齐，矩阵行为零改动）；M-3=导入报告秒级时间戳 flaky 留后续批次顺手消除（审计建议 3，本片不动）
- **出口判据（specs.md S1–S9）**：S1 底座 v1.1.0（metadata 槽位只加字段+两侧契约测试 15 测+B 侧零回归+冻结记录 §6 追加）✓；S2 解析层（pdfplumber 单引擎+0002 三件套+text_layer=False 不抛不编造+sources 溯源）✓；S3 冻结样本集（30×7=210，seed=20261119 两次 diff=0，子串碰撞对抗样本，合成标注全覆盖）✓；S4 解析达标（210/210=100% 分版式各 70/70 带分母报告+反向红亲测 71.4% 转红还原后绿+阈值表 #18 provisional）✓；S5 行业分块（工序段切分+metadata 注入+doc_type=process_card）✓；S6 效期/工序级发布态（**谓词下推单语句=MATCH+published+tenant+valid_to≥now 时钟注入+JSON1 白名单同句**，效期双边界/子集过滤/缺省全工序/废止零召回/跨租户零泄漏）✓；S7 知识 API（JSON 直存+base64 上传解析 422 逐字段缺失报告+版本链+RBAC=A M1 矩阵端点级穷举+知识操作零审计常规行）✓；S8 ERP/MES 导入（CSV/Excel 同一校验函数+invalid 零入库 per-row 报告+dup skipped+dry-run+CLI 可被 cron 调用）✓；S9 通用（全量 pytest 666 passed+gate 26 ALL PASS ×2+run_eval 60/60 ×2+十一验收 11/11+verify_traces OK 171/58/58+三 grep 判据零命中+check_deps 白名单恰 8=5+3+files_over_400=0）✓
- **证据链**：审计独立取证（无 shim、串行独占、净态）与执行侧取证互证：/tmp/am2_gate_baseline.log+am2_gate_final_{1,2}.log+am2_run_eval_{1,2}.log+am2_accept_{skeleton,factory_1,factory_2}.log+am2_verify_traces.log+红证据 /tmp/am2_t01_red.log 等；demo/specs/a-m2-knowledge/{RETURN,EXECUTION-NOTES}.md（逐任务证据+八条自省+17 项偏差登记）；git 链 93d3038（T00）→4edae32（T10）18 commits；demo tag `am2-signoff`（本签收原子同轮）
- **批次定位**：A 侧内容首片签收达成（2026-11-19）——底座 v1.0→v1.1 升级经 A/B 双消费者验证（A=F-03 第二消费者，PLAYBOOK §2 提取规则落地）；**下一步=A M3 问答评测（FR-A04/06：检索接入 chat+行业黄金集+公开集）→A M4 CPQ+设备工单+报价小组+ROI（FR-A05/08/12+F-08 计量接入）**；B-S14 L1 多轮派发窗口持续开放（前置=REF1 签收 ✓）；人力项=G-B100 标注+D10 公开数据集选型（EDC 主选待拍板）

## 偏差/说明登记（审计 §7 逐条定性：15 项接受+D-T06-1/D-T07-1 降 Minor 并经用户拍板处置闭环）

D-B1（种子形态 proposal vs design §6 张力按 design 执行）/D-T01-1（PRAGMA dflt_value='NULL' 判据形状修正）/D-T02-1（protected 实算 1 行）/D-T03-1（drawing cols6 修正）/D-T03-2（truth 标注断言对齐规格）/D-T05-1（T05 无自然红=反向红承载红证据）/D-T05-2（削弱桩力度+undo 修正）/D-T06-1（LEGAL process_card→M-1 补登闭环）/D-T06-2（段标记断言内容化）/D-T07-1（S7 括注冲突→M-2 处置①闭环）/D-T08-1（种子基线计数相对化）/D-T08-2（CLI 告警语义 exit0）/D-T08-3（MATCH 短语化防 FTS5 语法字符）/D-T09-1（docstring 判据字面量指代化=A M1 教训②自纠）/D-T09-2（accept 查询词正文词）/D-T09-3（login 双参签名）/环境事件（审计方 PYTHONPATH shim+pytest 首跑超时=伪影净态复跑，CLI 报告双写偶发=净态 4/4 绿）。
