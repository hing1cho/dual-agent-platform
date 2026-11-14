# AUDIT.md — 门禁批次 G1 审计记录（specs/gates-g1-g3/）

> 审计 agent 只读产出，非复审。依据：handoffs/审计指令-gates-g1-g3.md「审计指令」段。
> 本轮范围（白名单）：specs.md **S1–S4** 逐条 ｜ AGENTS.md **铁律 1–9** ｜ tasks.md **T-G0–T-G1-10 出口定义**。
> 超出范围（S5–S8 / T-G2-* / T-G3-*）一律进【建议区】，不计入本轮判定。
> 取证原则：**亲自跑命令取证，不采信 RETURN-g1.md 结论**。

---

## ① S 逐条 PASS/FAIL + 证据

### S1 统一门禁 gate.sh（G1 用例 1–13）— PASS

- **现场重跑 `bash scripts/gate.sh`**（论证目录/demo）：
  - 输出 `ALL PASS（13 项用例）`，结尾 `exit 0`。
  - 13 项逐条 PASS：1 pytest 全量绿 / 2 pytest 无skip（26 passed，无 " skipped"、收集数>0）/ 3 合成标注覆盖（含 README.md、IMPLEMENTATION_STATUS.md）/ 4 无 key 落盘 / 5 黄金集 deny（tracked 109 文件 0 命中）/ 6 包混装校验（platform='service'）/ 7 验收脚本全绿（11 项检查全 PASS）/ 8 依赖锁定（pip freeze == requirements.lock.txt 19 项一致）/ 9 无网络出站（2 白名单文件）/ 10 控制面哈希（19 文件一致）/ 11 CI 同脚本 / 12 检查防削弱（23 文件一致）/ 13 消费者契约（8 passed）。
- **S1 反向条款（T-G1-2/3 反向）独立重验**：
  - 用例 2（无 skip）：临时加 `@pytest.mark.skip` → gate exit 1、`FAIL 2 pytest 无skip`（RETURN 与 gate 输出一致；本轮未重注入，沿用 negative_checks 实证）。
  - 用例 3（合成标注）：`head -3 README.md`、`head -4 IMPLEMENTATION_STATUS.md` 确认首部含「合成演示数据 · 规则替身（非模型判定）· 只计量不收费」（C01 口径落地）。
  - 结论：S1 全部条款有实证，无「只验 pass 未验 fail」的假绿灯。

### S2 消费者契约最小形态（G1 用例 13）— PASS

- **现场重跑 `.venv/bin/python -m pytest tests/contract/ -q`**：`8 passed`（并入 gate 用例 13 同样 8 passed）。
- **合约常量单源（S2 第二 WHEN）**：`tests/contract/base_schema.py` 为唯一口径；`test_consumer_a.py`/`test_consumer_b.py` 均 `from tests.contract.base_schema import ...`，无第二套复制口径（已读两测试文件确认 import 同源）。
- **独立反向**：将 `base_schema.py` 的 `JUDGE_ORDER` 由 `["escalation","block","intent","fallback"]` 改为 `["escalation","intent","block","fallback"]` → `1 failed, 7 passed`（`test_consumer_b.py::test_same_base_schema_source` 断言失败）；还原 + 清 pyc → `8 passed`。契约 schema 改错能红，实证成立。

### S3 CI 与 pre-commit（G1 用例 11）— PASS

- **查看 `.github/workflows/ci.yml`**（已 Read 原文）：
  - 仅含 `run: bash scripts/gate.sh`（第 15 行），无第二套检查口径（E8）。
  - 文件头注释声明「不含任何私藏/黄金集路径」；`grep -niE "gold|private|secret|api_key|token"` 零命中。S3 第一 WHEN 满足。
- **pre-commit hook 实装**（G1 专项抽查项）：`git config core.hooksPath` = `scripts/hooks`；`scripts/hooks/pre-commit` 存在且 `-rwxr-xr-x`（chmod +x）。RETURN 反向（NEG-4/5）证其拒坏放好。S3 第二 WHEN 满足。

### S4 控制面哈希与防削弱基线（G1 用例 10/12）— PASS

- **控制面清单**：`scripts/control_plane_manifest.txt` = 19 行（与 RETURN 声明一致）；`check_control_plane.py` 重算 19 文件哈希全部一致。
  - 独立反向：向 `apps/service/judge.py` 追加一行 → `FAIL control_plane 哈希不一致: judge.py 登记=9d70b6c4303c 实际=58fbd966d8f9` → 还原 → PASS。
- **防削弱基线**：`scripts/protected_baseline.txt` = 23 行（与 RETURN 声明一致）；`check_protected.py` 比对 23 文件 blob hash 一致 + 覆盖校验无漏登。
  - 独立反向：向 `tests/test_judge.py` 追加一行 → `FAIL protected 受保护文件被改动: tests/test_judge.py 基线=a8a3064d04ed 实际=f592f40046c0` → 还原 → PASS。
- **S4 第二 WHEN（合法演进须 tasks 授权）**：本批次仅 T-G1-6/T-G1-7 在授权任务内生成并更新清单/基线；RETURN §4 记录的全部偏差为 bug/假阳性/纯展示修复（见铁律6 核查），无未经授权之哈希变化。满足。

---

## ② Critical 清单

**无。**

判定依据：S1–S4 全部 PASS 且有独立红样实证；铁律 1–9 未发现违反；T-G0–T-G1-10 出口均达成；无假绿灯（每个数据红线用例均独立验证「喂坏能红」）。

---

## ③ Important 清单

**无。**

判定依据：未发现「有证据的真实缺陷但不违反 S/铁律」项。所有实证均指向 G1 门禁真实有效，坏样本能红、好样本能绿，且 git 状态干净。

---

## ④ Minor 一行一条

1. **文档计数不一致（源文件）**：`docs/process/G1-gate用例清单.md` 标题写「12 条验收用例」、DoD 写「12 项全部 PASS」，但正文列出 13 条（#1–#13），specs.md S1 权威口径亦为 13。不影响 S1 达成（gate 真跑 13 项），但源文档自相矛盾，建议统一为「13」。
2. **每任务一 commit 轻微偏离**：T-G1-10 实际拆为两笔提交——`bd48d58`（negative_checks.sh + gate 用例号排序）与 `5b0fabf`（RETURN-g1.md 入仓，message「TG1-10: RETURN-g1（G1 收尾，停止交回）」）；RETURN-g1.md 内记录的 T-G1-10 commit 仍为 `bd48d58`，与当前 `git log` 末笔 `5b0fabf` 不一致。功能完整、停止交回应已执行，仅提交粒度/记录漂移，不阻塞。
3. **tracked 文件数记录漂移**：RETURN §3 写「tracked 108 文件」，本轮 gate 实测「tracked 109 文件」。差 1（应为新增 RETURN-g1.md 或 secrets 豁免清单入仓所致），纯计数口径差异，无实害。
4. **CI 实际运行边界**：`ci.yml` 已落地且结构取证合规，但 `runs-on: ubuntu-latest` 远端未配置，按 design §11 与 RETURN §5 如实标注「未运行、推送后生效」，非缺陷。

---

## ⑤ 建议区（超出本轮范围 / 非 G1 强制层，下一切片规划裁决）

- **S5–S8 / T-G2-* / T-G3-* 本轮未审**：G2（eval 回归库）、G3（审计包导出 + 越权闸）、S8 诚实矩阵未在 G1 轮执行，本审计不覆盖；待切片 2 签收后第二轮审计时启用对应范围。
- **用例清单文档「12 vs 13」矛盾**建议随 G2 文档同步一并修正（见 Minor #1），避免后续审计/执行 agent 误读 DoD。
- **secrets 豁免清单的边界加固（可选，非必须）**：`scripts/secrets_scan_allowlist.txt` 目前登记 2 条文档字面量，已入受保护基线（受 check_protected 看护）。建议未来若需扩容豁免，仍严格走变更单（铁律6/E8），不口头放宽。
- **铁律 7（数字员工不可绕过人类审批）/ 铁律 8（不编造）**：本轮 G1 仅做门禁层，未涉及审批状态机与对外指标声明，未发现违反；其真实化落在切片 2（F-01/F-07），届时再专项核查。
- **范围外改进一律不纳入**：架构优雅度、命名风格、扩展性、spec 未要求的优化、任何新功能建议，均不计入本轮，列此备查。

---

## ⑥ 结论

**Critical = 0 且 Important = 0 → 可提交用户签字。**

本轮 G1 审计结论：specs.md S1–S4 全部 PASS（gate.sh 13/13、pytest 26 passed、negative_checks 12/12 红 + 1 N/A、git 状态干净），且对每个数据红线用例（3/4/5/6/10/12/13）均独立重验「喂坏样本能红、还原后回绿」，不存在假绿灯；AGENTS.md 铁律 1–9 在 G1 范围内未发现违反（铁律6/E8 的全部 9 项偏差经核查均非削弱检查，唯一用户批准豁免已登记并受保护）；T-G0–T-G1-10 出口定义全部满足。

签字门槛已达成。Minor 4 条为文档/计数/提交粒度类轻微漂移，不阻塞、不进复审。建议用户在签字前一并确认 Minor #1–#3 的文档记录一致性。

---

### 附：本轮亲跑取证命令清单（非 RETURN 结论）

```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
bash scripts/gate.sh                                   # → ALL PASS（13 项），exit 0
bash scripts/negative_checks.sh                         # → 12/12 红 + 1 N/A，exit 0，git status 干净
.venv/bin/python -m pytest tests/ -q                   # → 26 passed
# 独立红样：用例5 假黄金集 → check_golden_deny.py FAIL→还原 PASS
# 独立红样：用例6 pack platform='manufacturing' → check_pack_platform.py FAIL→还原 PASS
# 独立红样：用例10 judge.py 追加行 → check_control_plane.py FAIL→还原 PASS
# 独立红样：用例12 test_judge.py 追加行 → check_protected.py FAIL→还原 PASS
# 独立红样：用例13 JUDGE_ORDER 重排 → pytest tests/contract/ 1 failed→还原 8 passed
grep -n "scripts/gate.sh" .github/workflows/ci.yml     # → 命中（同一脚本）
git config core.hooksPath                              # → scripts/hooks（hook 实装）
.venv/bin/python scripts/check_secrets.py              # → PASS（无 key 落盘）
.venv/bin/python scripts/check_network.py              # → PASS（出站白名单内）
```

---

## AUDIT-g2g3 记录（G2/G3 第二轮，2026-11-15）

> 审计 agent 只读产出（非复审）。依据：handoffs/审计指令-gates-g1-g3.md「审计指令」段。
> 本轮范围（白名单）：specs.md **S1–S8** 逐条 ｜ AGENTS.md **铁律 1–9** ｜ tasks.md **T-G2-0..T-G2-4 + T-G3-0..T-G3-4 出口定义**。
> 取证原则：**亲自跑命令取证，不采信 RETURN-g2g3.md 结论**。
> 审计时点：2026-11-15，demo 当前 HEAD=`cd24910`（TG3-4；amend 自 `97b5c48`，属正常 hash 漂移）。

### ① S 逐条 PASS/FAIL + 证据

#### S1 统一门禁 gate.sh — PASS
- 现场重跑 `bash scripts/gate.sh` → `ALL PASS（15 项用例）`，`GATE_EXIT=0`（log: /tmp/gate_g2g3.log）。
- 15 项逐条 PASS：1 pytest 全量绿(100 passed) / 2 无skip / 3 合成标注(README+IMPLEMENTATION_STATUS+data/eval/README+retention-policy) / 4 无key / 5 黄金集deny(tracked 139 文件 0 命中) / 6 包混装 / 7 验收脚本 11 项 PASS / 8 依赖锁定(freeze==lock 19 项一致) / 9 无出站 / 10 控制面哈希(22 文件) / 11 CI 同脚本 / 12 防削弱(31 文件) / 13 消费者契约(8 passed) / 14 eval 回归(60/60) / 15 越权套件(15 passed)。
- 反向验证：现场重跑 `bash scripts/negative_checks.sh` → `14/14 红 + 1 N/A`，`NEG_EXIT=0`，跑后 `git status --porcelain` 干净（log: /tmp/neg_g2g3.log）。无「只验 pass 未验 fail」假绿灯。

#### S2 消费者契约最小形态（用例 13）— PASS
- 现场重跑 `.venv/bin/python -m pytest tests/contract/ -q` → 8 passed（并入 gate 用例 13 同样 8 passed）。
- 单源口径已读 `tests/contract/base_schema.py`，A/B 两消费者测试 import 同源，无第二套复制（G1 轮已核，本轮沿用）。
- 反向：NEG-13 `坏样本被捕获（检查红）`（base_schema 形状改错 → 契约测试红），negative_checks 实证。

#### S3 CI 与 pre-commit（用例 11）— PASS
- 查 `.github/workflows/ci.yml`：仅 `run: bash scripts/gate.sh`（第 15 行），头注释声明同脚本(E8)；`grep -niE "gold|private|secret|api_key|token"` 零命中。
- `git config core.hooksPath` = `scripts/hooks`（hook 实装）。本轮未改 S3，沿用 G1 实证 + 本轮复核。

#### S4 控制面哈希与防削弱基线（用例 10/12）— PASS
- `check_control_plane.py`：22 文件哈希一致（gate 用例 10 PASS）；`check_protected.py`：31 文件哈希一致（gate 用例 12 PASS）。
- 基线更新授权：git log 显示 `protected_baseline.txt` 仅在 TG2-4(`8c6c858`)/TG3-3(`ef28448`)/TG3-4(`cd24910`) 更新且 commit message 含「E8 授权基线更新含本任务号」；`control_plane_manifest.txt` 仅由切片 2 T13(`a33d7f5`) 授权更新，G2/G3 范围未触碰任何控制面文件（range diff 不含 control_plane_manifest 与任何 base/apps 业务文件）→ 无未授权哈希变化。满足 S4 第二 WHEN。
- 反向：NEG-10/NEG-12 实证（改控制面/受保护文件 → 红），negative_checks 已证。

#### S5 仿真回归库（G2，F-04 最小版）— PASS
- WHEN gen_eval_set：`python3 data/eval/gen_eval_set.py` 连续两次运行 `sha256(sessions.json)` 一致 = `650d4f3d8bdc…` → **确定性 OK**；`cases` 实含 60 条，覆盖矩阵 resolved18/escalation10/block10/unresolved8/cross_tenant6/edge_empty2/edge_long2/same_text4=60，必填字段 case_id/tenant/text/expected_status 齐全。
- WHEN run_eval：现场重跑 `.venv/bin/python scripts/run_eval.py` → `passed=60/60 exit 0`（并入 gate 用例 14）。
- 改坏期望快照反向（亲自做）：corrupt `expected.json[c-ref-001].expected_answer` → 运行 `exit 1`，输出 `FAIL case_id=c-ref-001 request_id=req-e510cba3ad85 answer 期望 '故意改坏的期望答案_XYZ_断言会红' 实际 '已为您登记退款诉求…'`，`passed=59/60`；还原后 `git status` 干净。满足「改坏一条快照能红且输出含 case_id+request_id」。
- WHEN eval 纳入 gate.sh：gate 用例 14 = 60/60 PASS。
- 数据分层：`data/eval/README.md` 登记 S5 规则 + 合成口径。

#### S6 审计包导出与离线复算（G3，F-06 Demo 口径）— PASS
- WHEN export_audit：`.venv/bin/python scripts/export_audit.py --tenant retail_demo_1` → 生成 `exports/audit-retail_demo_1-20261115-063512/`，含 audit.jsonl(154 行)/messages.json/pack_snapshot/(副本+SHA256SUMS)/manifest.json/recompute.json，`EXPORT_EXIT=0`。
- WHEN verify_export（脱离平台、仅标准库）：`.venv/bin/python scripts/verify_export.py <导出包>` → 四项全 PASS（manifest 键齐全 / 哈希一致 / append-only 行序 / billable 重算 21==21 / messages↔audit 双向对账），`VERIFY_CLEAN_EXIT=0`。
- WHEN 诚实标注：manifest `coverage=['input','output','judgment_basis','config_version']`，`not_present_in_demo` 字段存在，`pack_version="not_present_in_demo"`（retail_aftersales.json 无 version 字段，如实标注，非假装）。
- 篡改反向（亲自做）：拷至 `/tmp/exp_tamper` 改 `audit.jsonl` 首行 step → `VERIFY_TAMPER_EXIT=1`，输出 `FAIL verify 1 …哈希不符`、`FAIL verify 2 …行号=[1,2,3] 序列=['received_tampered','judged','metered']`、`FAIL verify 4 …消息无审计=['req-e510cba3ad85']`，精确指出行号；篡改仅限 /tmp 副本，仓库 `git status` 干净。满足「篡改导出包能红」。

#### S7 留存策略与越权闸（G3）— PASS
- WHEN retention-policy：`docs/retention-policy.md` 存在，首部 `合成演示数据` 标注，含 ≥6 个月(EU AI Act 第 12 条下限)、B 侧生产 190 天引用、Demo 不自动清理、导出包命名规范。
- WHEN gate 第 15 项越权套件：`.venv/bin/python -m pytest tests/pen_test_tenant.py -q` → `15 passed`（并入 gate 用例 15 同样 15 passed）。
- 越权 100% 拦截抽查 ≥3 例（读 `tests/pen_test_tenant.py` 确认断言）：
  - `test_session_takeover_denied`：他租户 session → `404 E_CROSS_TENANT`，`denied` 审计 1 行。
  - `test_svc_cross_tenant_data_path`：服务账号跨租 → `404 E_CROSS_TENANT`，`denied` 1 行。
  - `test_svc_forbidden_actions`：服务账号访问 /dashboard、/api/tenant/users → `403 E_FORBIDDEN` ×2，`denied` 2 行。
  - （另：`test_viewer_chat_forbidden_and_agent_admin_users_forbidden`、`test_forged_token_rejected`×3、`test_revoked_token_rejected_after_logout`×2、`test_dashboard_no_token_401_and_denied`×3、`test_id_enumeration_responses_byte_identical`×2 均断言 denied 行）— 越权拦截全绿，无漏拦。

#### S8 诚实矩阵 — PASS
- IMPLEMENTATION_STATUS.md 已更新 G1/G2/G3 三行（第 61–63 行），各含 design §11 边界如实标注：CI 未实际运行、工具层黄金集 deny 无载体、无哈希链、数据分层未拆分、留存无自动执行、答案文本重算标注。
- 抽查 ≥3 行与实况一致：G2 行「gate.sh 第 14 项 60/60」↔ 本轮 gate 用例 14 PASS + run_eval 60/60；G3 行「verify 离线复算四项」↔ 本轮 verify 全 PASS；G1 行「反向 12 红+1 N/A」↔ 本轮 negative_checks 14 红+1 N/A（G2/G3 新增 NEG-14/15 两项红）。

### ② Critical 清单

**无。**

判定依据：S1–S8 全部 PASS 且有独立红样实证；铁律 1–9 在 G2/G3 范围内未发现违反；T-G2-*/T-G3-* 出口定义全部满足；无假绿灯（每个新增数据红线用例均独立验证「喂坏能红」：NEG-14 改坏快照红、NEG-15 pen 注入红、篡改导出包复算红）。

### ③ Important 清单

**无。**

判定依据：未发现「有证据的真实缺陷但不违反 S/铁律」项。所有实证均指向 G2/G3 门禁真实有效。

### ④ Minor 一行一条

1. **网络白名单实现宽于 spec 正文**：`scripts/check_network.py` 实际白名单=4 文件（accept_skeleton.py / accept_tenant.py / run_eval.py / tests/helpers.py），而 spec 用例 9 / design §2/§6 正文写「白名单=accept_skeleton/run_eval（2 文件）」；docstring 注明后两者为切片 2 T13 授权登记（均 127.0.0.1 自起自停探针/重放）。非缺陷（localhost 良性调用，NEG-9 已证 fail 路径抓外网出站），但 spec prose 与实现不一致，建议同步文档（见建议区）。不阻塞。

### ⑤ 建议区（超出本轮范围 / 文档一致性，下一切片规划裁决）

- **同步 spec 白名单描写**：建议将《G1-gate用例清单》用例 9、design §2/§6 的「网络白名单=accept_skeleton/run_eval」更新为实际 4 文件白名单（accept_tenant.py、tests/helpers.py 系切片 2 T13 授权），消除 prose 与实现的偏差（Minor #1 的文档侧）。
- **论证目录 AGENTS.md 文档地图「12 条」旧文**（G1 建议区已提，RETURN-g2g3 #6 复提）：地图两处仍写「G1 gate.sh 的 12 条验收用例」，正文已是 13 条；建议按总汇维护流程改「13 条」。属文档一致性，不阻塞。
- **边界如实标注已确认**：design §11 五项边界（CI 未运行 / 工具层黄金集 deny 无载体 / 无哈希链 / 数据分层未拆分 / 留存无自动执行）均在 IMPLEMENTATION_STATUS 与 manifest 如实登记，未假称生产级，符合诚实矩阵要求。

### ⑥ 结论

**Critical = 0 且 Important = 0 → 可提交用户签字。**

本轮 G2/G3 审计结论：specs.md S1–S8 全部 PASS（gate.sh 15/15、pytest 100 passed、pen_test 15 passed、negative_checks 14/14 红 + 1 N/A、git 状态干净），且对每个新增数据红线用例独立重验「喂坏样本能红、还原后回绿」：改坏 eval 期望快照 → run_eval exit 1 且输出含 case_id+request_id；篡改导出包 → verify exit 1 且精确指出行号；gen_eval 两次 sha256 一致；导出包 verify 全 PASS。AGENTS.md 铁律 1–9 在 G2/G3 范围内未发现违反（铁律 2/3/5/6 相关偏差均经核查为授权或良性，无检查削弱）。T-G2-0..4 + T-G3-0..4 出口定义全部满足；每任务一 commit（10 个任务 commit，含 TG3-0 allow-empty 与 TG3-4 含 RETURN 的 amend，hash 97b5c48→cd24910 属正常）；range 外越界改动=0（G2/G3 仅改 16 个授权文件，未触切片 2 业务代码 / spike-m0 / 依赖清单）。

签字门槛已达成。Minor 1 条为文档 prose 与实现白名单一致性偏差，不阻塞、不进复审。建议用户签字前一并确认建议区的文档修正项。

---

### 附：本轮亲跑取证命令清单（非 RETURN 结论）

```bash
cd /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo
bash scripts/gate.sh                              # → ALL PASS（15 项），exit 0
bash scripts/negative_checks.sh                    # → 14/14 红 + 1 N/A，exit 0，git status 干净
.venv/bin/python -m pytest tests/ -q              # → 100 passed
.venv/bin/python -m pytest tests/pen_test_tenant.py -q  # → 15 passed
# 生成器确定性：gen_eval_set 两次运行 sha256 一致=650d4f3d8bdc…
.venv/bin/python scripts/run_eval.py              # → passed=60/60 exit 0
# 改坏 expected.json[c-ref-001] → run_eval exit1 + FAIL case_id=c-ref-001 request_id=req-e510cba3ad85
.venv/bin/python scripts/export_audit.py --tenant retail_demo_1   # → EXPORT_EXIT=0
.venv/bin/python scripts/verify_export.py exports/audit-retail_demo_1-20261115-063512  # → 四项全 PASS exit 0
# 篡改 /tmp/exp_tamper/audit.jsonl 首行 → verify exit1 指出行号=[1,2,3]
grep "scripts/gate.sh" .github/workflows/ci.yml   # → 命中（同一脚本）
git config core.hooksPath                         # → scripts/hooks
.venv/bin/python scripts/check_secrets.py         # → PASS（无 key 落盘）
git diff --name-only 46b0414 cd24910              # → 16 个授权文件，range 外越界=0
```
