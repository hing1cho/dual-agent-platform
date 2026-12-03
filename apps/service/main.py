"""FastAPI 装配层（REF1 T10 收口，specs/refactor1-batch design §3 ⑦）：app 装配
+统一错误包络 handler+request_id 中间件+include_router。无业务逻辑，控制流为
确定性代码（design §6）。

切片 2（B M2 租户隔离）：Bearer 鉴权中间件 + 统一错误包络（契约 §2）+ denied 审计
（CHANGE-PLAN-S2-ADJ-v1 C02）。租户身份唯一来源=token，请求体不携带 tenant_id。
审计不变式（specs.md S7）：成功完成判定=恰好 3 行（received→judged→metered/responded）；
401/403/E_CROSS_TENANT 恰好 1 行 denied；422/404(E_TENANT_UNKNOWN) 不写审计。

切片 3（B-S3 可观测真实化，design §3）：trace 埋点（base/audit/trace.py，契约 §6 +
CHANGE-PLAN-B3B4-ADJ-v1 C02 形状）——chat 成功路径 span 串联（received → judge 子 spans
→ gateway 子 span → judged 主 span → metered/responded 主 span）；denied 路径在
_log_denied 旁并列写单主 span trace 行（两侧 request_id 集合相等）。审计语义零改动。

REF1 T05–T10 拆分：路由按域承载 apps/service/routers/{auth,knowledge,observability,
billing,shadow,workflow,chat}.py；共享依赖 apps/service/deps.py；本文件=装配
（uvicorn 装配点仍为 apps.service.main:app）。
"""
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse

from apps.service.deps import APIError, _error_response

app = FastAPI(title="ServiceAgent 行走骨架（合成演示数据）")


@app.get("/")
def root():
    # 平台分享链接默认打开根路径；重定向到控制台，避免面试官看到 404。
    return RedirectResponse(url="/console")


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return _error_response(exc.code, exc.request_id, exc.message)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # 未分类=E_INTERNAL（S6）；必须带 request_id 可回溯（契约 §2）
    rid = getattr(request.state, "request_id", None) or f"req-{uuid.uuid4().hex[:12]}"
    return _error_response("E_INTERNAL", rid)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = f"req-{uuid.uuid4().hex[:12]}"
    return await call_next(request)


# 路由装配（拆分顺序=design §3 ①–⑥；路径互异，注册序不改变匹配语义）
from apps.service.routers import auth as auth_router  # noqa: E402

app.include_router(auth_router.router)
from apps.service.routers import knowledge as knowledge_router  # noqa: E402

app.include_router(knowledge_router.router)
from apps.service.routers import observability as observability_router  # noqa: E402

app.include_router(observability_router.router)
from apps.service.routers import billing as billing_router  # noqa: E402
from apps.service.routers import shadow as shadow_router  # noqa: E402

app.include_router(billing_router.router)
app.include_router(shadow_router.router)
from apps.service.routers import workflow as workflow_router  # noqa: E402

app.include_router(workflow_router.router)
from apps.service.routers import chat as chat_router  # noqa: E402

app.include_router(chat_router.router)
# 2026-12-02 电商客服共性工具动作端点（真实沙库写 + 哈希链审计）
from apps.service.routers import tool_actions as tool_actions_router  # noqa: E402

app.include_router(tool_actions_router.router)
# 2026-12-02 合规裁决端点：高置信自动裁决 + 低置信转人工真实建单
from apps.service.routers import compliance as compliance_router  # noqa: E402

app.include_router(compliance_router.router)
# 2026-12-03 访客试用端点（作品集形态·访客批）：免登录只读聊天 + 双层限流，
# 静态访客页 /public（console.py 同款零逻辑托管）
from apps.service.routers import public as public_router  # noqa: E402

app.include_router(public_router.router)
# FE1 T01 接线（specs/frontend-fe1 tasks T01 授权）：控制台静态托管路由器
# （apps/service/static/console/ 零逻辑托管，observability.py:/widget 先例）
from apps.service.routers import console as console_router  # noqa: E402

app.include_router(console_router.router)

# A M1 单服务双域（specs/a-m1-skeleton design §1，tasks T01 授权接线）：factory 子应用
# 挂载于既有 app（子应用内路由 /api/* → 实际 /factory/api/*）；不新建 uvicorn 入口
# 不占新端口（0009 教训）。B 侧装配零改动=本 mount 两行为唯一接线。
from apps.factory.main import factory_app  # noqa: E402

app.mount("/factory", factory_app)
