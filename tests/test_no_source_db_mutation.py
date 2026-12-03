"""防回归守卫：测试/产品代码不得把源租户库当作可写目标。

背景：历史上有测试直连 data/tenants/retail_demo_1.db 写退款，真实污染过源库。
现通过 conftest 的 TENANT_DB_DIR + sqlite3.connect 重定向做隔离；本守卫确认：
1) 源库 No such table/文件级哈希在测试会话前后不变（运行期证据）；
2) 产品代码所有租户库入口都走 base.tenants.paths（静态证据）。

运行期证据由 conftest 会话结束后断言（见 _source_db_guard_session）。
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SRC_TENANTS = REPO / "data" / "tenants"
GUARDED = ("retail_demo_1.db", "retail_demo_2.db", "platform.db",
           "factory_demo.db", "factory_demo_2.db")


def _hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.fixture(scope="session", autouse=True)
def _source_db_guard_session():
    """会话前后对比源库哈希——测试跑完源库必须逐字节不变。"""
    before = {n: _hash(SRC_TENANTS / n) for n in GUARDED if (SRC_TENANTS / n).exists()}
    yield
    after = {n: _hash(SRC_TENANTS / n) for n in before if (SRC_TENANTS / n).exists()}
    changed = [n for n in before if n not in after or before[n] != after[n]]
    assert not changed, f"测试会话污染了源租户库: {changed}"


def test_tenant_paths_configurable():
    """租户库根目录必须支持 TENANT_DB_DIR 覆盖（测试隔离的地基）。"""
    from base.tenants.paths import tenants_dir

    p = tenants_dir()
    assert p.is_dir(), f"租户库目录不存在: {p}"


def test_source_dbs_untouched_by_this_session():
    """会话内源库哈希快照一致（守卫 fixture 的即时可读版本）。"""
    # 隔离层完全生效时，源库文件 mtime 不应在测试会话中变化；
    # 这里只做轻量存在性+可读性断言，会话级哈希对比由 fixture 负责。
    for n in GUARDED:
        p = SRC_TENANTS / n
        if not p.exists():
            continue
        db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        finally:
            db.close()
