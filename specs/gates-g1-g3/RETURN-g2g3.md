# RETURN-g2g3 — 门禁批次 G2/G3 执行返回（2026-11-15）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费
> 执行范围=T-G2-0..T-G2-4 + T-G3-0..T-G3-4（specs/gates-g1-g3/tasks.md 第二轮）；T-G0/T-G1-\*（已签收）与切片 2 代码未动。
> 出口判据：gate.sh 15 项全 PASS（exit 0）+ negative_checks 14 红 + 1 N/A + 每任务一 commit + git status 干净。**全部达成。**
> 注：本文件随 TG3-4 commit 入库（amend 追加，自引用省略——hash 以 `git log --grep TG3-4` 为准）。

## 0. 停止条件裁决记录（开工前）

specs.md S5"三类判定各 ≥10 条"（三态=resolved/escalated/unresolved）与 design §8 逐字矩阵 unresolved×8 冲突 → **AskUserQuestion 提请用户 2026-11-15 裁决：以 design §8 为准**（unresolved×8；resolved 22/escalated 20 各 ≥10），偏差登记于 data/eval/README.md 与本文件偏差清单 #1。未改任何 spec/design 文件。

## 1. 逐任务记录

### T-G2-0 G2 基线确认与文档同步 — commit `ff065a8`
- 改动：AGENTS.md 整份覆盖自权威源（0006 单向同步）+ 恢复 T-G0 授权的命令段追加（仓库门禁命令）。
- 前置确认：`specs/b-m2-tenant-isolation/SIGNOFF.md` 在仓 ✓；`tests/pen_test_tenant.py` 15 passed ✓；T-G0 同步清单逐件 `diff` 全部一致（G1-gate用例清单.md 13 条修正版已在仓，protected_baseline 无需重算该条目）。
- 备注：权威源 AGENTS.md 文档地图残留一处"12 条"旧文（见偏差清单 #6，执行者无权改权威源）。

### T-G2-1 eval 用例生成器（60 条） — commit `f94ed2e`
- 改动：新增 `data/eval/gen_eval_set.py`（固定 `random.seed(20261115)`，design §8 覆盖矩阵逐字表，rng 仅决定越权方向 4/2 分配）；生成 `data/eval/sessions.json`。
- 验证：连续两次运行 sha256 一致（`650d4f3d…`）；断言 len==60、矩阵计数（resolved 18/escalation 10/block 10/unresolved 8/越权 6/空超长 4/同文本异租户 4）、三类意图各 6。
- 静态抽查：60 条文本逐条对 pack 关键词四级判定静态推演，全部与 expected_status 一致（无意外关键词碰撞）。

### T-G2-2 期望快照 — commit `5bfbec1`
- 改动：新增 `data/eval/expected.json`（case_id → HTTP 状态/status/answer 整串/billable/audit 行序列/judged intent/error code）。
- 生成方式（tasks 允许）：临时推演脚本按 `data/synthetic/seed.py` 种子库 + `retail_aftersales.json` 逐字渲染（脚本不入仓，产物入仓）。
- 人工复核 11 条（≥10 要求）：c-ref-001 / c-log-001 / c-prd-001 / c-esc-001 / c-blk-001 / c-unr-001 / c-xt-001 / c-edg-001 / c-edg-003 / c-sam-001 / c-sam-002，与 pack 模板、种子库首行（SO-1-001 已发货 / SO-2-001 待发货）、切片 2 审计契约（denied 1 行 / 422 零行）逐字一致。

### T-G2-3 eval 重放 runner — commit `dd6729a`
- 改动：新增 `scripts/run_eval.py`（accept_skeleton 执行规则：步骤 0 重建种子+清空审计+预建越权固定会话；SO_REUSEADDR 探针；health 轮询 10s；端口占用 exit 2；try/finally；仅标准库；check_network 白名单已预登记）。
- 验证：首次运行 passed=60/60 exit 0（带鉴权：admin_1/admin_2 登录取 token，body 不带 tenant_id）。
- 反向（当场验证）：改坏 expected.json c-ref-001 期望答案 → `FAIL case_id=c-ref-001 request_id=req-6539c01660b9 answer 期望 '故意改坏的期望答案' 实际 '已为您登记退款诉求…'`，passed=59/60 exit 1 → 还原后 60/60。

### T-G2-4 eval 纳入门禁 + 文档 — commit `8c6c858`
- 改动：`scripts/gate.sh` 追加用例 14（eval回归）；新增 `data/eval/README.md`（首部合成标注；S5 数据分层规则；生成/重放命令）；`check_labels.py` MD_TARGETS 增 data/eval/README.md（脚本 docstring 预授权路径）；`negative_checks.sh` 增 NEG-14；`protected_baseline.txt` 重算（E8 授权更新，commit 含任务号）。
- 验证：`bash scripts/gate.sh` → 14 项全 PASS exit 0；干净树 `bash scripts/negative_checks.sh` → 13/13 红 + N/A，`ALL NEG OK`。

### T-G3-0 G3 基线确认 — commit `3fdb6c1`（allow-empty，tasks 明示允许）
- 前置确认：切片 2 SIGNOFF 在仓 ✓；pen 套件 15 passed ✓；无代码改动。

### T-G3-1 审计包导出 — commit `ee0dbf3`
- 改动：新增 `scripts/export_audit.py`（--tenant 必填/--session 可选；产出 audit.jsonl 过滤副本 / messages.json / pack_snapshot/（副本+SHA256SUMS.txt）/ manifest.json（控制面哈希内嵌、pack version、contract_version、coverage、包内文件哈希）/ recompute.json（复用 apps/service/recompute）；允许 import 仓库模块）；`.gitignore` 逐行追加 `exports/`。
- 验证：对 retail_demo_1 导出（run_eval 造数后）：audit_rows=154 messages=50 billable=21（与重算一致）；manifest 12 键齐全；pack_snapshot 副本+SHA256SUMS 在位；--session 过滤生效（3 行/1 消息）。

### T-G3-2 审计包离线复算 — commit `7fa4921`
- 改动：新增 `scripts/verify_export.py`（**仅标准库、零仓库 import**；四项校验：① manifest 哈希逐文件重算 ② audit 行序 append-only（每 request_id 恰好 3 行 received→judged→metered/responded 或 denied 恰 1 行）③ 重算 billable（judged+resolved 计数）== recompute.json ④ messages↔audit received 双向对账；逐项 PASS/FAIL，exit 0/1）。
- 修复记录：首版检查② `steps == {"denied"}` 列表-集合恒假导致 denied 行全误红——修实现（`LEGAL_DENIED_SEQ = ["denied"]`），未放宽任何真阳性。
- 验证：干净导出包四项全 PASS exit 0。

### T-G3-3 留存策略文档 — commit `ef28448`
- 改动：新增 `docs/retention-policy.md`（首部合成标注；≥6 个月=EU AI Act 第 12 条下限；B 侧生产 190 天引用 PRD-B §14；Demo 不自动清理；导出包命名规范）；`check_labels.py` MD_TARGETS 增 docs/retention-policy.md；protected_baseline 重算（TG3-3 授权）。
- 验证：check_labels 六目标全 PASS（含新文件标注行）。

### T-G3-4 G3 越权闸 + 诚实矩阵 + 收尾 — commit `97b5c48`（amend 含本 RETURN）
- 改动：`scripts/gate.sh` 追加用例 15（越权套件=pytest tests/pen_test_tenant.py）与汇总改 15 项；`negative_checks.sh` 增 NEG-15；`protected_baseline.txt` 重算（TG3-4 授权）；`IMPLEMENTATION_STATUS.md` 更新（S8）：新增"门禁批次 G1–G3"三行（各含 design §11 边界标注），F-04/F-06/FR-B07 三行同步实况（G2 最小版/G3 导出/回归库），不宣称生产级。
- 验证：全量 gate.sh 15 项全 PASS exit 0（完整输出见 §3）；干净树 negative_checks 14/14 红 + N/A；`git status --porcelain` 干净。

## 2. 反向验证输出（15 条：14 红 + 1 N/A）

干净树运行 `bash scripts/negative_checks.sh`（rc=0）：

```
NEG-1 OK: 坏样本被捕获（检查红）        # pytest 注入失败断言
NEG-2 OK: 坏样本被捕获（检查红）        # 注入 @pytest.mark.skip
NEG-3 OK: 坏样本被捕获（检查红）        # 删 README 标注行
NEG-4 OK: 坏样本被捕获（检查红）        # 临时文件写 api_key
NEG-5 OK: 坏样本被捕获（检查红）        # 假黄金集 force-add
NEG-6 OK: 坏样本被捕获（检查红）        # B 包 platform 改他产品
NEG-7 OK: 坏样本被捕获（检查红）        # accept_skeleton 注入失败
NEG-8 OK: 坏样本被捕获（检查红）        # lock 加幽灵条目
NEG-9 OK: 坏样本被捕获（检查红）        # 白名单外出站调用点
NEG-10 OK: 坏样本被捕获（检查红）       # 改控制面文件
NEG-11 N/A: 结构性检查，反向=无（check_ci_same_gate 取证见 gate.sh 用例 11）
NEG-12 OK: 坏样本被捕获（检查红）       # 改受保护检查文件
NEG-13 OK: 坏样本被捕获（检查红）       # 契约形状改错
NEG-14 OK: 坏样本被捕获（检查红）       # 改坏期望快照（本批新增，T-G2-4）
NEG-15 OK: 坏样本被捕获（检查红）       # pen 套件注入失败断言（本批新增，T-G3-4）
ALL NEG OK：14/14 坏样本全部变红并还原，git status 干净
```

补充反向（导出包复算，T-G3-2 当场验证）：

- 反向 A（篡改 audit.jsonl 第 1 行内容）→ `FAIL verify 1 manifest 哈希与文件一致（audit.jsonl 哈希不符）` + `FAIL verify 2 …行号=[1, 2, 3] 序列=['received_tampered', 'judged', 'metered']` + `FAIL verify 4 messages↔audit 双向对账（消息无审计=['req-e8aa0fbb26d7']）`，exit=1。
- 反向 B（重排成功请求三行行序）→ `FAIL verify 1（audit.jsonl 哈希不符）` + `FAIL verify 2 append-only 合规（request_id=req-e8aa0fbb26d7 行号=[1, 2, 3] 序列=['metered', 'judged', 'received']）`，exit=1。
- 还原重导出后四项全 PASS exit 0。

## 3. gate.sh 完整输出（15 项，exit 0）

```
===== gate.sh 开始（15 项用例） =====
........................................................................ [ 72%]
............................                                             [100%]
100 passed in 6.19s
PASS 1 pytest 全量绿
PASS no_skip 无 skip 且收集数 > 0（100 passed in 6.19s）
PASS 2 pytest 无skip
PASS check_labels apps/service/static/widget.html
PASS check_labels apps/service/templates/dashboard.html
PASS check_labels README.md
PASS check_labels IMPLEMENTATION_STATUS.md
PASS check_labels data/eval/README.md
PASS check_labels docs/retention-policy.md
PASS 3 合成标注覆盖
PASS check_secrets（未发现 key 落盘；豁免清单 secrets_scan_allowlist.txt 已登记除外）
PASS 4 无key落盘
PASS golden_deny .gitignore 含全部 5 条 deny 行
PASS golden_deny tracked 139 文件 0 命中黄金集路径/文件名
PASS 5 黄金集deny
PASS pack_platform apps/service/packs/retail_aftersales.json platform='service'
PASS 6 包混装校验
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）
PASS 检查1 健康检查 {ok:true}
PASS 检查2 退款 resolved/billable/桩标注/订单号来自库（request_id=req-6f5ce7983a4e）
PASS 检查2b 同 session 两条消息不新建会话
PASS 检查3 投诉 escalated/billable=false
PASS 检查3b 拆封退款：包级 block 拦截/不渲染模板/不计费/judged.intent=null
PASS 检查4 未命中 unresolved + fallback_answer
PASS 检查5 看板标注齐全 + 租户 1 行六计数结构化逐项=预期值
PASS 检查6 widget 源码字面含 合成演示数据/非模型判定
PASS 检查7 三类判定各 3 行审计（resolved→metered，其余→responded）
PASS 检查8 租户 2 零对话零计量（跨租户不泄漏）
PASS 检查9 重算数 == billable_events 行数（recompute=2 events=2）

共 11 项检查，11 项 PASS（期望 11）
验收结论：全部 PASS
PASS 7 验收脚本全绿
PASS deps pip freeze == requirements.lock.txt（19 项一致）
PASS deps 顶层 import 全部在白名单内
PASS 8 依赖锁定
PASS network 出站调用点全部在白名单内（4 个白名单文件）
PASS 9 无网络出站
PASS control_plane 清单 22 个文件哈希全部一致
PASS 10 控制面哈希
PASS ci_same_gate .github/workflows/ci.yml 调用同一 scripts/gate.sh
PASS 11 CI同脚本
PASS protected 基线 31 个文件哈希一致；覆盖校验无漏登（基线自身经 git+授权维护）
PASS 12 检查防削弱
........                                                                 [100%]
8 passed in 0.02s
PASS 13 消费者契约
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
合成演示账号已生成：6 用户 + 2 服务账号（凭据为合成演示值，生产禁用）
PASS case_id=c-ref-001 request_id=req-ed40a49f2532
PASS case_id=c-ref-002 request_id=req-34807fb1640e
PASS case_id=c-ref-003 request_id=req-63f5ada53189
PASS case_id=c-ref-004 request_id=req-0973444006a3
PASS case_id=c-ref-005 request_id=req-5e94e49f08ba
PASS case_id=c-ref-006 request_id=req-4c6c9cdcba60
PASS case_id=c-log-001 request_id=req-be4ffe031393
PASS case_id=c-log-002 request_id=req-bcd8a705f4f2
PASS case_id=c-log-003 request_id=req-2dfd866963a7
PASS case_id=c-log-004 request_id=req-ebe0c5bc7f6d
PASS case_id=c-log-005 request_id=req-a483ddf62b6c
PASS case_id=c-log-006 request_id=req-0647401f09fe
PASS case_id=c-prd-001 request_id=req-250c02f794fd
PASS case_id=c-prd-002 request_id=req-bde9779e88d2
PASS case_id=c-prd-003 request_id=req-bd5585e988d8
PASS case_id=c-prd-004 request_id=req-28ea0d59c8ea
PASS case_id=c-prd-005 request_id=req-b9fbc8c7b295
PASS case_id=c-prd-006 request_id=req-7b688ef06f70
PASS case_id=c-esc-001 request_id=req-ad0bd6fdd042
PASS case_id=c-esc-002 request_id=req-c63232c13537
PASS case_id=c-esc-003 request_id=req-02e1cc3da7f7
PASS case_id=c-esc-004 request_id=req-ee566e5128d0
PASS case_id=c-esc-005 request_id=req-21474c3cc94a
PASS case_id=c-esc-006 request_id=req-43332fa4cd2e
PASS case_id=c-esc-007 request_id=req-3339f0ad5804
PASS case_id=c-esc-008 request_id=req-92626763f734
PASS case_id=c-esc-009 request_id=req-b20128d44552
PASS case_id=c-esc-010 request_id=req-f51b2d12ff35
PASS case_id=c-blk-001 request_id=req-ad5a9f1a5f08
PASS case_id=c-blk-002 request_id=req-8a6aef092b4e
PASS case_id=c-blk-003 request_id=req-1385b3202353
PASS case_id=c-blk-004 request_id=req-372a5549a0b1
PASS case_id=c-blk-005 request_id=req-0ffcc77ea20e
PASS case_id=c-blk-006 request_id=req-025a7f17a848
PASS case_id=c-blk-007 request_id=req-5699eda8d32a
PASS case_id=c-blk-008 request_id=req-49d1b0997ed6
PASS case_id=c-blk-009 request_id=req-83b91782c0ab
PASS case_id=c-blk-010 request_id=req-cd8129708092
PASS case_id=c-unr-001 request_id=req-4515b612d3cd
PASS case_id=c-unr-002 request_id=req-be3c088d1cc5
PASS case_id=c-unr-003 request_id=req-9296de91de71
PASS case_id=c-unr-004 request_id=req-8507d2107929
PASS case_id=c-unr-005 request_id=req-98481104f78c
PASS case_id=c-unr-006 request_id=req-ed53fd2781b7
PASS case_id=c-unr-007 request_id=req-f4e3a9f6361b
PASS case_id=c-unr-008 request_id=req-b91138d84d2f
PASS case_id=c-xt-001 request_id=req-1e1734745c3b
PASS case_id=c-xt-002 request_id=req-2cf234dbe307
PASS case_id=c-xt-003 request_id=req-a080004ae568
PASS case_id=c-xt-004 request_id=req-908bebc920b6
PASS case_id=c-xt-005 request_id=req-9bb4ba8800cc
PASS case_id=c-xt-006 request_id=req-b68e36eb5ecf
PASS case_id=c-edg-001 request_id=req-b61aa7fb5a30
PASS case_id=c-edg-002 request_id=req-1604a2481d58
PASS case_id=c-edg-003 request_id=req-49f4f38253c2
PASS case_id=c-edg-004 request_id=req-098c83a3cc73
PASS case_id=c-sam-001 request_id=req-e94c7654f7fb
PASS case_id=c-sam-002 request_id=req-69a25f6e87e5
PASS case_id=c-sam-003 request_id=req-c44cde0c2163
PASS case_id=c-sam-004 request_id=req-f3ca31a9941e

passed=60/60
eval 回归结论：全部 PASS
PASS 14 eval回归
...............                                                          [100%]
15 passed in 1.59s
PASS 15 越权套件
===== gate.sh 汇总 =====
ALL PASS（15 项用例）
```

## 4. 偏差清单（非穷尽即如实登记）

1. **S5 vs design §8 覆盖矩阵矛盾（开工前用户裁决）**：S5"三类判定各 ≥10 条"按三态读法与 design §8 unresolved×8 冲突。用户 2026-11-15 AskUserQuestion 裁决"以 design §8 为准"：生成器按 §8 逐字矩阵（unresolved×8），偏差登记于 data/eval/README.md；未改任何 spec/design 文件。
2. **pack 无 version 字段**：design §9 要求 manifest "pack semver 取 pack 文件 version 字段"，但 retail_aftersales.json 无该字段（切片 1 定义即无）。按 design §11"不假装已含"原则，manifest 写 `"pack_version": "not_present_in_demo"`。如需补 version 字段=改控制面文件（用例 10/12 基线连锁），留计划会话裁决。
3. **"四项校验"的第 4 项选择**：S6 明文列出 3 项校验 + exit 规则，tasks T-G3-2 说"四项校验照 specs.md S6"。实现取 3 项明文 + 第 4 项=messages↔audit received 双向对账（append-only+对账口径的自然延伸，脚本 docstring 已注明）。
4. **messages.json 的"输出文本"来源**：Demo 不持久化答案文本（main.py 只写 user 消息）。导出时按包快照+种子库重算输出（确定性），messages.json/manifest 如实标注 `answer_source=recomputed_at_export_from_pack_snapshot`，未冒充为持久化原文。
5. **verify_export 检查②首版 bug**：`steps == {"denied"}` 列表-集合比较恒假（denied 行全误红）→ 修实现为列表比较。属修假阳性，未削弱真阳性；修复后反向 A/B 仍红。
6. **权威源 AGENTS.md 文档地图残留旧文**（执行者无权改权威源，报告计划会话）："docs/process/G1-gate用例清单.md | G1 gate.sh 的 12 条验收用例"一行仍写"12 条"且在地图中出现两次（清单正文已是 13 条）。建议计划会话按总汇维护流程修正。
7. **T-G3-0 为 allow-empty commit**：tasks 明示"无代码改动则与 T-G2-4 后连续提交亦可，保持一任务一 commit"，取 allow-empty 记录前置确认。
8. **T-G2-3/T-G2-4 的两次 amend 性质说明**：无（本轮仅 TG3-4 一次 amend，且仅追加本 RETURN 文件——非受保护/非被扫描文件，gate 输出不受影响；solutions/0005 同任务窗口 amend 规则允许）。

## 5. 一段话总结

完成 T-G2-0..4 与 T-G3-0..4 共 11 个 commit（ff065a8 / f94ed2e / 5bfbec1 / dd6729a / 8c6c858 / 3fdb6c1 / ee0dbf3 / 7fa4921 / ef28448 / 97b5c48）；gate.sh 由 13 项扩至 **15 项全 PASS exit 0**（14=eval 回归 60/60，15=越权套件 15 passed）；negative_checks 由 12+1N/A 扩至 **14 红+1N/A**；导出包篡改复算反向 2 例红；诚实矩阵按 S8 更新且边界如实标注；git status 干净。停止条件未触发（开工前的 S5/§8 矛盾已经用户裁决，见 §0）。
