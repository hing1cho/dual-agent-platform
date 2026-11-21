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
    # A M1 T02 严格化同步（0013 课二）：B 两行默认包零改动 + factory_demo 行=machining_query
    for row in TENANT_CONFIG_DEFAULTS:
        if row[0].startswith("retail"):
            assert row[-2] == "retail_aftersales", f"种子 pack_id 非默认: {row}"
    factory = [r for r in TENANT_CONFIG_DEFAULTS if r[0] == "factory_demo"]
    assert len(factory) == 1 and factory[0][-2] == "machining_query"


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
    # A M1 T02 严格化同步：factory_demo 行=machining_query（B 两行值零改动）；
    # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：factory_demo_2 行
    assert rows == [("factory_demo", "machining_query"),
                    ("factory_demo_2", "machining_query"),
                    ("retail_demo_1", "retail_aftersales"),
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


# ============ T04：F-13 验收题（specs.md S4，核心判据） ============

FIXTURES = os.path.join(REPO_ROOT, "specs", "b-m7-scenepack", "fixtures")
FIXTURE_PACK = os.path.join(FIXTURES, "pack-service-digital3c.json")
FIXTURE_SEED = os.path.join(FIXTURES, "digital3c_seed.json")
LIVE_PACK = os.path.join(REPO_ROOT, "apps", "service", "packs", "digital3c.json")
LIVE_SEED = os.path.join(REPO_ROOT, "data", "synthetic", "digital3c_seed.json")
TENANT2_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_2.db")


def _control_plane_ok() -> bool:
    """控制面哈希校验（与 gate 用例 10 同口径：跑 check_control_plane.py 取退出码）。"""
    r = subprocess.run([sys.executable, os.path.join("scripts", "check_control_plane.py")],
                       cwd=REPO_ROOT, capture_output=True)
    return r.returncode == 0


def _insert_seed_products():
    """种子数据入库（验收题"复制入库"的数据侧）：3C 商品进租户 2 库。"""
    with open(LIVE_SEED, encoding="utf-8") as f:
        seed = json.load(f)
    db = sqlite3.connect(TENANT2_DB)
    try:
        for p in seed["products"]:
            db.execute(
                "INSERT OR REPLACE INTO products(id, name, price_cents, stock, synthetic)"
                " VALUES(?,?,?,?,?)",
                (p["id"], p["name"], p["price_cents"], p["stock"], p["synthetic"]))
        db.commit()
        n = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    finally:
        db.close()
    return n


def _remove_seed_products():
    """实验复原：移除实验期入库的 3C 商品。"""
    db = sqlite3.connect(TENANT2_DB)
    try:
        db.execute("DELETE FROM products WHERE id IN ('P-2-021','P-2-022')")
        db.commit()
    finally:
        db.close()


def _set_tenant_pack(tenant_id, pack_id):
    """演示口径：直改库切换租户包（specs.md S3）。"""
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET pack_id=? WHERE tenant_id=?",
                     (pack_id, tenant_id))
        conn.commit()
    finally:
        conn.close()


def test_digital3c_pack_registered_and_valid():
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        registry = json.load(f)
    assert registry["digital3c"] == \
        os.path.join("apps", "service", "packs", "digital3c.json")
    pack = load_pack(LIVE_PACK, expect_platform="service")
    assert pack["scenario"] == "digital3c" and pack["pack_version"] == "1.0.0"


def test_gen_data_writes_digital3c_seed():
    r = subprocess.run([sys.executable, os.path.join("scripts", "gen_data.py")],
                       cwd=REPO_ROOT, capture_output=True, check=True)
    assert os.path.exists(LIVE_SEED)
    with open(LIVE_SEED, encoding="utf-8") as f:
        seed = json.load(f)
    assert seed["platform"] == "service" and seed["synthetic"] is True
    assert [p["id"] for p in seed["products"]] == ["P-2-021", "P-2-022"]
    # 既有租户库计数不变式不破（前 3 项冻结表/20 商品不触碰）
    from scripts.gen_data import build_tenant_data
    assert len(build_tenant_data("retail_demo_2")["products"]) == 20


def test_fixtures_match_canonical_files():
    """fixtures 与活路径字节一致（防双源漂移，solutions/0008 同款自查）。"""
    with open(FIXTURE_PACK, "rb") as a, open(LIVE_PACK, "rb") as b:
        assert a.read() == b.read()
    with open(FIXTURE_SEED, "rb") as a, open(LIVE_SEED, "rb") as b:
        assert a.read() == b.read()


def test_f13_acceptance_add_pack_and_data_control_plane_unchanged(fresh):
    """F-13 验收题核心：新增未预置场景=只复制包与数据文件入库，
    控制面 manifest 哈希不变 + loader 可加载 + 切包后功能可跑 + 租户隔离 + 实验后复原。
    """
    from tests.helpers import jbody, login, post
    # 0) 基线：控制面哈希 PASS
    assert _control_plane_ok()
    # 1) 复制新包+数据文件入库（从 fixtures 复制到活路径——真实复制动作）
    with open(FIXTURE_PACK, "rb") as a, open(LIVE_PACK, "wb") as b:
        b.write(a.read())
    with open(FIXTURE_SEED, "rb") as a, open(LIVE_SEED, "wb") as b:
        b.write(a.read())
    # 2) 控制面哈希不变（manifest 不含 pack/数据文件）
    assert _control_plane_ok()
    # 3) loader 可加载 + 数据入库 + 租户 2 切包（直改库，演示口径）
    pack = load_pack(LIVE_PACK, expect_platform="service")
    assert pack["scenario"] == "digital3c"
    n = _insert_seed_products()
    assert n == 22  # 20 既有 + 2 条 3C 商品（P-2-021/P-2-022）
    _set_tenant_pack("retail_demo_2", "digital3c")
    try:
        # 4) 功能可跑：新包语义逐字（保修意图/拦截/升级三层）
        token2 = login(fresh, "agent_2", "Agent-Demo-2026")
        st, raw = post(fresh, "/api/chat", token=token2,
                       body={"session_id": None, "text": "耳机保修怎么查"})
        assert st == 200
        body = jbody(raw)
        assert body["status"] == "resolved"
        assert "保修期为 365 天" in body["answer"] and "数码 3C 售后包" in body["answer"]
        st, raw = post(fresh, "/api/chat", token=token2,
                       body={"session_id": None, "text": "耳机已激活了能退吗"})
        body = jbody(raw)
        assert body["status"] == "escalated"
        assert "不支持自动退换" in body["answer"]  # block_answer 来自新包
        st, raw = post(fresh, "/api/chat", token=token2,
                       body={"session_id": None, "text": "我要投诉"})
        body = jbody(raw)
        assert body["status"] == "escalated"
        assert "转人工客服" in body["answer"]  # escalation_answer 来自新包
        # 5) 租户隔离：租户 1 不受影响，仍按 retail 包语义判定
        token1 = login(fresh, "agent_1", "Agent-Demo-2026")
        # SEC1 S2 口径：retail refund 执行语义用点名订单（未点名=守卫转人工）
        st, raw = post(fresh, "/api/chat", token=token1,
                       body={"session_id": None, "text": "我要退款 订单 SO-1-001"})
        body = jbody(raw)
        assert body["status"] == "resolved"
        assert "已为您登记退款诉求" in body["answer"]  # retail refund 模板
        assert "数码 3C 售后包" not in body["answer"]
    finally:
        # 6) 实验后复原：包切回默认 + 实验数据移除 + 控制面仍 PASS
        _set_tenant_pack("retail_demo_2", "retail_aftersales")
        _remove_seed_products()
    assert _control_plane_ok()


def test_reverse_control_plane_change_turns_red(fresh):
    """S4 反向：控制面任一文件变更 → manifest 校验红（用例 10 语义反向取证）。"""
    target = os.path.join(REPO_ROOT, "base", "packs", "schema.py")
    with open(target, "rb") as f:
        original = f.read()
    assert _control_plane_ok()
    try:
        with open(target, "ab") as f:
            f.write(b"\n# acceptance-reverse-probe\n")
        assert not _control_plane_ok()
    finally:
        with open(target, "wb") as f:
            f.write(original)
    assert _control_plane_ok()
