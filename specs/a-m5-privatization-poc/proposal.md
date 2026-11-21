# Proposal — A M5 批次：私有化+POC（A-S8，引用底座 F-12/F-09；Docker 降级举证口径）

> 日期：2026-11-21 ｜ 状态：**待批准（决策点见下）**；派发前置=SEC1 签收 ✓ 后（demo 排他）+本 spec 用户批准+CHANGE-PLAN-A5-PRIV-v1 批准
> 授权链：路线图 A-S8 行（FR-A10/11+F-12/09）+PRD-A FR-A10/FR-A11 行+PRD-A §6（私有化租户数据不出厂）+OQ-A3（轻量私有化=卖点）+**用户 2026-11-21 Docker 口径拍板=降级举证**（本机无 Docker→非容器安装脚本形态；Compose=生产参考登记）+ADR-007（string.Template 先例）+F-13 loader 既有（模板安装零 base 变更）+铁律 1/8（出厂报表合成标注）+0009（依赖安置三分）。

## 为什么是这一批

A 侧 M5 出口批：**FR-A10 私有化部署包**（引用 F-12，平台增量=图纸/工艺数据出厂审计报表）+**FR-A11 售前 POC 工作台**（引用 F-09，平台增量=机加工行业模板与样本包，模板安装后 S1/S2 开箱可演示）。**口径变更（用户拍板）**：本机无 Docker→F-12"Compose 断网整包"验收降级为**非容器安装脚本+离线依赖清单+出网白名单+出厂审计报表**四件举证；Docker Compose=生产参考登记（变更单①）——降级形态反而贴合"轻量私有化/中小企业友好"卖点（OQ-A3）。

## 关键事实（研究结论）

1. **零 base 变更可行**：F-09/F-12 的交付物本质是**脚本+文档+包**（部署脚本/出厂报表生成器/POC 安装器），非 base 代码路径——F-13 loader 既有（pack 注册表读取）、check_network 白名单既有（出网=零出站验证）、base/security.mask 既有——全消费面，base/__version__ 维持（SEC1 将用 v1.4，本批零底座变更）。
2. **POC 工作台=F-13 的售前消费**：模板安装器=machining/maintenance pack+样本数据一键装载（pack 注册表+seed 复用）→"安装后 S1/S2 开箱可演示"=登录→widget→知识问答/CPQ 可跑（机器判据）。
3. **离线依赖清单**：requirements.lock.txt 已是权威（check_deps 对账）；离线安装=wheelhouse 构建脚本（`pip download -r requirements.txt -d wheelhouse/`，**执行期需网络一次**，诚实登记）+离线安装验证（`pip install --no-index --find-links wheelhouse`）。
4. **出网白名单**：check_network 既有 17 文件白名单——部署态验证=安装后全量 gate 在离线模拟下通过（断网验证=除显式白名单外零出站，live 探针同款）。
5. **出厂审计报表**（FR-A10 平台增量）：数据出厂清单=种子 manifest（schema/数量/seed）+合成标注核对+checksum——生成器已有 manifest 基建，报表=汇总导出。

## 范围内

1. **deploy/ 部署包**（仓库新目录）：`install.sh`（venv 创建→离线 wheelhouse 安装→seed→launchd/systemd 服务说明生成）+`deploy/OFFLINE.md`（离线依赖清单+wheelhouse 构建指引）+`deploy/README.md`（私有化部署手册：步骤/回滚/边界=非容器形态+Compose 生产参考注记）。
2. **出厂审计报表** `scripts/export_factory_manifest.py`：数据出厂清单导出（seed manifest 汇总+合成标注核对+文件 checksum）→`reports/factory_manifest_<ts>.json`（导出物合成标注，铁律 1）。
3. **POC 工作台** `apps/factory/poc.py`+`routers/poc.py`（knowledge:manage）：POST /factory/api/poc/install-template（machining|maintenance 一键装载=pack 注册+种子装载）+GET /factory/api/poc/checklist（开箱验收清单：登录/widget/知识问答/CPQ 四项机器判据逐项跑）+HTML 页（string.Template，合成标注）。
4. **gate 29→30**：`scripts/accept_a5.py`（EXPECTED_CHECKS=8）：①install.sh 干跑（临时目录 venv+离线安装）②wheelhouse 构建可复现 ③出厂报表 diff=0+checksum ④模板安装→开箱 checklist 全绿 ⑤出网白名单（离线模拟零出站）⑥POC RBAC ⑦部署包文档边界在场（Compose=生产参考注记）⑧合成标注。
5. **阈值**：无新增行（部署/POC=机制验收非阈值）。

## 范围外（禁止顺手做）

- Docker/Compose 任何形态（生产参考登记，本批零容器交付物）
- 真实 license/激活机制、多机部署、K8s（生产设计）
- POC 工作台 UI 美化（功能页即可）、B 侧 POC（B-S5 售前同构=后续）
- CI 真跑（SEC1 已登记推送后核对）
- 真实租户数据/协议签署（叙事边界，不演）

## 决策点（随 spec 一并拍板）

1. **F-12 验收口径降级**（变更单①：非容器四件举证替代 Compose 断网整包；Compose=生产参考）——用户已拍板，落单确认。
2. **零 base 变更+零新依赖**——确认。
3. **变更单批准**（gate 29→30+出厂报表导出物清单）。

## 断言影响面盘点（执行 T00 复核）

- **新增 deploy/ 目录+install.sh** → check_network（脚本无出站字面量；wheelhouse 构建指引文档含 pip download 命令=**文档字面量豁免登记**，0008 课二）+check_secrets+manifest 登记。
- **新增 apps/factory/{poc}.py+routers/poc.py** → main 挂载+manifest+protected+RBAC（knowledge:manage 零矩阵改动）。
- **gate 30** → protected/G1 清单 30 行/check_doc_numbers 真值=30/计数行四处同步（CONSTRAINTS/G1/README/AGENTS——checklist 化）。
- **出厂报表** → reports/ gitignore 核对（导出物不入 git 或入 git? 报表=验收产物，入 reports/ 按先例 gitignore；accept 生成+断言内容）。
- **B 侧零改动**；judge_lite/pack 零 diff 延续。

## 出口判据

1. accept_a5 8/8 ×2；gate 30 ALL PASS ×2；全量 pytest+run_eval_factory 60/60 ×2+run_eval 60/60+十一验收——全家族零回归。
2. install.sh 在临时目录真实走通（venv+离线安装+seed+服务说明）+wheelhouse 两次构建 diff=0。
3. 模板安装→开箱 checklist 四项机器判据全绿（S1/S2 开箱可演示=FR-A11 验收）。
4. 出厂报表内容核对（schema/数量/seed/checksum+合成标注）。
5. 每任务一 commit+RETURN（含 Docker 降级口径偏差登记）+停止交审计。
