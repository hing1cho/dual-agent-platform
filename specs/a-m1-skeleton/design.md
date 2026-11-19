# Design — A M1 技术设计

> 依赖白名单：零新增（FastAPI/base 全既有）。**单服务双域**：factory 路由挂同一 uvicorn app（/factory/api 前缀），避免端口分叉破坏既有取证（0009 教训）。

## 1. 脚手架（apps/factory/）

- `apps/factory/main.py`：FastAPI 子应用挂载——**架构裁定：APIRouter 挂载到既有 app**（routers/factory.py 归 REF1 拆分后的 routers/ 体系，URL 前缀 /factory/api）——单 app 单端口=取证/门禁零改动；**不新建独立 uvicorn 入口**。
- chat-lite：routers/factory.py 内规则判定（A 包 intents 顺序复用 B 同构四级：escalation→intents→fallback——**复用 apps.service.judge 形态? 非跨域 import（环禁令）→factory 判定独立实现但语义同构**，TDD 同构穷举测试证明形状一致；**判定主干 judge.py 零 diff 不变**——factory 用独立轻判定函数（pack 驱动），语义同构性由测试证明而非共享代码）。
- 审计/trace/meter：直接 import base.audit/base.billing（底座消费=合法方向）；A chat-lite 零计量（record_event 不调用）。

## 2. 角色矩阵（base/tenants/rbac.py 加行）

ROLE_MATRIX 增 `knowledge_engineer`/`approver` 两 role（action 集合见 specs S2）；A 侧 seed 用户挂新角色；**B 三角色行零 diff**；test_rbac 增 factory 角色穷举段（8→10 动作×主体组合）。

## 3. 种子（scripts/gen_data.py 扩展或独立 factory seed）

platform.db 增 factory_demo 租户用户（knowledge_engineer_1/approver_1/admin_f1，密码合成）；**租户库** factory_demo.db（A 域最小表或复用 B schema 子集——骨架期只用 sessions/messages，不建 orders）；机加工包 data 槽随 pack。

## 4. pack 正式化

machining_query.json（schema v1/platform=factory/scenario=machining_query/pack_version 1.0.0/synthetic=1/intents 3 条 config 回答/escalation_keywords 沿 spike/块_keywords 空）; spike 两包留 spike-m0 作历史（不迁移不删除）。

## 5. 测试策略与验收

tests/factory/（test_factory_auth/test_factory_chat_lite/test_factory_rbac_matrix/test_factory_pen_cross_tenant.py）；pen 反题=A↔B 互访全组合；审计步序断言同 B 形状；验收=pytest 新族+十一验收零回归（B 侧不破）+pen 100% 拦截。

## 6. 任务序列

T00 同步+前置（REF1 签收/gate 25/盘点）；T01 脚手架+deps（TDD health/auth）；T02 角色矩阵+A seed（TDD）；T03 pack 正式化+chat-lite（TDD 四级同构）；T04 审计/trace 白嫖接线（TDD）；T05 渗透反题+矩阵穷举（TDD）；T06 文本同步（诚实矩阵 A 行/总汇/路线图 A-S1 状态）+终态回归 ×2+RETURN+停止交审计。
