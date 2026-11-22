# Specs — A M5 行为规格（WHEN-THEN）

> 审计第一段逐条核验。**Docker 降级口径**（变更单①）：本批零容器交付物；Compose=生产参考登记于部署文档。判定层零触碰。

## S1 部署包 deploy/（FR-A10/F-12 降级形态）

- WHEN `bash deploy/install.sh --target <dir>` 在干净目录执行
  THEN 步骤：python -m venv .venv→`pip install --no-index --find-links wheelhouse/ -r requirements.txt`（离线安装）→`python data/synthetic/seed.py`→生成服务说明（launchd plist/systemd unit 模板，文本渲染）→输出部署摘要；**--dry-run 模式**零写仅打印步骤。
- WHEN 离线依赖
  THEN `scripts/build_wheelhouse.py`（`pip download -r requirements.txt -d wheelhouse/`）两次构建 diff=0（版本锁定于 lock）；OFFLINE.md 记录构建指引+本机执行需网络一次的诚实注记。
- WHEN 出网验证
  THEN 安装后全量 gate 通过=除 check_network 白名单外零出站（部署态断网可用，live 探针同款）；deploy/README.md 边界节：**Docker Compose=生产参考（本批未交付容器）**+轻量私有化定位说明。
- WHEN 部署文档
  THEN deploy/README.md 含：前置/步骤/回滚（删目录）/边界（单机单进程 Demo 口径）/"合成演示数据"标注。

## S2 出厂审计报表（FR-A10 平台增量）

- WHEN `python scripts/export_factory_manifest.py`
  THEN 汇总导出 `reports/factory_manifest_<seed>.json`：{seed 清单（各生成器 manifest 汇总：schema/数量/seed）, 文件 checksum（data/ 关键文件 sha256）, 合成标注核对（逐文件标注在场）, base/__version__, 生成时间戳=注入钟}；**两次运行 diff=0**（时间戳用 FIXED_TS 注入）；导出文件头含"合成演示数据"标注。

## S3 POC 工作台（FR-A11/F-09）

- WHEN POST /factory/api/poc/install-template {template: machining|maintenance}（knowledge:manage）
  THEN 一键装载：pack 注册确认（loader 加载校验）+样本数据装载（复用 seed 对应 section，幂等；**含将 draft 工艺卡发布为 published 以满足开箱检索命中**——审计建议 3 文本澄清）→响应 {installed, checklist_url}；错模板名=422；重复安装=幂等复用（不重复建数据）。
- WHEN GET /factory/api/poc/checklist
  THEN 开箱验收四项**机器判据**逐项跑并返回：①登录（admin 凭据可认证）②widget 可达（GET /factory/api/widget 200+合成标注）③知识问答可跑（search 冒烟命中）④CPQ 可跑（草稿创建冒烟，或接口可达只读校验以避免演示数据污染——以 design §3 为准，A M5 执行=只读形态 form=read_only_reachability 自曝，审计 Minor-2 定性=登记+文本对齐）——全绿=FR-A11"模板安装后 S1/S2 开箱可演示"成立；任一红=如实 failed+原因。
- WHEN POC 页面
  THEN GET /factory/api/poc/view（HTML，string.Template+页首"合成演示数据"）：模板列表/安装按钮说明/checklist 结果渲染。
- WHEN 越权
  THEN 非 knowledge:manage=403+denied 1 行；跨租户 404 逐字节。

## S4 gate 30 与通用

- WHEN scripts/accept_a5.py（EXPECTED_CHECKS=8）
  THEN 检查①–⑧=proposal 清单逐条（install 干跑/whellhouse diff/出厂报表/开箱 checklist/出网白名单/RBAC/文档边界注记/合成标注）；gate.sh run 30（只增不减）+G1 清单 30 行+计数行四处同步（checklist 化）+check_doc_numbers 真值=30。
- WHEN 全量回归
  THEN pytest 全量+gate 30 ×2+run_eval_factory 60/60 ×2+run_eval 60/60+十一验收+grep 三条+judge_lite 零 diff+check_deps 零新增+check_network（含新 deploy 脚本）+端口净态。
- WHEN B 侧
  THEN 零改动零回归；POC 安装器只动 A 侧注册表/数据。
