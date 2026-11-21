# Design — A M5 技术设计

> 依赖白名单：**零新增第三方依赖**（venv/pip/stdlib+既有栈）；零模型调用；base 零变更（__version__ 维持 SEC1 后值）；judge.py 零 diff 延续。
> Docker 降级口径（变更单①）：零容器交付物；install.sh 非容器形态；Compose=生产参考（deploy/README 边界节）。

## 1. deploy/ 部署包

- `deploy/install.sh`（bash，stdlib 语义）：参数 --target <dir>（默认 ./factoryagent-demo）/--dry-run；步骤函数化逐条 echo；错误即退（set -euo pipefail）；**不写死绝对路径**（REPO_ROOT 自推导）；launchd/systemd 模板=heredoc 文本渲染（uvicorn apps.service.main:app --port 8000）。
- `scripts/build_wheelhouse.py`：调 pip download（subprocess，--dest wheelhouse/）；两次 diff=0 断言（文件名集合+sha256）——**执行期需网络一次**（诚实注记进 OFFLINE.md 与 RETURN）；wheelhouse/ 进 .gitignore（大目录不入库，构建脚本入）。
- `deploy/OFFLINE.md`：离线安装指引（构建→拷贝→离线安装三步）+lock 权威声明+网络需求一次性注记。
- `deploy/README.md`：部署手册+回滚+**边界节（Docker Compose=生产参考；轻量私有化=非容器单机形态；OQ-A3 卖点注记）**。

## 2. 出厂报表 scripts/export_factory_manifest.py

- 输入=data/ 下各 manifest（qa_eval/parse_samples/cpq/workorder/cwru external）+关键文件清单；输出 JSON（FIXED_TS 注入时间戳，两次 diff=0）；checksum=sha256 逐文件；合成标注核对=逐 manifest synthetic:true 断言；导出物首行标注。accept 检查③=生成+字段核对+diff=0。

## 3. POC 工作台

- `apps/factory/poc.py`：`install_template(conn, template, now)`——template ∈ {machining, maintenance}（machining=A M1 pack+既有种子；maintenance=A M4-2 pack+工单种子）；幂等=检查注册表/数据存在则跳过；`run_checklist(conn, tenant_id, now)`——四项机器判据（登录用 service 函数直调不落审计？**用 API 级自测**：checklist 内部调 TestClient 风格函数或直接调路由函数——Demo 尺度=直接调函数返回 bool+detail）。
- `routers/poc.py`：三端点（install-template/checklist/view）；require_auth("knowledge:manage")；HTML=string.Template（cpq_views 先例）；audit：install 成功 1 行 step=poc_installed（detail={template}）——新 step 需契约登记？**复用 cpq_event？不**——poc_installed 为独立旁路操作行，session_id=null 同 retested 先例——**变更单②登记第 13 例 poc_installed**。
- checklist 判据细节：登录=base.tenants.auth.login_user 直调；widget=读路由函数返回；知识问答=search_factory 冒烟（预置查询）；CPQ=create_quote 冒烟（种子询盘）→**零持久化副作用**（冒烟用只读/回滚? create_quote 会写库——checklist ④改为"CPQ 草稿接口可达（权限/表存在校验）"非真实创建，避免污染——执行期定，歧义停机问）。

## 4. gate 30

- accept_a5.py（EXPECTED_CHECKS=8，_accept_lib 复用）；install.sh 干跑=临时目录（mktemp）执行+清理；出网白名单=离线模拟（check_network 全量+gate 内嵌）；计数行四处同步 checklist 化（CONSTRAINTS/G1/README/AGENTS）。

## 5. 任务序列

- T00 同步+前置（SEC1 签收 tag/影响面复核）→ T01 部署包+wheelhouse（验证步骤非 TDD：干跑亲测）→ T02 出厂报表（TDD）→ T03 POC 工作台 API（TDD）→ T04 checklist+HTML（TDD）→ T05 gate 30+计数同步 → T06 终态回归×2+RETURN+停止交审计。
- 派发参数：零模型调用；端口 8000；零新依赖；wheelhouse 构建需网络一次（执行期诚实登记）；前置=SEC1 签收 tag+本 spec 批准+变更单①②已批。
