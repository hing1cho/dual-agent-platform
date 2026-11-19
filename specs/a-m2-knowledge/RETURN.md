# RETURN — A M2 切片（知识管道行业化）执行回报

> ⚠️ 合成演示数据 —— 本文件属 Demo 交付物工作记录，全部数据为合成演示口径。
> 状态：**T00–T10 执行完毕，停止，交审计**（用户亲自派发=handoffs/审计指令-a-m2-knowledge.md）。执行会话=A M2 排他窗口；EXECUTION-NOTES=specs/a-m2-knowledge/EXECUTION-NOTES.md（逐任务过程+八条自省）。

## 1. 任务证据链（每任务一 commit，TDD 红绿留证）

| 任务 | commit | 红证据 | 绿证据 |
|---|---|---|---|
| T00 同步+前置核验 | `93d3038` | —（非 TDD） | am1-signoff tag 基线（HEAD=am1-signoff-1-gb347320）+git 干净+端口 8000/8001/8002 净态+依赖三项未装/PyMuPDF 零风险+gate 25 基线 ALL PASS（/tmp/am2_gate_baseline.log）+影响面 grep 复核落 EXECUTION-NOTES |
| T01a 底座 v1.1 红 | `1541666` | tests/contract 7 failed/8 passed rc=1（/tmp/am2_t01_red.log） | — |
| T01b 底座 v1.1 绿 | `f789f79` | — | contract 15 测全绿+全量 pytest 609 passed（/tmp/am2_t01_green.log，B 侧零回归=变更单义务）+manifest 两行重算 |
| T02 依赖三项 | `250660a` | —（无 TDD，验证步骤） | import 冒烟（0.11.10/5.1.0/3.1.5）+check_deps PASS（79 项 freeze==lock）+全量 pytest 609（/tmp/am2_t02_pytest.log）+PyMuPDF 零踪迹 |
| T03a 冻结样本集红 | `de9176b` | 7 failed rc=1（/tmp/am2_t03_red.log） | — |
| T03b 冻结样本集绿 | `e640167` | — | 样本测 7/7（两次运行 diff=0/冻结集可复现/30×7=210/碰撞对抗）+全量 616（/tmp/am2_t03_green.log） |
| T04a 解析层红 | `965eac4` | rc=2 ImportError（/tmp/am2_t04_red.log） | — |
| T04b 解析层绿 | `88289ce` | — | 解析测 9/9+冻结集探针 210/210=100%（三版式各 70/70）+全量 625（/tmp/am2_t04_green.log） |
| T05a 达标断言 | `e26d12c` | 反向红亲测=削弱桩 150/210=71.4%<90% 判据转红（D-T05-1/2） | 达标 2/2+亲测报告 210/210=100%（/tmp/am2_t05_green.log） |
| T05b 阈值登记 | `4ec72c6` | — | 阈值基线表 #18 行 provisional（≥90%/分母 210+分版式 80% 弱点线）+check_doc_numbers PASS |
| T06a 分块/效期红 | `29a2283` | rc=2 ImportError（/tmp/am2_t06_red.log） | — |
| T06b 分块/效期绿 | `7f7d140` | — | 分块/检索测 16/16（谓词下推单语句结构断言+效期双边界+工序白名单+跨租户零泄漏）+全量 643（/tmp/am2_t06_green.log）+D-T06-1 LEGAL process_card 申报 |
| T07a 知识 API 红 | `c8775f5` | 13 failed（/tmp/am2_t07_red.log，端点 404） | — |
| T07b 知识 API 绿 | `aaa3105` | — | API 测 13/13（导入两形态/422 逐字段缺失报告/版本链/RBAC 矩阵/零审计常规行）+全量 656（/tmp/am2_t07_green.log）+D-T07-1 申报 |
| T08a ERP/MES 导入红 | `dac4a75` | 10 failed（/tmp/am2_t08_red.log） | — |
| T08b ERP/MES 导入绿 | `be22185` | — | 导入测 10/10（双格式单口径逐行一致/脏数据零入库/dup skipped/dry-run/CLI/种子接线）+全量 666（/tmp/am2_t08_green2.log） |
| T09 gate 26+文本同步 | `0d6c48d` | — | accept_factory 9/9（/tmp/am2_accept_smoke3.log）+check_doc_numbers gate 真值 26×3 行 PASS+全量 666（/tmp/am2_t09_green.log） |
| T10 终态回归+RETURN | 本 commit | — | 终态证据 §2 |

## 2. T10 终态证据（全绿）

- **gate 26 ALL PASS ×2**：/tmp/am2_gate_final_1.log、/tmp/am2_gate_final_2.log（各 26 项 PASS 行+汇总 ALL PASS（26 项用例），rc=0）。
- **run_eval 60/60 ×2**：/tmp/am2_run_eval_1.log、/tmp/am2_run_eval_2.log（60/60，rc=0；主口径零改动）。
- **十一验收 11/11**：/tmp/am2_accept_skeleton.log（共 11 项检查，11 项 PASS，期望 11）。
- **accept_factory 连跑两次**：/tmp/am2_accept_factory_1.log、/tmp/am2_accept_factory_2.log（各 9/9，连跑一致）。
- **verify_traces**：/tmp/am2_verify_traces.log rc=0——对账 OK（audit 171 行 / trace 58 行 / request_id 58 个，主 span 投影与审计序列逐元素相等；取证顺序=run_eval 为 verify 前最后一步，0013 课三）。
- **check_health**：files_over_400=0（185 个 .py）+复杂度≤15 PASS，rc=0。
- **grep 判据**：apps/factory 零 datetime.now（=0）；apps/factory 零宿主域 import 字面量（apps.service=0）；apps/service/judge.py 对 am1-signoff 零 diff（判定主干零触碰）；check_deps ALLOWED_THIRD_PARTY 恰 8 项=基线 5+本片 3（pdfplumber/reportlab/openpyxl）。
- **端口净态**：8000/8001/8002 lsof clean。
- **解析达标亲测**：210/210=100%（kv/table/drawing 各 70/70，seed=20261119 冻结集；报告见 T05/accept_factory 检查 2，阈值表 #18 provisional）；**反向红亲测**：削弱解析器（移除行锚定+禁用表格路径=0002 朴素桩复刻）→150/210=71.4%<90% 判据转红+还原后绿（test_weakened_parser_reverse_red）。
- **效期时钟注入双边界亲测**：过期卡零召回/效期止当日可见/效期恢复（新版本）重见——T06 单测+accept_factory 检查 3（API 级 CLOCK_SOURCE=fixed 端到端）双证。
- **脏数据反题亲测**：invalid 行零入库+per-row 行号报告+stderr 告警+dup skipped+dry-run 零入库——T08 单测+accept_factory 检查 6 双证。

## 3. 变更单义务（CHANGE-PLAN-A2-BASE-v1）逐项留证

- 两侧消费者契约测试：tests/contract/ 全绿（9 既有+6 新 metadata 契约测=15 测，T01b 起）。
- 全量 pytest：609（T01b）→666（终态）逐任务全绿，B 侧零改动零回归（B 测试文件零 diff；仅 test_factory_rbac/test_factory_knowledge_api 按 0013 课二授权严格化同步=A 侧文件）。
- gate 全项 ×2+run_eval ×2：§2 终态证据。
- 只加字段：knowledge_chunks 仅加 `metadata TEXT DEFAULT NULL` 列+透传（缺省 NULL）；LEGAL 加 `process_card` 枚举值=D-T06-1 申报（冻结记录 §6 追加条目已含）；FTS 表/既有列语义零触碰。

## 4. 偏差登记（D-*，交审计定性）

| # | 内容 | 授权链/定性请求 |
|---|---|---|
| D-B1 | 种子形态：proposal 范围内第 8 条写"冻结样本经导入入口入库"、design §6 写"最小工艺卡 3 份 JSON 直存"——以 design（怎么做层）执行，3 份 draft 工艺卡 JSON 直存；PDF 样本走导入端点/上传端点演示端到端 | spec 包内不一致（0012 课一家族），实质授权=已批 design §6，如实申报 |
| D-T01-1 | T01a 新判据 PRAGMA dflt_value `is None` 形状写错（SQLite 对 DEFAULT NULL 报字面串 'NULL'）→修正为 `=="NULL"`（更精确非放宽；自家新测非既有检查） | 执行侧自家新测修正 |
| D-T02-1 | tasks 预写"protected 两行重算"——实测恰 1 行（check_deps.py；manifest 不涉） | 0013 课一按事实集合执行 |
| D-T03-1 | 生成器 drawing 版式 cols6 切片误含工序路线→列宽溢出字符交错→显式六列修正（自家新脚本） | 执行侧自家新代码修正 |
| D-T03-2 | T03a 对 truth.json 多写规格外标注断言→对齐 S3/design 形状（truth=纯字段映射，标注由 PDF 文本层+manifest 承载） | 执行侧自家新测修正 |
| D-T05-1 | tasks 预设"对未完成解析面自然红"前置不成立（T04 已交付全能力，验收首跑即绿）——反向红亲测=红证据承载 | 任务序列事实，如实申报 |
| D-T05-2 | 削弱桩两版修正（单点削弱被表格路径救援 95.2%→0002 朴素桩复刻 71.4% 有效）+monkeypatch.undo() 显式还原（teardown 晚于测试体） | 执行侧自家新测修正 |
| D-T06-1 | **base store LEGAL 加 `process_card` 枚举值**（S5 逐字要求 doc_type=process_card 而 CHANGE-PLAN-A2-BASE-v1 四项未列）——只增不减（B 测试只拒 news 零回归；B 路由自有字面校验不变=隔离保持），0007 判定式（同类先例 A M1 D-T05-2∧只增不减∧一行回滚∧RETURN 申报）；冻结记录 §6 追加 | **请求审计定性**（越权/授权清单遗漏） |
| D-T06-2 | 工序段文本含【工序名】标记行（实现合理），首版断言 startswith 过严→内容判定 | 执行侧自家新测修正 |
| D-T07-1 | **S7 括注"knowledge:search=knowledge_engineer/approver/admin_f1"+proposal"矩阵已在 A M1 授予"与 A M1 签收矩阵事实冲突**（rbac.py/test_factory_rbac EXPECTED_A 逐字：approver 无 knowledge:search）——按 S7 控制口径"RBAC=A M1 矩阵"执行（approver search/publish=403+denied），矩阵改动零授权 | **请求审计定性+用户裁决**（改 spec 文本或加授权；矩阵行为未改动） |
| D-T08-1 | T08 种子预置 3 份工艺卡→test_factory_knowledge_api 绝对计数断言相对化（0013 课二严格化同步家族，tasks T08 授权） | 授权同步 |
| D-T08-2 | CLI 退出码口径：invalid 行=stderr 告警+报告，exit 0（告警语义；source 缺文件=2）——spec 未定，选择+docstring 登记 | 口径选择申报 |
| D-T08-3 | search_factory MATCH 串短语化（零件号分词含 FTS5 语法字符致 fts5 syntax error→500；引号短语对常规查询语义等价）——自家模块健壮性修复 | 执行侧修复 |
| D-T09-1 | docstring"零 datetime.now"判据字面量×4 指代化（**A M1 总汇 §8 教训②同族再现，检查9 grep 自家 docstring 命中后自纠**） | 既有教训执行侧再现自纠 |
| D-T09-2 | accept_factory 检查5 查询词改 chunk 正文词（FTS 只索引 chunk text 不索引标题——探针取证后修） | 执行侧自家新脚本修正 |
| D-T09-3 | _accept_lib.login 双参签名（区别 tests.helpers 三参）调用修正 | 工具签名疏忽修正 |

## 5. 范围边界遵守（未顺手做）

- chat-lite/检索接入=未触碰（judge.py 零 diff、judge_lite 零 diff、chat 端点零改动——A M3）；判定铁律/场景包/chat-lite 审计不变式零触碰。
- 影像 OCR/补录工单=未做（诚实矩阵+阈值表 #2/#18 登记 ADR-003 人工补录边界）；DWG=未做（P1）。
- 同义词归一=暂空（诚实矩阵）；混合检索/向量库=未做（v1.1 牌②）；跨租户共享/模板市场=未做（P1）。
- 常驻定时进程=未做（CLI+cron 外部调度语义+批量端点，诚实矩阵）。
- 知识管理 UI=未做（API-only）。
- 依赖白名单制：恰三项（pdfplumber/reportlab/openpyxl）+传递依赖随 freeze；PyMuPDF 零踪迹；零"顺手"依赖。

## 6. 停止声明

**T10 出口判据全项达成（§1/§2），执行完毕，停止，交审计。** 审计由用户亲自派发（handoffs/审计指令-a-m2-knowledge.md）；D-T06-1/D-T07-1 两项请求审计优先定性。
