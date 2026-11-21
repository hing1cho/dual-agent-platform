# CHANGE-PLAN-A5-PRIV-v1 — A M5 随批：F-12 验收口径降级（Docker→非容器举证）+gate 30+契约第 13 例

> 状态：**待批准（决策点 1 用户已拍板"降级举证"，本单落单确认；②③随 spec 一并拍板）**｜ 日期：2026-11-21 ｜ 提案：计划会话（A M5 起草）
> 授权依据：用户 2026-11-21 Docker 口径拍板（本机无 Docker→降级举证；Compose=生产参考）+底座 §3（F-12 验收口径唯一来源=共享底座规格，降级=口径变更须变更单）+契约 §6（新增 step 须登记）+gate 扩展先例。

## 变更内容

1. **① F-12 验收口径降级（共享底座规格 F-12 行的 A 侧 Demo 口径修订）**："Compose 断网整包"→**"非容器安装脚本（venv+离线 wheelhouse+seed+服务说明）+离线依赖清单+出网白名单+出厂审计报表"四件举证**；Docker Compose=生产参考登记（deploy/README 边界节+诚实矩阵）。B 侧 F-12 消费（B M5 若做）沿用同口径或升级，不受限。
2. **② 契约 §6 第 13 例**：`poc_installed` → `{"template", "tenant_id"}`（A M5 新增，specs.md S3/design §3 逐字升格：POC 模板安装旁路操作行，每安装恰 1 行，session_id=null 同 retested/cpq_event 先例、不入 chat 不变式、不写 trace）。
3. **③ gate 29→30**：scripts/accept_a5.py 入列（EXPECTED_CHECKS=8）+G1 清单 30 行+计数行四处同步+check_doc_numbers 真值=30。
4. **④ wheelhouse 网络豁免登记**：build_wheelhouse.py 执行期需网络一次（pip download）——check_network 白名单登记（文档指引命令=文档字面量豁免，0008 课二）；wheelhouse/ 目录 .gitignore。

## 语义与影响

- 降级形态=轻量私有化卖点的一致延伸（OQ-A3：中小企业非容器部署友好）；诚实矩阵新增边界"Docker Compose=生产参考"。
- base 零变更；judge.py 零 diff 延续；B 侧零改动。

## 回归义务

gate 30 ×2+全量 pytest+run_eval（B）60/60+run_eval_factory 60/60——随 T01–T06 留证。

## stop_conditions

①install.sh 干跑失败修后仍红 → 停机；②wheelhouse 构建两次 diff≠0 → 停机对账；③checklist ④（CPQ 冒烟）形态歧义未决 → 停机问计划会话；④计数行漏改 check_doc_numbers FAIL 修后仍红 → 停机。
