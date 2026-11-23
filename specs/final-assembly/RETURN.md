# RETURN — 总装批次 T06 终态回执（含 F-1 修复段）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链=specs/final-assembly/ 四件+CHANGE-PLAN-FINAL-v1+CHANGE-PLAN-F1-TENANT-v1（F-1 修复，用户 2026-11-23 亲批）。
> 本文件=T06 出口回执（核对清单+彩排记录指针+F-1 修复段）；执行侧事实记录=同目录 EXECUTION-NOTES.md。**按 tasks.md T06：写完即停止，交审计**（审计指令=handoffs/审计指令-final-assembly.md）。

## 1. F-1 修复段（commit `f1-fix1`=32a1576，2026-11-23）

### 1.1 断言账：检查8 改写前后逐条对照

授权=CHANGE-PLAN-F1-TENANT-v1 §2.1（组合改写，EXPECTED_CHECKS=8 不变；仅增断言不增检查号=gate 计数/文档计数零 ripple）。

| # | 断言 | 改写前（旧检查8） | 改写后（新检查8） | 处置 |
|---|---|---|---|---|
| 1 | 退款目标单 | agent1→SO-1-001 | ①反题 SO-1-001+②成功换单 SO-1-002 | 旧单转反题（检查6 已由 svc1 executed=SEC1 订单级唯一守卫必拒）；成功覆盖换单保留 |
| 2 | HTTP 状态 | st==200 | st_g==200 且 st_s==200 | 双路均断言 |
| 3 | 业务状态 | status=="resolved" | ①"escalated"+②"resolved" | 反题新增断言 |
| 4 | 计费 | billable is True | ① is False+② is True | 反题=零计费口径（S1 守卫拒绝不构成办结） |
| 5 | 审计步序 | 恰 ["received","judged","refund","metered"] | ①恰 ["received","judged","responded"]（零 refund、零 metered 行）+②恰 ["received","judged","refund","metered"] | 旧 4 行链路断言=SEC1 后已过期（脚本自相矛盾），由授权改写；②保留原覆盖 |
| 6 | 话术 | （无） | ①answer 含「已登记」（pack refund_duplicate_answer） | 新增断言（行为先例=tests/test_chat_refund_wiring.py::test_refund_duplicate_direct_wiring） |
| 7 | denied | denied_delta==0 | 两组共享 denied_delta(d0)==0 | 语义等价（两路各 0 行，单调非负下和=0⇔各=0） |
| 8 | check 文本 | 「成功路径审计 received→judged→refund→metered（恰 4 行）」 | 「退款审计组合：守卫反题 SO-1-001 escalated 恰 3 行零 refund/metered+成功链路 SO-1-002 resolved 恰 4 行」 | 模块头部检查项摘要行同步 |

**红线核对**：apps/ base/ 零触碰（git diff f1-fix1 仅 3 文件=脚本+两文档）；检查1–7 零触碰（两跑逐行 PASS 佐证）；零既有断言删除（仅检查8 一处经授权改写）；accept_tenant.py 不在 check_protected.py PATTERNS 七类内（PATTERNS 逐条核对亲验）=protected 基线零重算。

### 1.2 组合断言取证日志（关键行摘录）

取证命令（会话净态口径，EXECUTION-NOTES §6 伪影登记）：
`NO_PROXY='*' env -u PYTHONPATH PATH="/opt/homebrew/bin:$PATH" .venv/bin/python scripts/accept_tenant.py`（/tmp/f1_accept_tenant_r{1,2}.log）

```text
r1: PASS 检查8 退款审计组合：守卫反题 SO-1-001 escalated 恰 3 行零 refund/metered+成功链路 SO-1-002 resolved 恰 4 行
r1: 共 8 项检查，8 项 PASS（期望 8）／验收结论：全部 PASS／EXIT=0
r2: PASS 检查8 退款审计组合：守卫反题 SO-1-001 escalated 恰 3 行零 refund/metered+成功链路 SO-1-002 resolved 恰 4 行
r2: 共 8 项检查，8 项 PASS（期望 8）／验收结论：全部 PASS／EXIT=0
两跑检查行集合 diff=0（计数/集合/退出码一致）
```

修复批验证链：pytest 全量 **966 passed 460.36s**（基线 966 passed 462.89s，零回归）；修复批 gate **31 项 ALL PASS**（GATE_EXIT=0）。会话环境伪影两项（safe-delete shim 删除配额/PATH python3 3.13.12 触发 install.sh fastuuid 假红）已登记并净态排除，详见 EXECUTION-NOTES §6。

## 2. T06 出口取证（2026-11-23，基线环境净态）

| 判据 | 结果 | 证据 |
|---|---|---|
| accept_final ×2 | **6/6 ALL PASS ×2，EXIT=0 ×2**；外层两跑输出归一时间戳行后 **diff=0**；检查⑥（内嵌 pass1/pass2 两次全量一致）×2 PASS=停止条件③未触发 | /tmp/f1_af_t06_run{1,2}.log；外层 diff=/tmp/f1_af_outer_diff.txt（0 行） |
| gate 31 ×2 | **ALL PASS（31 项）×2，EXIT=0 ×2**（含用例 1 pytest 全量=全量回归 ×2 覆盖；用例 30 factory poc+用例 31 final acceptance 均 PASS） | /tmp/f1_gate_t06_run{1,2}.log「gate.sh 汇总 ALL PASS（31 项用例）」 |
| 全家族零回归 | accept_final 检查②（accept 家族 16 脚本 rc=0 ×2+诚实矩阵行级引用核对）×2 PASS=覆盖 | 同上 |
| grep 三条 | ①apps/factory 零 datetime.now/utcnow=0 ②apps/factory 零 apps.service import=0 ③base/ 零 import apps=0 | 本会话 grep -rn \| wc -l 实测 0/0/0 |
| judge.py/judge_lite 零 diff | git diff 3bada39(T05) HEAD -- base/workflow/judge.py apps/service/judge_lite.py=空 | 本会话实测 |
| 端口净态 | 8000/8001 零监听 | lsof 实测 |
| git 净态 | 工作树仅 data/eval/.last_regression_state.json（run_eval 成功写快照机制产物，随 T06 commit，T05 先例） | 本会话实测 |
| 时间盒 | accept_final≈30 分钟/跑 ×2；gate≈41 分钟/跑 ×2（EXECUTION-NOTES §5 预登记 31.6 分钟/调用口径同量级） | 后台任务实测时长 |

## 3. 诚实矩阵人工核对清单（specs S3；机器核对=accept_final 检查②每跑重验：67 个反引号路径引用缺失=0）

本会话对 IMPLEMENTATION_STATUS.md 全文逐行走查（T03 变更单②措辞更正后零漂移核对），重点行结论：

| 抽核点 | 结论 |
|---|---|
| F-01「边界：token 明文存库/无 HTTPS/无 CSRF/固定合成凭据（生产禁用）」 | 明示在场 ✓ |
| F-02「无真模型/无 key 实测（槽位就绪待 key）+路由阈值 #6 ⏸」 | 明示在场 ✓ |
| F-04「#8 kappa 挂起=标注列空不填估计值；黄金集不入仓库（E4）」 | 明示在场 ✓ |
| F-06 成功路径行数描述（M3 补充包 D9/A M3 演进 3→4 行）+变更单②对齐注记 | 与现状一致 ✓ |
| F-09「checklist ④只读形态=D-T03-1 偏差登记」 | 登记在场 ✓（未顺手修=总装只验不修纪律） |
| F-12「零容器交付（Docker 降级=用户 2026-11-21 拍板）/wheelhouse 平台专属」 | 明示在场 ✓ |
| FR-B05/自动退款行「demo 退款=refunds 表记账非真实支付」 | 明示在场 ✓（本批组合断言取证即该记账链路） |
| F-10/F-11/FR-B11–B17 等「未做」行 | 如实标未做，无冒充 ✓ |
| 含糊措辞（如「产研团队」类） | 抽核未见 ✓ |

## 4. 彩排记录指针

彩排=T04 交付 `reports/rehearsal.md`（验收剧本 v0.2 十二幕逐幕走查：每幕=演示动作/机器证据/合成标注/反向指标成对；幕 9.5 影子高潮实演数字与 accept_shadow 钉值对账；幕 2 含 F-1 缺陷登记指针——修复后幕 2 退款演示口径由本 RETURN §1 组合断言覆盖）。约束解除核对（tag sec1-signoff 在场）=T04 幕 9.5 前置已登记。

## 5. 建议区（只登记不修）

- subprocess NameError 潜伏缺陷（accept_tenant.py:197/现 :215 未 import subprocess，仅 terminate 超时分支触达）——登记于 EXECUTION-NOTES §7，后续批次变更单候选。
- 会话环境伪影两项（safe-delete shim/PATH python3 漂移）+净态口径三前缀扩充——登记于 EXECUTION-NOTES §6，供审计取证环境核对（审计指令第 9 行"PYTHONPATH 自检"条款对齐）。

## 6. 停止声明

T06 出口判据全绿（§2 表）。**按 tasks.md T06 停止，交审计**；复审 PASS 后用户签收=tag `demo-exit` 原子同轮。
