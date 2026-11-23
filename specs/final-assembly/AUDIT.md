# AUDIT — 总装批次审计报告（审计指令-final-assembly.md）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 审计执行：2026-11-24 02:56–04:55（只读审计；唯一写入=本文件）。
> 取证环境：无沙箱自检 ✓（会话 PYTHONPATH 注入 shim 已剥离：`env -u PYTHONPATH`）；串行独占 ✓（accept_final ×2 → gate → pytest/runner/verify/家族抽查 → 反向红，全程单链）；净态三前缀 ✓（`NO_PROXY='*' env -u PYTHONPATH PATH="/opt/homebrew/bin:$PATH"`，对齐 EXECUTION-NOTES §6 净态口径）。
> 取证基线：HEAD=0e92ea3（T06），f1-fix1=32a1576 在 HEAD^；git 工作树审计前干净 ✓。
> 日志留档：/tmp/audit_final_assembly/（外层 accept1/2、gate_audit1、pytest_audit、run_eval{,_factory}_r{1,2}、verify_traces_audit、accept_tenant_r{1,2}、accept_skeleton_audit、reverse_red_{removed,restored}）+/tmp/accept_final/（accept_final 内层 gate_pass/家族/runner/verify/seed 留档，审计轮覆写=脚本固定路径设计，执行侧 T04/T06 证据行已摘录入 rehearsal/RETURN 不失真）。

## ① S1–S6 逐条核验

### S1 一条命令全量验收 —— PASS

| 判据 | 结果 | 证据 |
|---|---|---|
| accept_final ×2 | **6/6 ALL PASS ×2，EXIT=0 ×2**（run1 02:58:37–03:29:06≈30.5 分钟；run2 03:29:06–03:59:02≈30 分钟） | /tmp/audit_final_assembly/accept{1,2}.log「共 6 项检查，6 项 PASS（期望 6）」 |
| 外层两次 diff=0 | 头行时间戳+`pass1 用时` 两处易变行归一后 **diff=0**（/tmp/audit_final_assembly/outer_diff_norm.txt 0 行；原始 diff 仅该两行=时间伪影） | 同上 |
| 6 检查体逐项 | ①gate 全项 rc=0 ×2（内层防递归排除 31）②accept 家族 16 脚本 rc=0 ×2+诚实矩阵行级引用核对（67 引用缺失=0）×2 ③run_eval 60→66/66+run_eval_factory 60/60 各连跑 ×2 归一逐行一致 ④verify_traces OK 紧邻 runner ×2 ⑤seed 租户库 sha256 diff=0 ×2 ⑥两次全量捕获 diff=0 ×2 | accept{1,2}.log PASS 检查1–6 行+/tmp/accept_final/ 内层留档 |
| AGENTS 命令节「一条命令验收」兑现 | 两份 AGENTS（工作区+demo）命令节均含 accept_final 命令行+T04 兑现登记注记 | AGENTS.md:55 + ⟦2026-11-22 总装 T04 兑现登记⟧ |

### S2 合成标注全覆盖扫描 —— PASS

- check_labels 清单=14 目标（TARGETS 2+NEW_TARGETS 7+MD_TARGETS 5），与 specs S2 清单 9 项（2 既有+7 新增）逐一落位（EXECUTION-NOTES §2 落位表核对一致）；审计实测 rc=0 全 14 目标 PASS。
- **反向红亲测（审计侧）**：`apps/factory/roi.py` 剥全部 3 处「合成演示数据」→ rc=1，`FAIL check_labels apps/factory/roi.py 缺少标注: ['合成演示数据']` 精确定位 → `git checkout` 还原 → rc=0 全 14 目标 PASS。剥 1 处不红=子串在场断言语义（design §2 明文），与执行侧 T02b 实录口径一致。
- 既有双短语口径零放宽：TARGETS/MD_TARGETS=REQUIRED 双短语、NEW_TARGETS=NEW_REQUIRED 单短语（design §2 断言裁定），零既有断言删除。
- MD_TARGETS 含 reports/rehearsal.md（T02b 前置登记兑现）。

### S3 诚实矩阵核对 —— PASS（零漂移）

- 机器核对：accept_final 检查②（内嵌 matrix_missing_refs）×2 PASS=IMPLEMENTATION_STATUS 反引号路径引用 67 个缺失=0；check_doc_numbers PASS（gate 用例 25 审计轮亦 PASS）。
- 人工清单抽核 ≥10 行（审计实测现值）：F-01「4 租户/11 用户/2 服务账号+pen 17 例全绿」（pen 17=pytest 收集实测：`17 passed in 19.81s`，gate 用例 15）✓；F-04「G2 66 条+SIMLIB total=144」（run_eval 66/66 实测+SIMLIB_MANIFEST.json total=144 实测）✓；F-06 审计行数按链路分支（verify_traces audit 240 行/trace 60 行对账 OK 实测）✓；FR-B07 66 条 ✓；FR-B10 n_total=144 ✓；FR-A01「knowledge_engineer 6+approver 3」（rbac.py 演进结构在+accept 矩阵穷举 PASS）✓；AUD-07「include_router 现 8」（main.py 实数 8）✓；F-09 checklist ④只读形态=D-T03-1 偏差登记在场 ✓；F-02「无真模型/无 key 实测+#6 ⏸」边界行 ✓；F-12「零容器交付（Docker 降级）」边界行 ✓；FR-B05「demo 退款=refunds 表记账非真实支付」 ✓。
- T03 更正 10 行=纯措辞对齐现状（变更单②边界）：10 项更正全部为文档数字/措辞与代码实况对齐（4/11、17、66、144、6+3、8 等），审计抽核数字与现值吻合，**未发现口径级不一致（停止条件②未触发）**；更正后零漂移亲测（机器三证+本轮抽核）。

### S4 验收剧本彩排+约束解除 —— PASS

- rehearsal.md 12 幕（1/2/3/4/5/6/7/8/9/9.5/9.6/10）逐幕在场，每幕四要素（演示动作/机器证据/合成标注/反向指标成对）齐备；幕 3=未做功能按诚实矩阵+桩话术纪律走通（FR-B11/12/13「未做」三行 grep 在场实测）；幕 10 TCO=文档级演示如实登记不冒充已实现。
- SEC1 解除核对：tag `sec1-signoff` + `a-m5-signoff` 双在场（git tag 实测）=退款/影子切正式两幕解锁登记在场（幕 2/幕 9.5 前置核对）。
- 影子实演数字钉值对账：accept_shadow 检查3 库重算 [144,142,2][75,142,52.8][1,136,0.7] ≡ 期望钉值逐值相等（52.8%/0.7%/hold）×2 PASS；rehearsal 幕 9.5 数字与钉值一致。
- 竞品刷新带源：竞品对标 §3.1 末行（2026-11-22 T04 保鲜刷新，Oracle Quote Advisor Agent/Infor CPQ 2026.10/Salesforce Agentforce 三家带源）+§四 6 条来源链接，【厂商自报】标注全覆盖（铁律 8 ✓）。

### S5 gate 31 与计数同步 —— PASS

- gate.sh 独立审计轮：**ALL PASS（31 项用例），EXIT=0**（40.8 分钟，含内嵌 accept_final 全量）。
- 计数结构：30 顶层 `run` 行+1 条内联（`run 31` 防递归条件壳，ACCEPT_FINAL_INNER 排除）=31；G1 清单 31 行；头部/汇总行 31 项。
- 计数行四处同步实测：demo CONSTRAINTS.md（31 项）✓、G1 清单演化段 ✓、README「gate 31 项」 ✓、AGENTS「统一门禁（31 项）+G1 行」 ✓；check_doc_numbers 真值=31 PASS（含白名单 7 文档对账一致）。

### S6 通用 —— PASS

| 判据 | 结果 |
|---|---|
| grep 三条 | ①apps/factory 零 datetime.now/utcnow=0 ②apps/factory 零 apps.service import=0 ③base/ 零 import apps=0（实测 0/0/0） |
| pytest 全量+无 skip | 966 passed 428.20s（审计独立轮+gate 用例 1 双证）零 skip |
| 全家族零回归 | accept 家族 16×2 rc=0（检查②）+抽查 accept_tenant **8/8 ×2**（PASS 行集合 diff=0，F-1 组合断言在场）+accept_skeleton 11/11 |
| runner ×2 一致 | run_eval 66/66 ×2、run_eval_factory 60/60 ×2，归一（req-ID/时长）后 diff=0 |
| verify_traces | OK（紧邻最后 runner：audit 240 行/trace 60 行/request_id 60 个，投影逐元素相等） |
| judge.py/judge_lite 零 diff | `git diff 3bada39(T05) HEAD -- base/workflow/judge.py apps/service/judge_lite.py`=空 |
| 零新依赖 | check_deps PASS（pip freeze == requirements.lock.txt 79 项一致+白名单）；wheelhouse 零触碰 |
| check_* 家族 | labels/secrets/黄金集 deny/包混装/依赖锁定/无出站/控制面哈希/CI 同脚本/防削弱基线/doc_numbers 全 PASS（gate 用例 2–12/25） |
| B 侧/apps/base 零改动 | `git diff --name-only 18c20cf(a-m5-signoff)..HEAD -- apps/ base/`=0；批次 diff 面全在授权范围（scripts/tests/specs/docs） |
| 端口净态 | 8000/8001/8002 零监听（取证全链结束后实测 0） |
| git 净态 | 审计后工作树仅 `data/eval/.last_regression_state.json` modified（run_eval 成功写快照机制产物，T05/T06 先例） |
| 铁律 1–9 | 1 合成标注=E2 全覆盖（S2）；2 无 key 落盘=gate 用例 4 PASS；3 黄金集 deny=用例 5；4 口径唯一来源=矩阵只引用；5 包混装=用例 6；6 检查未削弱=protected 基线 123 行（用例 12）+反向红；7 审批分离=accept_closure 检查 4+accept_a4_cpq/accept_a4_2 签发红线 PASS；8 不编造+【厂商自报】=竞品 §3.1/§四全覆盖；9 非模型判定标注=widget/dashboard/评测面全覆盖 |

## ② Critical

**0 条。**（无 S FAIL/无假绿灯/彩排 12 幕齐/约束解除核对在场/检查零削弱。）

## ③ Important

**0 条。**（F-1 已由独立修复批 f1-fix1 闭环：审计侧 accept_tenant ×2 8/8 全 PASS 亲测复核；修复面仅 accept_tenant.py 检查8+两文档，apps/base 零触碰，EXPECTED_CHECKS=8 不变，与 RETURN §1 断言账逐条一致。）

## ④ Minor（一行登记，不阻塞）

1. **rehearsal.md 幕 1 证据路径笔误**：写 `docs/research/方向确认书.md`，实际文件在 `docs/product/方向确认书.md`（demo 内实测）；文件在场、三张牌数字（53.4/35.4/18.0）实测命中，纯引用路径措辞漂移——签收批随变更单②同性质一行更正。
2. **T02 缺独立 T02a 红测 commit**：tasks T02 出口定义「commit T02a/b」，批次内仅 T02b（8cf7803，tests/test_labels_coverage.py 106 行与 check_labels 扩展同 commit）；TDD 反向红证据在场（pytest 4 判据+CLI 实录 EXECUTION-NOTES §2），零检查削弱，属红绿双 commit 纪律执行偏差（T01 有 T01a/T01b 先例）。
3. **proposal 断言影响面「accept_final 新脚本 manifest/protected」未逐字落地**：scripts/accept_final.py 本体既不在 control_plane_manifest.txt（覆盖 apps/base 控制面）也不在 protected_baseline.txt（PATTERNS 七类不含 accept_*.py）；调用入口 gate.sh+tests/test_accept_final.py 已受保护，削弱面有限——下批变更单裁决是否扩 PATTERNS。
4. **S4 竞品刷新「变更记录入复利笔记或变更单②」未按字面落位**：刷新记录在竞品对标文件头注记+T04 commit+rehearsal 幕 5（等价可追溯），未入复利笔记/变更单②；本批复利笔记 14 不变（教训候选按签收批落盘安排）。

## ⑤ 建议区（只登记不修）

- 执行侧已登记项维持：accept_tenant.py 潜伏 subprocess NameError（:215，仅 terminate 超时分支触达，下批补 `import subprocess` 一行候选）；cost_report.py/shadow_report.py 入 check_labels TARGETS 候选；TCO 计算器独立实现=产品化候选。
- check_labels 剥 1 处不红为子串在场断言的设计语义——若需「逐标注点」级反作弊，下批可评估计数断言（非本批口径）。
- audit 外层 diff 判读提示：accept_final 外层输出含头行时间戳与 `pass1 用时 Ns` 两处固有易变行（内层 normalize 规则不作用于外层 print），后续复审比对时归一这两行即可。

## ⑥ 两态结论

**PASS**（Critical=0 且 Important=0；Minor 4 条一行登记，不阻塞）。

- S1–S6 全部核验通过，出口判据（proposal 出口 1–3）实测达标；T06 停止条件①–④均未触发。
- 复审前置就绪：按 tasks T06/CHANGE-PLAN-FINAL-v1 ③，复审 PASS+用户签收=tag `demo-exit` 原子同轮。
- 审计到此停止（审计指令「写完即停止」）。
