# RETURN — B M2 切片 7：场景包机制（F-13 真实化，B-S7）

> 日期：2026-11-15 ｜ 执行=独立 agent（本会话）｜ 审计=另一新上下文（待派，见 handoffs/审计指令-b-m7-scenepack.md）
> 依据：specs/b-m7-scenepack/ 四件（行为=specs.md S1–S8，契约=design.md）＋ F-13 行（共享底座规格 v0.2，唯一来源）。
> 全部数据为合成演示数据；判定均为规则替身（非模型判定）。本文叙事遵守 C2 字面量纪律（不含会被扫描器命中的占位串）。

## 0. 前置核验（停止条件⑥）

- 开工前 `lsof -iTCP -sTCP:LISTEN`：无 demo 端口（8000/8001/8002）占用，无并发会话残留。
- 基线 gate.sh **18/18 ALL PASS**（T00 开工时实测，输出见 T00 节）。
- B-S5 签收 ✓（SIGNOFF 已随 T00 同步入库）。

## 1. 逐任务证据

### T00 文档同步与基线 — commit `f5e8c0e`

- 权威源 → demo 快照整份同步（solutions/0006 单向同步规则），同步集 diff=0 全部验证：
  `AGENTS.md`（当前阶段段替换为 B-S7 执行中）、`docs/plan/阈值基线表-v0.1.md`（#6/#14）、
  `docs/process/{CHANGE-INDEX,CHANGE-PLAN-M0-KEYTRACK-v1,注意事项与技巧总汇}.md`、
  `docs/solutions/0010-*.md`、`specs/b-m5-knowledge/{AUDIT,SIGNOFF}.md`、
  `specs/b-m7-scenepack/` 四件、`handoffs/{交接指令,审计指令}-b-m7-scenepack.md`、`handoffs/审计补充-b-m5-knowledge-v1.md`。
- **回写权威源 1 处**（0006 规则：副本较新→内容回写）：`specs/b-m5-knowledge/design.md` L54
  RETRIEVAL_IMPL 槽位已由 B-S5 执行期填实（jieba），论证目录副本仍为占位符——先回写权威源再整份同步，消除漂移。
- 同步后 gate 复跑 **18/18 ALL PASS**。

### T01 pack schema v1 校验器 — commit `76abb40`（红）/ `e06ca5e`（绿）

- **红**：先写 `tests/test_pack_schema.py`（9 用例：正 3＝最小合规/可选槽位透传/factory 枚举；负 6＝缺
  platform/非语义版本/intent 缺 answer_template/synthetic=false/词表类型错/多错报首个）→
  `ModuleNotFoundError: No module named 'base.packs.schema'`。
- **绿**：`base/packs/schema.py`（REQUIRED_SLOTS 七槽位 + 可选槽位；纯函数 `(ok, first_error)`；
  扩展点占位仅校验形状白名单）→ 9/9。
- 全量回归 **259 passed** 后才 commit（solutions/0005 规则）。

### T02 加载器与迁移 — commit `29773c3`（红）/ `0a1a17e`（绿）/ `27abf1a`（契约兼容修复）

- **红**：先写 `tests/test_pack_loader.py`（12 用例）→ `ImportError`（loader 不存在）。
- **绿**：`base/packs/loader.py`（schema→platform 校验→返回；`LoadError(load_path, field_path)`）；
  `judge.load_pack` 迁移为薄委托（签名不变，四级判定逻辑零改动——diff 仅 import/委托）；retail 包迁移
  v1.1.0：**diff=+1 行（pack_version 字段），intents/词表/话术逐字不动**。
- 全量回归 **1 failed**：既有消费者契约 `tests/contract/test_consumer_a.py::test_load_pack_rejects_non_service_platform`
  断言拒载异常类型 ValueError＋消息含「platform 校验失败」短语。**修实现不修检查**（T02c）：
  ①`LoadError(ValueError)`；②platform 归属判别字段存在即先校验（fixture 缺 pack_version 时不让缺失槽位报错
  遮蔽归属错误）；③platform 拒载消息含契约短语。修复后全量 **269 passed**。
- 结构断言进 test_pack_loader：judge.py/main.py 无 `json.load` 直读 pack。

### T03 租户选择 — commit `4865261`（红）/ `3a94ced`（绿）

- **红**：先写 `tests/test_pack_selection.py`（5 用例：DDL pack_id 列/种子两租户默认/registry 登记/未注册拒/
  chat 默认选择 API 级）→ `ImportError: resolve_pack_path`。
- **绿**：seed.py（PLATFORM_DDL 加 `pack_id TEXT`＋TENANT_CONFIG_DEFAULTS 两租户均 retail_aftersales＋INSERT
  列扩展）；`base/packs/registry.json`（id→路径，可提交）；loader 增 `resolve_pack_path`（未注册→LoadError）；
  main.py chat 增 `_tenant_pack()`（tenant_config.pack_id → registry → loader；无行/空值=代码默认
  retail_aftersales；pack_version 公式不变 scenario@hash 前 8 位；LoadError→E_INTERNAL 带 request_id）。
  **apps 层取包改从 base.packs.loader 直取**（S2 口径，judge 委托保留给既有单参调用方）。
- pack 组测试 24/24；全量 **274 passed**。

### T04 F-13 验收题落地 — commit `4d2b18f`（基线重算，见偏差 D2）/ `38e9399`

- `apps/service/packs/digital3c.json`（pack-service-digital3c@1.0.0，config-only：保修查询/退换货/维修进度
  三意图＋包级拦截（激活/拆封/刷机）＋升级词表，话术全部带合成标注）。
- `scripts/gen_data.py` 追加段：`write_digital3c_seed()` → `data/synthetic/digital3c_seed.json`
  （租户 2 两条 3C 商品 P-2-021/P-2-022，按契约 §1 续序；**独立种子文件，不并入租户库 20 商品**——
  既有 20/50 计数检查零改动，见偏差 D6）。两次运行字节级一致。
- fixtures：`specs/b-m7-scenepack/fixtures/{pack-service-digital3c,digital3c_seed}.json`（活路径字节一致
  副本，防双源漂移有专项测试断言）。
- `tests/test_pack_selection.py` 验收题用例 5 个：复制入库→控制面哈希不变→loader 可载→22 商品入库→
  租户 2 切包三层语义（保修 resolved/拦截 escalated/投诉 escalated）→租户 1 retail 语义隔离→复原；
  反向：schema.py 追加探针字节→控制面红→复原→PASS。全量 **279 passed**。

### T05 accept_scenepack.py — commit `5d50333`

- `scripts/accept_scenepack.py`，EXPECTED_CHECKS=8（S7 八项逐字），执行规则沿用 accept_skeleton §9
  （步骤 0 重建种子+清 logs、自起自停、SO_REUSEADDR 探针、try/finally 必杀）。
- **连跑两次 8/8 全 PASS 一致**（输出含：检查 3 基线 PASS/复制后 PASS/商品数=22；检查 8
  expected=retail_aftersales@0fdda90a）。

### T06 既有回归 + 诚实矩阵 — commit `6598cb1`（T06a 留档）/ `0957e4c`（T06b）

- T06a 全绿取证：pytest **279 passed**；accept_skeleton **11/11**；accept_observability **8/8**；
  accept_gateway **8/8**；accept_knowledge **8/8**；run_eval **60/60 ×2**。零代码改动→留档空 commit。
- T06b：IMPLEMENTATION_STATUS F-13 行 桩→**已实现（Demo 薄层）**＋design §6 边界逐条
  （扩展点仅占位/单产品单考+M5 前补验承诺/无热更新/无 UI/A M0 薄场景正式化未做登记）；他行不动。

### T07 门禁基线更新（授权任务）— commit `e681730`

- gate.sh：头注＋**用例 19=accept_scenepack**（既有 1–18 逐字零改动）＋汇总 19 项。
- check_network 白名单：`scripts/accept_scenepack.py` 登记（0007 判定式四条件满足：同类先例=accept_knowledge
  C03 先例；只增不减 +1；可一行回滚；本 RETURN 显式申报）。过程中一处逗号误入注释行内致白名单未生效，
  随即修正后才跑 gate（committed 状态正确，未影响任何提交态）。
- protected_baseline 重算（gate.sh/check_network.py 变更登记；46 文件覆盖校验无漏登）。
- **gate 19 项 ALL PASS 共 3 次**（含 2 次连跑；rc=0）。

### T08 收尾 — 本文件

- 交付树终态取证：RETURN.md 落盘后 gate 复跑（见 §3）。

## 2. F-13 验收题核心（机器判据汇总）

正向（accept_scenepack 检查 3/4 + test_pack_selection）：
1. 基线 `check_control_plane` PASS（32 文件哈希一致）；
2. 从 fixtures **真实复制** pack＋数据两文件进树 → `check_control_plane` 仍 PASS（manifest 不含包/数据文件
   ——只加了包与数据，未动控制面）；
3. loader 加载 digital3c 成功（schema v1＋E6 校验通过）；
4. 2 条 3C 商品入库租户 2（20→22）；
5. 租户 2 切包（直改库，演示口径）后 /api/chat 判定按新包语义：保修意图 resolved＋话术含新包标记、
   「已激活」命中包级 block→escalated＋block_answer、「投诉」命中 escalation→escalated＋escalation_answer；
6. 租户 1 不受影响：退款仍按 retail 包 refund 意图话术逐字命中；
7. 实验后复原：pack_id 回默认、实验商品移除、控制面仍 PASS。

反向（检查 5 + test_reverse）：控制面任一文件（base/packs/schema.py）变更 → `check_control_plane` FAIL；
复原 → PASS。控制面 manifest 现登记 32 文件（30 既有＋base/packs/{schema,loader}.py，design §5 30→32）。

## 3. T08 出口判据终态

| 判据 | 结果 |
|---|---|
| accept_scenepack 8/8 ×2 一致 | ✓（T05 节两次运行；交付树终态复跑见下） |
| gate.sh 19 项 ALL PASS ×2 | ✓（T07 三次；RETURN 落盘后终态复跑=本节） |
| pytest 全量 | ✓ 279 passed |
| 既有四验收＋run_eval 零回归 | ✓ 11/8/8/8＋60/60 ×2 |
| 每任务一 commit | ✓ f5e8c0e/76abb40/e06ca5e/29773c3/0a1a17e/27abf1a/4865261/3a94ced/4d2b18f/38e9399/5d50333/6598cb1/0957e4c/e681730＋本 commit |
| 判定逻辑零改动 | ✓ judge.py 四级顺序/意图匹配机制零触碰（diff 仅 load_pack 委托化） |

**交付树终态 gate 复跑**（RETURN.md 已落盘、含全部未跟踪件后）：`bash scripts/gate.sh` →
**19/19 ALL PASS，rc=0**。注册表终态：accept_scenepack 检查 8 expected=retail_aftersales@0fdda90a
（v1.1.0 迁移后 hash）。

## 4. 偏差清单（含解释；无则写"无"——本切片有 8 项，逐条申报供审计定性）

- **D1（T02 提交纪律）**：T02b commit 时全量含 1 个红（既有消费者契约测试），违反 solutions/0005
  「红转绿后必须全量回归再 commit」——本应 amend/延后。处置：T02c 独立 commit 修复（修实现不修检查，
  LoadError 继承 ValueError＋platform 归属先行＋契约短语保留），修复后全量 269 全绿。检查器零改动。
  审计请复核 T02c diff 与契约测试语义未变。
- **D2（T07 授权项提前）**：tasks.md 将 manifest/protected 重算列在 T07；T04 验收题测试依赖当前基线
  （T02/T03 已改控制面文件），故重算以独立 commit `4d2b18f` 提前执行（commit 信息含任务号，符合
  check_control_plane 头注的更新规则）。T07 实际剩余项=用例 19＋白名单＋protected 再重算。登记≠豁免：
  manifest 变更均为 design §5 授权范围（30→32＋T02/T03 变更文件哈希）。
- **D3（registry.json 不入控制面 manifest）**：design §3 将 registry.json 定为"id→path 映射，可提交"，
  design §5 的 manifest 增量只列 schema/loader 两文件（30→32）——registry.json 未入 manifest。定性为
  配置登记文件（数据）而非控制面代码：若入 manifest，则未来任何新增场景（F-13 判据：只加包与数据）都要
  改 registry→触发控制面哈希变化，与 E5 判据冲突。已在两处注释与 RETURN 记录。
- **D4（gen_data 追加段口径）**：design §4「种子数据：租户 2 增 2 条 3C 商品（gen_data 追加段，前 3 项
  不变式不破）」。实现为**独立种子文件**（`data/synthetic/digital3c_seed.json`），不改租户库默认 20 商品
  ——若并入 gen_data 的租户商品序列，`test_gen_data`（20/租户）与 accept_knowledge 检查 1（计数 20/50）
  全部假红，削弱既有检查需用户批准（E8）。入库时机=F-13 验收实验（复制入库），与 S4「复制…入库」语义
  一致。A-S2 若需正式化再走变更单。
- **D5（fixtures 目录为新增交付物）**：design §4「accept_scenepack 把两文件复制进树」需复制源。选择在
  specs/b-m7-scenepack/fixtures/ 放置两文件字节一致副本（非改检查；防打地鼠：有专项测试断言
  fixtures≡活路径字节一致，漂移即红）。
- **D6（T03/T04 测试在红阶段的自我修正）**：T02a/T03a 为本切片新写测试，红阶段两次细化断言
  （委托 patch 目标改为 judge 别名绑定；chat 响应无 intent 键改用话术特征断言）。均为新测试编写期修正，
  不涉既有检查；既有检查零改动。
- **D7（accept_scenepack 检查 3/4 边界划分）**：S7 检查 3=复制+哈希+可载+数据入库，检查 4=切包语义+隔离+
  复原——两检查合占同一实验流程，检查 3 的哈希取证与检查 4 的功能取证按 S7 文案拆分实现，语义覆盖完整。
- **D8（main.py 取包入口）**：S2「apps 层取包一律经 loader」。main.py 直取 base.packs.loader（含
  expect_platform 语义），judge.load_pack 薄委托保留以兼容既有单参调用方（tests/contract、
  scripts/export_audit 等）。结构性断言（无 json.load 直读）落 test_pack_loader。

## 5. 遗留与交接

- 审计请按 审计指令-b-m7-scenepack.md 执行；重点抽样建议：检查 3/5 亲自复跑、D1 契约兼容修复 diff、
  D3 registry.json 定性、T04-pre 基线 commit 授权链。
- 未定项（非本切片范围）：A M0 config-only 薄场景正式化（A-S0 收尾）；跨境/导购异构补验（B M5 前置）；
  扩展点实现（A-S2/A-S4/B-S8）。
