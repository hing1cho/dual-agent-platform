# RETURN-fix3 — B-S4 C1 定向收口交付报告（CHANGE-FIX-C1-CLOSE-v1）

> （本文件为收口交付报告；按 C2 常设规则即日生效，全文以「固定演示占位串」指代该演示占位串字面量，不出现该字面量。）
> 日期：2026-11-15 ｜ 授权：CHANGE-FIX-C1-CLOSE-v1（approved，用户授权定向收口，**不计修复轮次**）｜ 仅修 C1 一项（RETURN-fix2.md 叙事脱敏），**禁止任何扩散**。

---

## 一、脱敏处数

- 目标文件：`specs/b-m4-gateway/RETURN-fix2.md`（原未跟踪 → 本次新增跟踪；RETURN.md / RETURN-fix1.md 为已提交证据件，一个字未动，git status 空核验通过）。
- 脱敏策略：**移除叙事字面量**（根治 whack-a-mole），**不动 `allowed` 清单**、不动扫描器/阈值/期望值（E8 未触发）。
- **脱敏处数 = 3**（正文叙述 3 处，全部为对「固定演示占位串」字面量的引用性提及）：
  1. 「`RETURN-fix1.md`（含固定演示占位串字面量）…」
  2. 「仓库级「固定演示占位串」扫描口径…」
  3. 「含「固定演示占位串」字面量的文件…」
- 引用的命令输出：本文件命令输出块（§4.2 等）原本即 `leaks=[]` 状态，无该字面量，故无需额外替换。
- 文件头注记：已加一行「（2026-11-15 定向收口：本文件叙述中的固定演示占位串字面量已按 CHANGE-FIX-C1-CLOSE-v1 C1 脱敏）」。
- 校验：`grep -c` 该字面量于 RETURN-fix2.md = **0**；脱敏后文件已落盘并提交。

## 二、复扫结果（与 accept_gateway 检查 8 完全相同口径）

- 口径复刻：排除集 `.venv/.git/__pycache__/.pytest_tmp/node_modules`；扩展名白名单 `.py/.json/.jsonl/.db/.txt/.md/.sql/.sh/.html/.js/.cfg/.ini`；`allowed` = `{scripts/accept_gateway.py, tests/test_gateway.py, docs/adr/ADR-006-模型网关.md, specs/b-m4-gateway/tasks.md, specs/b-m4-gateway/design.md, specs/b-m4-gateway/RETURN.md, specs/b-m4-gateway/RETURN-fix1.md}`（**未改**）。
- 交付树（真实仓库，含全部报告与未跟踪文件）全仓扫描：
  - 命中文件数：**6**（RETURN.md、tasks.md、RETURN-fix1.md、design.md、test_gateway.py、accept_gateway.py），**全部 ∈ allowed**。
  - RETURN-fix2.md 已不在命中列表（已脱敏）。
  - **leaks = [] → PASS**。

## 三、accept_gateway ×2

两轮均输出：
```
PASS 检查1~检查7 ...
PASS 检查8 key 纪律：api_key_ref 存环境变量名；全库/全日志无 key 值（refs={'MODEL_API_KEY'} leaks=[]）
共 8 项检查，8 项 PASS（期望 8）
验收结论：全部 PASS      （退出码 0）
```
- 结论：**8/8 ×2**。

## 四、gate.sh ×2（硬出口）

两轮均输出（关键行）：
```
PASS 1 pytest 全量绿
PASS 2 pytest 无skip
PASS 3 合成标注覆盖
PASS 4 无key落盘
PASS 5 黄金集deny
PASS 6 包混装校验
PASS 7 验收脚本全绿
PASS 8 依赖锁定
PASS 9 无网络出站
PASS 10 控制面哈希
PASS 11 CI同脚本
PASS 12 检查防削弱
PASS 13 消费者契约
PASS 14 eval回归
PASS 15 越权套件
PASS 16 observability acceptance
PASS 17 gateway acceptance（检查8 leaks=[]）
===== gate.sh 汇总 =====
ALL PASS（17 项用例）      （退出码 0）
```
- 结论：**17/17 ALL PASS ×2**（硬出口达成，exit 0）。

## 五、pytest 全量 ×1

- `154 passed in 51.13s`（退出码 0）—— 全绿。

## 六、取证口径说明（0007 副本纪律）

- 本环境（真实仓库树）sqlite 子进程写**逐轮实测可用**（建临时库 + 提交成功）；故复扫与全部验收均在**真实仓库树单源取证**。
- 0007 副本降级**未触发**，不存在「副本 / 交付树双源」差异；全量取证均为**脱敏后交付树终态**（RETURN-fix2.md 已落盘并提交后复扫确认），符合「副本须在全部产出物落盘后重建」精神（此处即真实树终态）。
- 对照前两轮（fix2 复审）曾因副本未含本轮报告导致漏检——本轮直接以真实仓库树（含全部未跟踪文件 / 报告）为终态取证，根除该偏差。

## 七、commit hash

- **`08eb892`**（FIX3-C1: RETURN-fix2 叙事脱敏（CHANGE-FIX-C1-CLOSE-v1 定向收口））
- 完整 hash：`08eb89231f280f826838f7f8c6af4c56c60c56a8`
- 变更：`1 file changed, 147 insertions(+)`（仅新增跟踪 RETURN-fix2.md；预提交钩子 `check_secrets` / `golden_deny` 均 PASS）。
- 未纳入提交：运行时 `*.db-journal` 垃圾、b-m3 未跟踪 `AUDIT.md`/`SIGNOFF.md`（均保持未跟踪，符合不扩散）。

## 八、偏差清单

- **无**。收口严格限定 C1 一项（RETURN-fix2.md 叙事脱敏 + 文件头注记），未改 `allowed` 清单、未改扫描器 / 阈值 / 期望值、未触碰 RETURN.md / RETURN-fix1.md / 其他任何文件、未引入新依赖或顺手改动；检查逻辑 / 阈值 / 期望值零削弱（E8 未触发）；证据链可复算、口径诚实。C1 同源三次复发根因（每轮新增含字面量报告未入 `allowed`）已通过「移除叙事字面量」彻底根治，不再依赖 `allowed` 补列（避免第 4 次打地鼠）。
