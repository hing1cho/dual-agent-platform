"""数据访问层租户作用域（切片 2 design §5，替换切片 1 的 tenant_id 作用域桩）。

open_tenant_db(tenant_id) 是租户库唯一受控入口：
1) tenant_id 必须匹配 ^[A-Za-z0-9_]+$（防路径穿越，先于任何文件系统访问）；
2) 必须在 platform.db 注册表内（注册表=唯一来源，库文件存在性不是授权依据）；
任一不满足 → ScopeError（统一 message，不区分不存在/越权——存在性不泄漏）；
中间件层把 ScopeError 映射为 404 E_CROSS_TENANT。
零新增第三方依赖，仅标准库。
"""
import os
import re
import sqlite3

TENANT_ID_RE = re.compile(r"^[A-Za-z0-9_]+$")

DEFAULT_BASE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "tenants",
)

SCOPE_MESSAGE = "租户资源不可达"  # 统一 message：不区分不存在/越权（S4 存在性不泄漏）


class ScopeError(Exception):
    """租户作用域拒绝（穿越/未注册/库缺失），不含具体原因。"""

    def __init__(self, message: str = SCOPE_MESSAGE):
        super().__init__(message)
        self.message = message


def open_tenant_db(tenant_id, base_dir: str = None, readonly: bool = False):
    """以 principal 的 tenant_id 打开 data/tenants/{tenant_id}.db；校验先于 fs 访问。"""
    if not isinstance(tenant_id, str) or not TENANT_ID_RE.match(tenant_id):
        raise ScopeError()
    base = base_dir or DEFAULT_BASE_DIR
    platform_path = os.path.join(base, "platform.db")
    if not os.path.exists(platform_path):
        raise ScopeError()
    registry = sqlite3.connect(platform_path)
    try:
        registered = registry.execute(
            "SELECT 1 FROM tenants WHERE id=?", (tenant_id,)
        ).fetchone() is not None
    finally:
        registry.close()
    if not registered:
        raise ScopeError()
    db_path = os.path.join(base, f"{tenant_id}.db")
    if not os.path.exists(db_path):
        raise ScopeError()
    if readonly:
        return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    return sqlite3.connect(db_path)
