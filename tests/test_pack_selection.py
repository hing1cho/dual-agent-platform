"""T03/T04 租户场景包选择测试（TDD：先写先红，specs.md S3/S4）。

T03 部分（机制与默认）：
- tenant_config 增 pack_id 列，种子两租户均 'retail_aftersales'；
- registry.json（id→path 注册表）可载、默认包经 loader 加载成功；
- resolve_pack_path：已注册→路径，未注册→LoadError；
- chat 默认选择：租户 2 /api/chat 按其 pack_id 加载 retail 包判定（物流意图命中）。

T04 部分（F-13 验收题）：digital3c 包落地后追加——切换/隔离/哈希不变/反向。
"""
import json
import os
import sqlite3
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

REGISTRY_PATH = os.path.join(REPO_ROOT, "base", "packs", "registry.json")
PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")

import pytest  # noqa: E402

from base.packs.loader import LoadError, load_pack, resolve_pack_path  # noqa: E402


# ---------- 种子：tenant_config pack_id 列与默认值（S3） ----------

def test_seed_platform_ddl_has_pack_id_column():
    from data.synthetic.seed import PLATFORM_DDL, TENANT_CONFIG_DEFAULTS
    assert "pack_id TEXT" in PLATFORM_DDL
    for row in TENANT_CONFIG_DEFAULTS:
        assert row[-2] == "retail_aftersales", f"种子 pack_id 非默认: {row}"


def test_seed_platform_db_pack_id_values():
    """实际种子库：两租户 pack_id 均 retail_aftersales（reset_state 同源重建）。"""
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        rows = conn.execute(
            "SELECT tenant_id, pack_id FROM tenant_config ORDER BY tenant_id").fetchall()
    finally:
        conn.close()
    assert rows == [("retail_demo_1", "retail_aftersales"),
                    ("retail_demo_2", "retail_aftersales")]


# ---------- registry.json 注册表（design §3） ----------

def test_registry_maps_default_pack_and_loads():
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        registry = json.load(f)
    assert registry["retail_aftersales"] == \
        os.path.join("apps", "service", "packs", "retail_aftersales.json")
    pack = load_pack(os.path.join(REPO_ROOT, registry["retail_aftersales"]),
                     expect_platform="service")
    assert pack["scenario"] == "retail_aftersales"


def test_resolve_pack_path_known_and_unknown():
    assert resolve_pack_path("retail_aftersales") == \
        os.path.join("apps", "service", "packs", "retail_aftersales.json")
    with pytest.raises(LoadError) as ei:
        resolve_pack_path("no_such_pack")
    assert "no_such_pack" in ei.value.field_path


# ---------- chat 默认选择（API 级；起服务；helpers 同口径） ----------

@pytest.fixture(scope="module")
def base():
    from tests.helpers import BASE, start_server, stop_server
    proc = start_server()
    yield BASE
    stop_server(proc)


@pytest.fixture()
def fresh(base):
    from tests.helpers import reset_state
    reset_state()
    return base


def test_chat_default_pack_via_tenant_pack_id(fresh):
    """租户 2 按 pack_id 加载 retail 包：物流意图命中、话术来自 retail 包模板。"""
    from tests.helpers import jbody, login, post
    token = login(fresh, "agent_2", "Agent-Demo-2026")
    st, raw = post(fresh, "/api/chat", token=token,
                   body={"session_id": None, "text": "我的物流到哪了"})
    assert st == 200
    body = jbody(raw)
    assert body["status"] == "resolved"
    # logistics 模板话术 + 字段查库（design §5），非硬编码
    assert "状态为" in body["answer"] and "SO-2-001" in body["answer"]
