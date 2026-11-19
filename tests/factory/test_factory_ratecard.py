"""T01 费率卡对象测试（specs/a-m4-1-cpq specs.md S1/design §2；TDD 先写先红）。

- 参数逐字（PRD-A §4.1，不本地改值）：v1.0 published 10 参数+v1.1 draft
  （利润 0.26 其余同 v1.0，QuoteFlow 口径先例）；
- publish：draft→published（published_at=注入 now）/已 published=AlreadyPublished
  （端点映射 422）/不存在=KeyError（端点映射 404 存在性不泄漏）/版本链追加不改写
  （published 行 immutable）；
- latest_published=已发布行中版本号最大者；列表 id 升序确定性；
- 时钟注入：模块零 datetime.now/utcnow（grep 判据，契约 §3）。
种子在位（design §2 DDL+费率卡装载；双工厂租户=D-T01-1 用户拍板 2026-11-20）：
factory_demo/factory_demo_2 各 2 行、synthetic=1（铁律 1）。
"""
import datetime
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from data.synthetic.seed import main as seed_main  # noqa: E402

from apps.factory.ratecard import (  # noqa: E402  （T01a 红拍期 ImportError=自然红）
    RATE_CARD_V10_PARAMS,
    RATE_CARD_V11_PARAMS,
    RateCardAlreadyPublished,
    ensure_ratecard_schema,
    get_rate_card,
    latest_published,
    list_rate_cards,
    publish_rate_card,
    seed_rate_cards,
)

FIXED_TS = "2026-11-14T00:00:00"
INJECTED_NOW = datetime.datetime(2026, 11, 20, 10, 30, 0)

# PRD-A §4.1 逐字 10 参数（测试侧独立字面量——与模块常量互为对拍）
VERBATIM_V10 = {
    "overhead_rate": 0.12,            # 管理
    "profit_rate": 0.25,              # 利润
    "tax_rate": 0.13,                 # 税
    "yield_rate": 0.98,               # 良率
    "blank_loss_rate": 0.05,          # 毛坯损耗
    "margin_mm": 3,                   # 余量 3mm
    "outsource_overhead_rate": 0.08,  # 外协管理
    "season_uplift_rate": 0.15,       # 季节上浮
    "learning_curve_rate": 0.05,      # 学习曲线
    "quick_estimate_factor": 2.5,     # 快估系数
}

CPQ_TABLES = {"factory_rate_cards", "factory_inquiries", "factory_quotes",
              "factory_quote_layers", "factory_quote_outcomes",
              "factory_parts", "factory_processes", "factory_equipment",
              "factory_materials"}


def _conn(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


@pytest.fixture()
def seeded(tmp_path, monkeypatch):
    """种子重建夹具（TENANT_DIR→tmp_path，fixture 级自动还原）。"""
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    return tmp_path


@pytest.fixture()
def module_db(tmp_path):
    """模块级最小夹具：fresh 库+费率卡 schema+种子两行。"""
    conn = _conn(str(tmp_path / "ratecard_module.db"))
    ensure_ratecard_schema(conn)
    seed_rate_cards(conn, "factory_demo", FIXED_TS)
    yield conn
    conn.close()


# ---------- 参数逐字（S1 第 1 条） ----------


def test_module_param_constants_verbatim():
    assert RATE_CARD_V10_PARAMS == VERBATIM_V10
    assert RATE_CARD_V11_PARAMS["profit_rate"] == 0.26  # 利润 0.26
    others = {k: v for k, v in RATE_CARD_V11_PARAMS.items() if k != "profit_rate"}
    assert others == {k: v for k, v in VERBATIM_V10.items() if k != "profit_rate"}


def test_seed_rate_cards_v10_published_verbatim(seeded):
    conn = _conn(os.path.join(seeded, "factory_demo.db"))
    try:
        rows = conn.execute(
            "SELECT version, tenant_id, status, params, published_at, synthetic"
            " FROM factory_rate_cards ORDER BY version").fetchall()
        assert len(rows) == 2  # 恰两行（S1）
        v10 = rows[0]
        assert v10["version"] == "v1.0"
        assert v10["tenant_id"] == "factory_demo"
        assert v10["status"] == "published"
        assert json.loads(v10["params"]) == VERBATIM_V10  # 逐字 10 参数
        assert v10["published_at"] == FIXED_TS  # 注入钟（种子 FIXED_TS）
        assert v10["synthetic"] == 1  # 铁律 1
    finally:
        conn.close()


def test_seed_rate_cards_v11_draft_rest_same(seeded):
    conn = _conn(os.path.join(seeded, "factory_demo.db"))
    try:
        v11 = conn.execute(
            "SELECT status, params, published_at FROM factory_rate_cards"
            " WHERE version='v1.1'").fetchone()
        assert v11["status"] == "draft"
        params = json.loads(v11["params"])
        assert params["profit_rate"] == 0.26
        for k, v in VERBATIM_V10.items():
            if k != "profit_rate":
                assert params[k] == v, k  # 其余参数与 v1.0 相同
        assert v11["published_at"] is None  # 草稿未发布
    finally:
        conn.close()


def test_seed_rate_cards_both_factory_tenants(seeded):
    """双工厂租户各 2 行（D-T01-1 用户拍板=全行入库；租户库隔离各自承载）。"""
    for tenant in ("factory_demo", "factory_demo_2"):
        conn = _conn(os.path.join(seeded, f"{tenant}.db"))
        try:
            rows = conn.execute("SELECT version, tenant_id, status FROM"
                                " factory_rate_cards ORDER BY version").fetchall()
            assert [(r["version"], r["tenant_id"], r["status"]) for r in rows] == \
                [("v1.0", tenant, "published"), ("v1.1", tenant, "draft")]
        finally:
            conn.close()


def test_seed_cpq_ontology_tables_exist(seeded):
    """design §2 CPQ 表族随种子建表（T01 表集合断言严格化同步的实体面）。"""
    conn = _conn(os.path.join(seeded, "factory_demo.db"))
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert CPQ_TABLES <= tables
    finally:
        conn.close()


# ---------- publish 语义（S1 第 2 条；端点错误映射在 T07 钉死） ----------


def test_publish_draft_to_published_with_injected_now(module_db):
    published = publish_rate_card(module_db, "v1.1", INJECTED_NOW)
    assert published["version"] == "v1.1"
    assert published["status"] == "published"
    assert published["published_at"] == "2026-11-20T10:30:00"  # 注入钟逐字
    row = get_rate_card(module_db, "v1.1")
    assert row["status"] == "published" and row["published_at"] == "2026-11-20T10:30:00"


def test_publish_already_published_raises(module_db):
    with pytest.raises(RateCardAlreadyPublished):  # 端点映射 422 E_VALIDATION
        publish_rate_card(module_db, "v1.0", INJECTED_NOW)


def test_publish_unknown_version_keyerror(module_db):
    with pytest.raises(KeyError):  # 端点映射 404（存在性不泄漏）
        publish_rate_card(module_db, "v9.9", INJECTED_NOW)


def test_publish_version_chain_append_only(module_db):
    """版本链追加不改写：publish v1.1 后 v1.0 published 行逐字不变。"""
    before = get_rate_card(module_db, "v1.0")
    publish_rate_card(module_db, "v1.1", INJECTED_NOW)
    after = get_rate_card(module_db, "v1.0")
    assert before == after  # published 行 immutable


# ---------- latest_published / 列表确定性（S1 第 3 条） ----------


def test_latest_published_semantics(module_db):
    assert latest_published(module_db) == "v1.0"  # 草稿 v1.1 不计入
    publish_rate_card(module_db, "v1.1", INJECTED_NOW)
    assert latest_published(module_db) == "v1.1"  # 已发布行中版本号最大者


def test_latest_published_empty_schema(tmp_path):
    conn = _conn(str(tmp_path / "empty.db"))
    ensure_ratecard_schema(conn)
    try:
        assert latest_published(conn) is None
    finally:
        conn.close()


def test_list_rate_cards_deterministic_order(module_db):
    rows = list_rate_cards(module_db)
    assert [r["version"] for r in rows] == ["v1.0", "v1.1"]  # 版本升序确定性
    assert all({"version", "status", "published_at", "params"} <= set(r)
               for r in rows)


# ---------- 时钟注入 grep 判据（契约 §3） ----------


def test_ratecard_module_zero_system_clock():
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "apps", "factory", "ratecard.py")
    text = open(src, encoding="utf-8").read()
    assert "datetime.now" not in text and "datetime.utcnow" not in text
