"""routers 包（REF1 T05–T10 按域拆分，design §3）：auth/knowledge/observability/
billing/shadow/workflow/chat。每模块自带 APIRouter，由 main.py include_router
装配；共享依赖取自 apps.service.deps（禁 routers↔main 互 import）。
"""
