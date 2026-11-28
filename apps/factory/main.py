"""FactoryAgent 子应用装配层（A M1，specs/a-m1-skeleton design §1）。

架构裁定（design §1）：APIRouter 挂载到既有 app——本模块只创建 FastAPI 子应用
（无业务逻辑，控制流为确定性代码），由宿主装配层以
`app.mount("/factory", factory_app)` 挂载（同一 uvicorn 装配点，单 app 单端口=
取证/门禁零改动；**不新建独立 uvicorn 入口**，0009 教训）。子应用内路由以
/api/* 定义，挂载后实际路径=/factory/api/*。

统一错误包络 handler+request_id 兜底中间件与 B 侧同构（契约 §2）：父 app 中间件
已为 /factory/* 生成 request_id（scope state 共享），本中间件仅在独立直调时兜底。
"""
import uuid

from fastapi import FastAPI, Request

from apps.factory.deps import APIError, _error_response

factory_app = FastAPI(title="FactoryAgent 行走骨架（合成演示数据）")


@factory_app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return _error_response(exc.code, exc.request_id, exc.message)


@factory_app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # 未分类=E_INTERNAL（契约 §2）；必须带 request_id 可回溯
    rid = getattr(request.state, "request_id", None) or f"req-{uuid.uuid4().hex[:12]}"
    return _error_response("E_INTERNAL", rid)


@factory_app.middleware("http")
async def attach_request_id(request: Request, call_next):
    # 父 app 中间件先跑（外层包裹挂载应用）：已有 request_id 则保留，兜底仅独立直调生效
    if not getattr(request.state, "request_id", None):
        request.state.request_id = f"req-{uuid.uuid4().hex[:12]}"
    return await call_next(request)


# 路由装配（routers/ 体系=REF1 拆分后形态；A M1 单文件，域扩展时按 B 侧先例拆分）
from apps.factory.routers import factory as factory_router  # noqa: E402
from apps.factory.routers import knowledge as knowledge_router  # noqa: E402  # A M2 T07
from apps.factory.routers import replenish as replenish_router  # noqa: E402  # A M3 T03
from apps.factory.routers import cpq as cpq_router  # noqa: E402  # A M4-1 T07
from apps.factory.routers import workorder as workorder_router  # noqa: E402  # A M4-2 T04
from apps.factory.routers import team as team_router  # noqa: E402  # A M4-2 T05
from apps.factory.routers import roi as roi_router  # noqa: E402  # A M4-2 T07
from apps.factory.routers import poc as poc_router  # noqa: E402  # A M5 T03

factory_app.include_router(factory_router.router)
factory_app.include_router(knowledge_router.router)
factory_app.include_router(replenish_router.router)
factory_app.include_router(cpq_router.router)
factory_app.include_router(workorder_router.router)
factory_app.include_router(team_router.router)
factory_app.include_router(roi_router.router)
factory_app.include_router(poc_router.router)
# FE1 T03 接线（specs/frontend-fe1 tasks T03 授权）：A 侧控制台静态托管路由器
# （apps/factory/static/console/ 零逻辑托管，同构复制 B 侧 T01 先例）
from apps.factory.routers import console as console_router  # noqa: E402

factory_app.include_router(console_router.router)
