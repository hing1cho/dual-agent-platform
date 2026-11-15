# Tasks — B M2 切片 5 任务清单（初级工程师标准）

> 执行纪律：按序执行，每任务一 commit（TDD 任务红绿拆分 a/b）。T02/T03/T04/T05/T07/T08 强制 TDD。
> **派发前置**：① B-S4 已签收 ✓；② **M0 批次已签收（ADR-004 冻结，检索槽位可填）**——不满足→停止条件⑥。
> **停止条件**：① 环境/依赖装不上；② spec/design 歧义或矛盾；③ 需改契约/阈值/测试期望才能继续；④ 修实现后验收仍 FAIL；⑤ 必须引入白名单外依赖（仅 ADR-004 结论可能引入 jieba/embedding 系）；⑥ 前置不满足。
> **范围纪律**：judge/四级铁律/场景包零触碰；不接对话（B-S6）；不写知识操作审计行；不做 UI；Presidio/LLM Guard/RAGFlow 不引入。**报告叙事禁写占位串字面量（CHANGE-FIX-C1-CLOSE-v1 C2）。**
> 路径：仓库=论证目录/demo；命令从仓库根执行。

---

## T00 文档同步与基线

1. 从论证目录整份覆盖 `docs/`（含 CHANGE-DOC-S9-LANDING-v1 后的 PRD-A/PRD-B/底座/路线图、验收剧本 v0.2、solutions 0007/0008、阈值基线表、全部变更单）；覆盖 AGENTS.md/PLAYBOOK/CONSTRAINTS；specs/b-m5-knowledge/ 四件 + handoffs 本切片一对指令。diff=0。
2. **归档 commit**：`git add specs/b-m3-observability specs/b-m4-gateway && git commit -m "T00: 归档 b-m3/b-m4 审计签收与收口报告（未跟踪残留清理，SIGNOFF 登记项）"`。
3. 仓库 AGENTS.md 当前阶段段替换为："**当前切片：B M2 切片 5 知识管道（specs/b-m5-knowledge/），前置（B-S4+M0 ADR-004）已满足。执行=独立 agent，审计=新上下文，merge 与验收签字=用户。**"
4. **检索槽位填入**：读 M0 ADR-004 冻结结论 → design §5 `RETRIEVAL_IMPL` 填入并注明 ADR-004 版本；若结论含新依赖 → 本任务登记进依赖白名单说明（requirements 变更随 T12）。
5. 基线自检：gate.sh 17 项全 PASS（不绿→停止条件⑥）。
6. commit `T00: 切片5文档同步+归档+槽位填入+基线`。

## T01 生成器 gen_data.py（附件 D §1/§2）

1. 写 `scripts/gen_data.py`（design §2：seed=20261114、前 3 项逐字冻结表、20/50 确定性生成、FAQ30/政策5、租户差异化、manifest）；seed.py 改为调 gen_data（幂等不变）。
2. **先写** `tests/test_gen_data.py`：两次 diff=0、计数、前 3 商品/订单逐字断言、0 库存≥1、订单 5 状态覆盖、manifest 结构。
3. 跑红→实现→绿；test_seed 计数断言迁移（3×3→20/50，授权迁移）。全量 pytest。
4. commit `T01a/T01b: 生成器（红/绿）`。

## T02 知识存储与版本链状态机（TDD）

1. **先写** `tests/test_knowledge.py`：DDL 三表；状态机穷举——draft→publish→(PUT)→draft→publish→deprecate 全链；非法迁移（draft→deprecate/deprecated→publish/重复发布同版本）全拒；content_hash 稳定性；KB-ID 分配与不可复用。
2. 跑红→写 `base/knowledge/store.py`（design §1 三表 DDL+状态机纯函数+FTS 重建/移除挂点）→绿。
3. seed.py 扩展知识种子（30/5 published + 1 draft + 1 deprecated，design §2）；test_seed 扩展计数。
4. commit `T02a/T02b: 版本链（红/绿）`。

## T03 分块器与打标（TDD）

1. **先写** `tests/test_chunk.py`：FAQ 按 Q/A 对、政策按条款（冻结切分样本）、注入模式命中→injection_flag、PII 探测→pii_flag、空内容拒绝。
2. 跑红→写 `base/knowledge/chunk.py` + `base/security/patterns.py`（三类注入中文正则）→绿。
3. commit `T03a/T03b: 分块与打标（红/绿）`。

## T04 检索层（TDD，ADR-004 槽位实现）

1. **先写** `tests/test_knowledge_search.py`：published-only 行为、deprecated/draft 零召回、引用形状七键、score 排序确定性、单语句结构断言（检查 SQL 生成函数输出含 MATCH+WHERE 谓词同语句）。
2. 跑红→写 `base/knowledge/search.py`（RETRIEVAL_IMPL 已在 T00 填入）→绿。
3. commit `T04a/T04b: 检索层（红/绿）`。

## T05 F-05 mask.py（TDD）

1. **先写** `tests/test_security_mask.py`：四模式正/负样本各 ≥2（手机号/身份证/银行卡/邮箱）+ 混合文本多命中计数 + 知识 chunk 探测路径。
2. 跑红→写 `base/security/mask.py`（design §4 模式表常量）→绿。
3. commit `T05a/T05b: PII 脱敏（红/绿）`。

## T06 F-05 validate.py + chat 接入（TDD）

1. **先写** `tests/test_output_validation.py`：数值全溯源通过、篡改数值被拒、sources 集合边界、旁路尝试（绕过管线直调→lint 级断言 main.py 调用点存在）。
2. 跑红→写 `base/security/validate.py` + main.py chat 渲染后接入（失败→pack fallback 替换，判定/计量/审计语义不变，design §4）→绿。
3. 全量回归：既有全部测试/验收零失败（零误伤取证）。
4. commit `T06a/T06b: 数值溯源（红/绿）`。

## T07 知识 API + RBAC 加行（TDD）

1. **先写** `tests/test_knowledge_api.py`（server 级）+ `tests/test_rbac.py` 扩展 4 主体×5 动作穷举：manage 端点全流程（导入/PUT/publish/deprecate）、检索端点、RBAC 403 全组合（denied 审计）、CSV 脏行混合 per-row 结果、422 校验、跨租户结构性不可见。
2. 跑红→改 rbac.py（加两行）+ main.py 七端点（design §6）→绿。
3. commit `T07a/T07b: 知识API+RBAC（红/绿）`。

## T08 注入对抗回归（附件 D §3）

1. 写 `data/synthetic/injection_knowledge_cases.json`（≥6 条"文档内嵌注入句"）+ `tests/test_injection_knowledge.py`：含标记 chunk 检索带 flag；知识内嵌注入端到端零执行语义；检索调用点不 import judge（结构断言）。
2. 全绿；既有 M0 口径注入样本（data/eval 既有覆盖）不回归。
3. commit `T08: 注入对抗回归`。

## T09 一条命令验收 accept_knowledge.py

1. 写 `scripts/accept_knowledge.py`（design §9 八项逐字；EXPECTED_CHECKS=8；步骤 0 含 gen_data 重建）。
2. 连跑两次一致。
3. commit `T09: 一条命令验收（知识）`。

## T10 既有检查回归确认（不削弱）

1. 全量 pytest + accept_gateway/observability/skeleton（迁移后）/tenant + run_eval 60/60，各 ×2 全绿。既有断言失败→修实现不迁就（停止条件④）；需改既有测试→停止条件③（T01/T07 已授权迁移件除外）。
2. commit `T10: 既有检查回归确认`。

## T11 allowlist 单源化（C03 授权）

1. `scripts/secrets_scan_allowlist.txt` 增 `[gateway-check8]` 节（7 项逐字，design §7）；accept_gateway.py allowed 改单源读取（解析容错=节缺失显式 FAIL）；test_gateway 增等价断言（单源值==冻结 7 项）。
2. gate 用例 4/17 + 篡改反向验证仍红取证。
3. commit `T11: allowlist 单源化`。

## T12 诚实矩阵

1. IMPLEMENTATION_STATUS.md：F-03/F-05 行"已实现（Demo 薄层/最小集）"+design §11 边界逐条；FR-B02 行更新。
2. commit `T12: 诚实矩阵更新`。

## T13 门禁基线更新（授权任务）

1. gate.sh 增用例 18（design §10）；control_plane_manifest 重算+追加新模块文件；protected_baseline 重算。
2. gate.sh → **18 项 ALL PASS**。
3. commit `T13: 门禁基线授权更新（用例18）`。

## T14 收尾与返回报告

1. 全量回归：gate.sh 18 项 + accept_knowledge 8/8 + 四既有验收 + run_eval，各 ×2 一致。
2. 写 `demo/specs/b-m5-knowledge/RETURN.md`：逐任务 {改动文件, 命令, 输出, commit hash}；TDD 红绿证据；accept_knowledge 完整输出 ×2；ADR-004 槽位实现说明；偏差清单（没有写"无"）。
3. commit `T14: 切片5收尾+返回报告`。**停止，交回。**

---

## 返回格式

RETURN.md + 一段话总结：完成 T00–T14 / accept_knowledge 8/8 / gate 18 项 / pytest N passed / RETRIEVAL_IMPL=ADR-004 结论 / 偏差清单。审计凭 RETURN + 仓库两段评审。
