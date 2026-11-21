# EXECUTION-NOTES — A M5 私有化+POC（执行侧工作记录）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链=specs/a-m5-privatization-poc/ 四件（proposal/specs/design/tasks）+CHANGE-PLAN-A5-PRIV-v1（①-④：F-12 降级口径/第 13 例 poc_installed/gate 30/wheelhouse 豁免）+交接指令-a-m5-privatization-poc.md。
> 本文件=T00 前置核验与影响面 grep 复核的落盘（tasks.md T00 要求；0013 课二"断言影响面显式盘点"）。

## 0. 前置核验（T00，2026-11-22）

| 项 | 结果 |
|---|---|
| 派发基线=SEC1 签收 tag | ✓ `sec1-signoff`（demo git tag 在位；HEAD=1ff365b 镜像同步 commit；judge.py 对 sec1-signoff `git diff` = 0 行） |
| git 干净 | ✓ T00 前工作区零未提交改动 |
| 端口净态 | ✓ lsof :8000/:8001/:8002 零占用 |
| .venv 在位 | ✓ demo/.venv/bin/python（3.15.2） |
| spec 四件+指令对+变更单入 demo | ✓ demo/specs/a-m5-privatization-poc/{proposal,specs,design,tasks}.md + demo/handoffs/{交接,审计}指令-a-m5-privatization-poc.md + demo/docs/process/CHANGE-PLAN-A5-PRIV-v1.md |
| 变更单登记簿镜像 | ✓ demo/docs/process/CHANGE-INDEX.md 以工作区权威源整份覆盖（0006 单向=工作区→demo；工作区行含 SEC1/A5/FINAL/I1-EXT 最新登记） |
| AGENTS 副本阶段段 | ✓ demo/AGENTS.md 在办=A M5 执行中（工作区权威源不动，0006 单向） |
| handoffs README | ✓ demo/handoffs/README.md A M5 行=执行中+两行 stale 重复行移除（A M5"等前置"重复行+SEC1"等前置"重复行[后者 SEC1 EXECUTION-NOTES 已有同款去重先例]；工作区权威源此两行仍为重复态，签收批回写合并时按内容不丢原则处置） |

## 1. 影响面 grep 复核（T00 要求四项）

### 1.1 wheelhouse 文档字面量豁免面（变更单④）

- check_network.py MARKERS=[requests. / httpx. / socket. / urllib.request / http.client]，扫描域=apps/**、base/**、tests/**、scripts/** 的 .py。
- 计划的 `scripts/build_wheelhouse.py` 经 `subprocess` 调 `pip download`——**五个 MARKERS 零命中**（基线 grep `pip download|wheelhouse` 现值=0 命中），**check_network.py 白名单无需登记**（受保护文件零触碰=最小足迹）。
- `pip download` 命令字面量将出现在 `deploy/OFFLINE.md`（.md 非扫描域）与 build_wheelhouse.py 注释（"pip download"非 MARKER）；**变更单④"check_network 白名单登记"落地形态=本节+OFFLINE.md 诚实注记+RETURN 登记**，不改动 check_network.py。
- **网络一次豁免范围登记**：全批唯一需网络操作=build_wheelhouse.py 执行期（pip download）；install.sh 离线安装（--no-index）与全量 gate 零出站。

### 1.2 POC 端点 RBAC 面

- specs S3 授权动作=knowledge:manage；矩阵现值（base/tenants/rbac.py ROLE_MATRIX）：admin ✓ / knowledge_engineer ✓ 持有；approver ✗ / agent ✗ / viewer ✗ / svc（机制白名单）✗——**零矩阵改动**（specs proposal"knowledge:manage 零矩阵改动"兑现）。
- base/tenants/rbac.py 零触碰（base 零变更红线）。

### 1.3 控制面/protected 重算面（T05 时点执行）

- apps/factory/main.py（挂载 routers/poc.py）→ control_plane_manifest.txt 该行哈希重算+新增 apps/factory/poc.py、apps/factory/routers/poc.py 两行登记（tasks T05 授权=变更单③随批）。
- scripts/gate.sh（run 30 行）+docs/process/G1-gate用例清单.md（30 行）→ protected_baseline.txt 两行重算；新增 tests/factory/test_factory_poc.py、tests/factory/test_factory_manifest.py 按 tests/**/*.py 模式登记基线（覆盖校验强制）。更新 commit 信息含任务号/变更单号（E8 规则）。

### 1.4 check_labels 面（deploy 文档+POC HTML）

- **零触碰 check_labels.py**（受保护文件；TARGETS 扩展=CHANGE-PLAN-FINAL-v1 ④ 总装批授权，本批不动）。
- deploy/README.md、deploy/OFFLINE.md 的合成标注校验=tests（T02 起承载）+accept_a5 检查⑧（T05）；POC view HTML 合成标注=A M1 widget 先例（EXECUTION-NOTES D-T01-2：不入 TARGETS，pytest 承载），本批同款登记。

### 1.5 reports/ gitignore 核对（出厂报表落点）

- 现状：reports/learning_curve.{json,md} 为 tracked 交付物；.gitignore 无 reports/ 行。
- 处置：factory_manifest JSON=**生成物**（accept 生成+断言内容），落 `reports/factory_manifest_*.json` 并**入 .gitignore**（proposal"导出物不入 git 或入 git?"裁决=按导出物先例 exports/ 同类处理；learning_curve 两件既有 tracked 交付物零改动）。T02 测试与 accept 每次现生成，FIXED_TS 注入保证 diff=0。

## 2. 基线 grep 取证（T00 现值，T06 终态对拍基线）

| grep | 现值 |
|---|---|
| `datetime.now` in apps/factory/*.py | 0 命中 |
| `apps.service` in apps/factory/*.py | 2 命中（judge_lite.py:5 / routers/knowledge.py:8——**均为 docstring 引用非 import**，SEC1 grep 判据基线既有） |
| base/ `from apps|import apps` | 0 命中 |
| `git diff sec1-signoff -- apps/service/judge.py` | 0 行 |
| `pip download|wheelhouse` in scripts/apps/base | 0 命中 |

## 3. checklist ④ 形态歧义处置实录（停止条件④，T03）

specs.md S3 写"④CPQ 可跑（草稿创建冒烟）"，design §3 写"create_quote 会写库——checklist ④改为'CPQ 草稿接口可达（权限/表存在校验）'非真实创建，避免污染——执行期定，歧义停机问"。

**处置**：T03 到达该点已按指令 AskUserQuestion 停机问计划会话（选项=A 真实创建写库/B 只读校验/C 事务回滚）——**未获回复**。按 0013 课一"超时≠批准"：不视为批准、不追认为默认；**未选择写库方案**（指令明确禁区），按 design §3 明文倾向（"改为'CPQ 草稿接口可达（权限/表存在校验）'非真实创建，避免污染"）执行只读形态，偏差交审计定性（0007 判定式：design 明文倾向∧零写库零污染∧一行可回滚∧本节+RETURN 申报）。checklist ④ detail.form="read_only_reachability" 自曝形态，测试断言固化。

## 4. 偏差登记

| ID | 内容 | 定性 |
|---|---|---|
| D-T03-1 | checklist ④=只读形态（表在场+latest_published 费率卡+approver 持 quote:approve 权限层校验），偏离 specs.md S3"草稿创建冒烟"字面——specs/design 冲突，AskUserQuestion 未获回复后按 design §3 明文倾向执行 | 交审计定性（§3 实录） |
| D-T03-2 | 模板安装语义=装载+**发布 draft 工艺卡**（specs S3"样本数据装载（复用 seed 对应 section）"未提发布；但 FR-A11 判据"安装后 S1/S2 开箱可演示"要求 published 态检索命中——种子口径 draft 检索零命中，不发布则 checklist ③ 必红）。仅发布 draft 行，published/deprecated 不触碰；与"发布走 API"既有路径并存=售前快速通道并行语义 | 交审计定性（FR-A11 判据蕴含） |
| D-T03-3 | checklist ③ 冒烟查询="车削"（种子工艺卡 chunk=工序段分块，块文本仅含工序词；"法兰"仅在标题不在 chunk=零命中）——design §3"预置查询"未指定词面，按 chunk 词面选定 | 实现细节（无口径冲突） |
| D-T03-4 | 环境伪影（SEC1 T11 D9 复演）：本会话 macOS 系统代理在位（scutil --proxy），模型轨 5F+1E 为 loopback 代理伪影；NO_PROXY='*' 净态复跑 39/39+全量 952 passed 全绿，gateway/模型轨代码零 diff | 环境伪影（先例同款） |

T03 过程缺陷自纠（修实现非修检查）：①poc._maintenance_reuse 误引 workorder_seed.ensure_workorder_schema（函数实位=workorder.py）→改表存在性自检；②发布步误嵌新建分支（种子既有 draft 卡时跳过发布→③必红）→独立为常开步骤；③冒烟查询词面修正（D-T03-3）；测试侧两处笔误自纠（_count 绑定参数/查询 URL 编码）——检查面零削弱，红绿证据链完整（红=7 failed 路由缺位/绿=7 passed+全量 952 passed）。

## 5. D-T01-1 wheelhouse 设计演进三轮（T01；0005"表面存在≠语义生效"同族，先探针再落形）

| 轮 | 设计 | 实测 | 根因 |
|---|---|---|---|
| 1 | specs 字面命令 `pip download -r requirements.txt -d wheelhouse/`（75 件，含 jieba/PyYAML 两个 sdist） | 离线安装 FAIL：jieba 构建依赖 `No matching distribution found for setuptools>=40.8.0`（--no-index 下隔离构建环境仅 --find-links 可达） | sdist 在部署机安装须构建使能件 |
| 2 | 追加使能件 setuptools/wheel 入 wheelhouse | jieba 过、PyYAML FAIL：pyproject 硬需 `Cython>=3.0; python_version >= '3.13'`（3.15 命中）→ 部署机装 PyYAML sdist 须 C 编译器 | PyYAML 无当前平台 wheel，py≥3.13 sdist 装载=编译器 fragility |
| 3（定稿） | **sdist 构建期转 wheel**（构建会话内 `pip wheel --no-deps` 后移除 sdist；wheelhouse=纯 wheel 闭包，离线安装零构建零编译器） | 首跑又 FAIL：**两次构建 diff≠0（停止条件② 对账）**——本地构建 wheel zip 成员时间戳取文件 mtime；bdist_wheel 尊重 SOURCE_DATE_EPOCH，钉常量 1700000000 后两跑字节一致（亲测 sha256 全等）→ **diff=0 PASS（75 件）** | 本地构建 wheel 可复现性=zip 时间戳钉值 |

- 网络会话登记（诚实注记）：构建执行 4 轮 pip download/wheel 会话（轮 1/2/3+轮 3 定稿重跑；每轮含 download+转换）；"网络一次"=构建操作本身一次性（离线部署前构建一次），非项目生命周期字面单次。deploy/OFFLINE.md/RETURN 同口径。
- specs 字面命令→实现演进偏差性质：S1 括注"（版本锁定于 lock）"与"两次构建 diff=0"为行为判据（机器判据双绿达成），pip download 命令行形态为示例非判据本体——偏差=实现满足判据的必要演进，逐轮亲测取证于上表；交审计定性。
