# IMPLEMENTATION_STATUS.md — 诚实矩阵（切片 2：B M1 租户隔离 F-01）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

> 更新：2026-11-15 ｜ 本矩阵逐行对照代码实况，桩行可指出对应 stub 文件。**不得把「判定为 resolved」读成「退款已执行」。**

## 共享底座 F-01..F-13

| 模块 | 状态 | 一句实况 | 真实化于 |
|---|---|---|---|
| F-01 多租户内核 | **已实现（Demo 薄层）** | 身份库 `data/tenants/platform.db`（2 租户/6 用户/2 服务账号，`data/synthetic/seed.py`）+ 登录登出（`base/tenants/auth.py`，pbkdf2）+ Bearer 鉴权中间件与统一错误包络（`apps/service/main.py` `require_auth`）+ RBAC 矩阵（`base/tenants/rbac.py`）+ 数据层强制租户作用域与穿越防护（`base/tenants/db.py`）+ 席位薄层（并发 token 上限）+ service account 动作白名单 + denied 审计（`base/audit/log.py`）；跨租户渗透套件 `tests/pen_test_tenant.py` 15 例全绿。**边界：token 明文存库（生产必须哈希）/无 HTTPS/无 CSRF/密码与 secret 为固定合成演示值（生产禁用，生产换 Keycloak/OIDC）/审批分离未做（F-07 属 M3）** | 生产加固与产品化（Keycloak/OIDC、HTTPS/CSRF、token 哈希）留生产设计；多 Agent 编排=FR-A18/F-07（M4） |
| F-02 模型网关 | **桩** | 规则替身 `base/gateway/stub.py`（stand_in_reply 转发 judge），`mode:"rule_stand_in"`；零网络出站 | B-S4/M1（待 key） |
| F-03 知识管道 | 未做 | `base/knowledge/__init__.py` 占位；无解析/检索/引用 | A-S2/B M2 |
| F-04 评测 Harness | 未做 | `base/eval/__init__.py` 占位（spike-m0 为封存证据，非产品代码）；pytest+accept 脚本是最小手工回归，非 F-04 | B M2-M3 |
| F-05 安全三节 | 未做 | `base/security/__init__.py` 占位；无 PII 脱敏/注入防护/数字核验 | B M2 |
| F-06 可观测审计 | **桩** | jsonl 审计 `base/audit/log.py`（append-only，成功每请求 3 行；切片 2 起 401/403/跨租户拒绝各 +1 行 `denied`，契约 §6 C02）；**无 Langfuse/无哈希链/无告警** | B-S3/M1 |
| F-07 工作流引擎 | 未做 | `base/workflow/__init__.py` 占位；无状态机/审批节点 | A-S4/B M3 |
| F-08 计费内核 | **桩** | `base/billing/meter.py` 仅 resolved 计数入 billable_events；**无席位/无阶梯/无重开回滚/不收费** | B M4（回滚 M3） |
| F-09 POC 工作台 | 未做 | `base/poc/__init__.py` 占位 | B M2 |
| F-10 模板市场 | 未做 | `base/packs/__init__.py` 占位 | P1 |
| F-11 培训包生成 | 未做 | 未开工 | P1 |
| F-12 私有化打包 | 未做 | `base/deploy/__init__.py` 占位；无 Docker Compose | A M5 |
| F-13 场景包与扩展点 | **桩** | 单一场景包 JSON `apps/service/packs/retail_aftersales.json` + `load_pack` platform 校验（E6 预演）；**无通用加载器/无 F-13 验收题** | B-S7/M2 |

## 平台 B：FR-B01..B17

| 功能 | 状态 | 一句实况 | 真实化于 |
|---|---|---|---|
| FR-B01 多渠道接入 | **已实现（Demo 单渠道，widget 鉴权化）** | 原生 JS Web widget（`apps/service/static/widget.html/js`）：登录表单+token 内存保持+全 fetch 带 Bearer+401/403 显示包络 message；**仅单渠道，无公众号/平台 API** | 其余渠道=后续切片 |
| FR-B02 租户知识接入 | 未做 | 无知识导入；仅种子商品/订单表 | B M2 |
| FR-B03 意图路由 | **桩** | 三级关键词路由在场景包内（refund/logistics/product）+ 兜底，非模型 | M3 真实化 |
| FR-B04 智能客服对话 | **桩** | 规则替身回复（`base/gateway/stub.py`），`mode:"rule_stand_in"`；**无真模型** | B-S4（待 key） |
| FR-B05 工单办结闭环 | **桩** | 仅四级判定（escalation→block→intent→fallback，`apps/service/judge.py`）+ 计数；**无状态机/无 24h 重开回滚** | M3/B-S8 |
| **自动退款/改单等写操作** | **未做（仅桩话术）** | answer 的"已为您登记退款诉求"是演示话术，**不代表任何动作已发生**；真实执行器（工具白名单/动作权限上限/失败回滚/disputed）见 design §7 | B-S8/M3 |
| FR-B06 转人工 SLA 与兜底 | **桩** | 命中即 escalated 返回话术；**无排队/无上下文交接/无 SLA 告警** | B M3 |
| FR-B07 会话评测 Harness | 未做 | 无三态评测集；`tests/` 为开发单测非评测 | B M3 |
| FR-B08 租户看板与对账 | **桩** | 服务端渲染看板（`apps/service/main.py` render_dashboard），按登录租户单行渲染（`dashboard:view` 鉴权，HTML 不含他租户数据），三态计数与审计日志同源；**手写模板非 Superset** | B M4 |
| FR-B09 席位+用量+按办结计费 | **桩** | 席位薄层已落地（并发有效人类 token 上限，tenant 级 seat_limit，`base/tenants/auth.py` `check_seats`）；计费仍仅 billable_events 计数（只计量不收费）；**无阶梯定价/无订阅产品化/无对账单导出** | B M4（FR-B09 产品化） |
| FR-B10 影子模式 | 未做 | 未开工 | B M3 |
| FR-B11 导购推荐 | 未做 | 未开工 | P1 |
| FR-B12 营销内容生成 | 未做 | 未开工 | P1 |
| FR-B13 A/B 实验 | 未做 | 未开工 | P1 |
| FR-B14 跨境多语言模板 | 未做 | 未开工 | M6 |
| FR-B15 租户健康分/NPS | 未做 | 未开工 | P1 |
| FR-B16 语音客服 | 未做 | 未开工（另行立项） | P2 |
| FR-B17 数字员工·客服小组 | 未做 | 未开工 | P1 设计 |
| **生产加固边界声明** | **未做（Demo 边界）** | 鉴权/RBAC/席位/租户作用域已按 Demo 薄层落地（切片 2）；**token 明文存库、无 HTTPS、无 CSRF、密码与 secret 为固定合成演示值**——生产禁用，生产换 Keycloak/OIDC+哈希存储+传输加密 | 生产设计（引用复用清单 F-01 口径） |
| **无真模型声明** | **未做** | 全链路规则替身，`非模型判定`（切片 1 范围） | B-S4（待 key） |
| **无真办结口径声明** | **未做** | resolved=规则替身命中意图并计数，**非产品三态"已解决"**（无 24h 重开验证） | M3/B-S8 |

## 平台 A：FactoryAgent（全部未做）

| 功能 | 状态 | 一句实况 |
|---|---|---|
| FR-A01..A18 | **未做** | A 产品零代码；A-S0 选型 spike 与本仓库无代码关联（spike-m0 为封存证据）；A 全线自 B M4 底座 v1.0 冻结后起算 |
