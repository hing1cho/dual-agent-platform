"""租户库根目录统一配置（生产安全 + 测试隔离的唯一入口）。

生产：默认 {REPO}/data/tenants，行为与历史完全一致。
测试：设环境变量 TENANT_DB_DIR 指向隔离副本目录，主进程与 uvicorn 子进程
      均继承同一 env，任何 open_tenant_db / deps.PLATFORM_PATH 自动落隔离库，
      源库 retail_demo_1.db 永远不被测试写入。

不引入第三方依赖；路径穿越校验仍由 db.open_tenant_db 负责。
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TENANTS_DIR = REPO_ROOT / "data" / "tenants"
ENV_TENANTS_DIR = "TENANT_DB_DIR"


def tenants_dir() -> Path:
    """返回租户库根目录；环境变量优先（测试隔离），否则仓库默认。"""
    override = os.environ.get(ENV_TENANTS_DIR)
    if override:
        p = Path(override)
        return p if p.is_absolute() else (Path.cwd() / p)
    return DEFAULT_TENANTS_DIR


def platform_path() -> Path:
    return tenants_dir() / "platform.db"


def tenant_db_path(tenant_id: str) -> Path:
    return tenants_dir() / f"{tenant_id}.db"
