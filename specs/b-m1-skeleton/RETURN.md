# RETURN — B M1 切片 1（行走骨架）执行报告

> 执行：2026-11-14 ｜ 执行 agent 于同一会话完成 T00–T12（用户直接派发，未走独立会话）
> 出口判据：pytest 18 passed ｜ accept_skeleton.py 11/11 PASS ×连跑两次一致 ｜ gate.sh 全过 ｜ 每任务一 commit

## 1. 逐任务结果

| task | 改动文件 | 验证命令 | 输出摘要 | commit |
|---|---|---|---|---|
| T00 | 建仓全量：流程文件复制（AGENTS.md 两处修改：当前阶段段+命令节追加）、design §2 目录、.gitignore、requirements(.dev/.lock)、LICENSE(MIT, Copyright (c) 2026)、scripts/gate.sh + check_labels.py + check_secrets.py | `git log --oneline`；`.venv/bin/python -c "import fastapi, uvicorn, pytest"`；`./scripts/gate.sh` | 1 条 commit；deps ok；gate exit=0（pytest rc=5 按 T00 规则 PASS 并提示） | 6eaad47 |
| T01 | data/synthetic/seed.py、tests/test_seed.py | `pytest tests/test_seed.py -q`；`python data/synthetic/seed.py` | 3 passed；打印"合成演示数据已生成：2 租户 × 3 商品 × 3 订单"；data/tenants/ 下 2 个 .db | 90134c2 |
| T02 | tests/test_audit.py、base/audit/log.py | `pytest tests/test_audit.py -q` | 先红（ModuleNotFoundError，2 failed）→ 后绿 2 passed | 8318776 |
| T03 | base/gateway/stub.py（judge 懒加载 import） | `python -c "import base.gateway.stub"` | T03 import ok | 1b00d8e |
| T04 | apps/service/packs/retail_aftersales.json（逐字 design §5）、apps/service/judge.py（load_pack+platform 校验） | load_pack 导入断言 platform=='service' | T04 ok | 6812a59 |
| T05a | tests/test_judge.py（9 用例，只提交测试） | `pytest tests/test_judge.py -q` | **红**：`ImportError: cannot import name 'judge'`，collection 中断 | f715ffe |
| T05b | apps/service/judge.py（四级判定实现）、stub 转发验证 | `pytest tests/test_judge.py -q`；stand_in_reply 转发冒烟 | **绿** 9 passed；stub 转发 ok | 668c116 |
| T06a | tests/test_meter.py（4 用例，只提交测试） | `pytest tests/test_meter.py -q` | **红**：4 failed（ModuleNotFoundError 等） | 71cb3ea |
| T06b | base/billing/meter.py、apps/service/recompute.py | `pytest tests/ -q` | **绿** 18 passed（见偏差 1：首提交时 1 failed 已修复 amend） | 07b364f |
| T07 | apps/service/main.py | curl 三连（chat/health/错误路径） | resolved 含 SO-1-001/已发货、mode=rule_stand_in、billable=true、synthetic=true；`{"error":"unknown_tenant"}` 404；`{"error":"empty_text"}` 422；审计 `wc -l` = 3 行/1 请求 | 83c5785 |
| T08 | apps/service/static/widget.html + widget.js | curl /widget + check_labels.py | HTML 源码字面含两标注；check_labels PASS（偏差 2：首版"非模型判定"在 JS 内，已按 design §4 改写进 HTML 后 amend） | 665d630 |
| T09 | apps/service/templates/dashboard.html、main.py render_dashboard | curl 1 退款+1 投诉后 GET /dashboard | `<td>retail_demo_1</td>…resolved=1 escalated=1 billable=2`（含 T07 遗留计数，同源正确）；retail_demo_2 全 0；横幅三标注齐全 | 588fce5 |
| T10 | IMPLEMENTATION_STATUS.md | 逐行对照代码自查 | F-01..F-13 + FR-B01..B17 全覆盖；写操作单列"未做（仅桩话术）"；A 产品全"未做"；三个必标声明行齐全 | 8d51019 |
| T11 | scripts/accept_skeleton.py | 连跑两遍 | 两次均 11/11 PASS、exit 0、检查项集合与计数一致（偏差 3：探针 SO_REUSEADDR 修正） | a07a540 |
| T12 | scripts/gate.sh（纳入 accept_skeleton 第 4 步）、本报告 | `./scripts/gate.sh`；`pytest tests/ -q` | gate exit=0（18 passed + 两扫描 PASS + 11/11 PASS）；git log 含 T00–T12 | （本 commit） |

## 2. T05/T06 红绿证据

**T05 红**（T05a 提交后、judge 未实现时）：
```
E   ImportError: cannot import name 'judge' from 'apps.service.judge'
=========================== short test summary info ============================
ERROR tests/test_judge.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.05s
```
**T05 绿**（T05b）：`9 passed in 0.02s`

**T06 红**（T06a 提交后）：
```
FAILED tests/test_meter.py::test_escalated_and_unresolved_do_not_increment - ...
FAILED tests/test_meter.py::test_recompute_matches_events - ModuleNotFoundErr...
FAILED tests/test_meter.py::test_recompute_detects_mismatch_and_filters_tenant
4 failed in 0.02s
```
**T06 绿**（T06b）：`18 passed in 0.04s`（全量）

## 3. T11 验收脚本完整输出（两次运行）

```
合成演示数据已生成：2 租户 × 3 商品 × 3 订单
PASS 检查1 健康检查 {ok:true}
PASS 检查2 退款 resolved/billable/桩标注/订单号来自库（request_id=req-…）
PASS 检查2b 同 session 两条消息不新建会话
PASS 检查3 投诉 escalated/billable=false
PASS 检查3b 拆封退款：包级 block 拦截/不渲染模板/不计费/judged.intent=null
PASS 检查4 未命中 unresolved + fallback_answer
PASS 检查5 看板标注齐全 + 租户 1 有计数
PASS 检查6 widget 源码字面含 合成演示数据/非模型判定
PASS 检查7 三类判定各 3 行审计（resolved→metered，其余→responded）
PASS 检查8 租户 2 零对话零计量（跨租户不泄漏）
PASS 检查9 重算数 == billable_events 行数（recompute=2 events=2）

共 11 项检查，11 项 PASS（期望 11）
验收结论：全部 PASS
```
两次运行：exit 0/0；检查项集合 diff 为空；recompute=2 与 events=2 两次一致；request_id/session_id/ts 不比较（design §9）。

## 4. 最终全量回归

- `./scripts/gate.sh`：pytest 18 passed → check_labels 2 PASS → check_secrets PASS → accept_skeleton 11/11 PASS，exit 0。
- `.venv/bin/python -m pytest tests/ -q`：`18 passed`。

## 5. 诚实矩阵

`IMPLEMENTATION_STATUS.md`（仓库根）。写操作单列"未做（仅桩话术）"；无鉴权/无真模型/无真办结口径三个必标行齐全；A 产品全"未做"。

## 6. 偏差清单（如实登记）

1. **T06b 首次提交时仍有 1 测试红**：`record_event` 未守护事件类型，escalated 调用也入表。修复为"非 resolution 事件类型直接忽略"（与 design §6"仅 resolved 时由 main.py 调用"双保险一致，未削弱任何断言），`git commit --amend` 重做 T06b 提交。教训：TDD 单任务转绿后应跑全量再 commit，不该只跑单文件。
2. **T08 首版 widget.html 源码缺"非模型判定"字面字符串**（角标由 JS 注入，违反 design §4 静态 grep 要求）。已改写横幅字面包含两标注后 amend。
3. **T11 探针假阳性**：首轮验收后立即重跑报"端口 8000 被占用"——根因是探针 socket 未设 SO_REUSEADDR，被前一轮服务 socket 的 TIME_WAIT 误伤（uvicorn 本身带 REUSEADDR，真实服务可正常 bind）。修正探针与 uvicorn 绑定条件一致，属修正假阳性、非放宽检查（真实占用仍正确报错退出）。
4. **gate.sh 范围解释**：T00 定义三步（pytest+labels+secrets），T12 出口要求"gate.sh 全过（…+accept_skeleton.py）"。按 T12 字面执行，在第 4 步纳入 accept_skeleton.py——是加检查不是减。
5. 执行会话形态偏差：本次执行由用户直接指派本会话完成（未开独立粘贴会话），spec/纪律按交接指令全文照办，commit 粒度与红绿证据不受影响。

## 7. 停止条件核对

① Python 3.15.2 ≥3.10 ✓ 依赖装齐 ✓ ② spec/design 歧义：无（判定顺序/审计行数/种子数据均逐字可循） ③ 未改任何契约/阈值/期望 ④ 验收 FAIL 后修实现即绿，无需改检查 ⑤ 依赖仅 fastapi/uvicorn/pytest ✓

## 8. 修复补充（对应 AUDIT.md 第 1 轮 I-1，2026-11-15）

- **修复内容**：`.gitignore` 由单行空格分隔改为逐行模式（7 条规则全部生效）；`git rm --cached` 移除被跟踪的 23 个运行期产物（data/tenants/*.db、logs/audit.jsonl、__pycache__/*.pyc）。commit 见 `git log --oneline -1`（I-1 修复）。
- **取证**：`git check-ignore -v` 三例全部命中根 .gitignore 规则；`git ls-files | grep -cE "__pycache__|\.pyc$|data/tenants/.*\.db$|logs/audit\.jsonl"` = 0。
- **回归**：`./scripts/gate.sh` exit=0（pytest 18 passed + 两扫描 PASS + accept 11/11 PASS）；验收运行后 `git status --porcelain` 为空——审计 I-1 指出的"每轮回归后工作区必脏"已消除。
- 未改任何测试/门禁/期望值；AUDIT.md 未触碰（复审记录由复审 agent 追加）。
