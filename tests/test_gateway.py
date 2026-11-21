"""B-S4 网关测试（TDD：先写先红；口径=specs/b-m4-gateway specs.md S1–S9 / design §2/§3/§5）。

T02 部分：mock 端点纯函数（回复模板/确定性 usage/单价表 cost_cents 整数分向上取整）
+ HTTP 形状（OpenAI 兼容 POST /v1/chat/completions、synthetic=true）。
mock 端点子进程：127.0.0.1:8001 自起自停，try/finally 必杀，端口占用报错不换端口
（同 tests/helpers 规则，solutions/0005：探针 SO_REUSEADDR）。
"""
import datetime
import math
import os
import sqlite3
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from scripts.mock_model_server import (  # noqa: E402
    COMPLETION_TOKENS_FIXED as completion_tokens_fixed,
    build_reply,
    cost_cents,
    compute_usage,
)
from tests.helpers import mock_chat, start_mock_server, stop_mock_server  # noqa: E402


# ============ T03：tenant_config 表与种子默认（design §1 逐字） ============

MOCK_URL = "http://127.0.0.1:8001/v1"


def _seed_to(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    from data.synthetic.seed import main as seed_main
    seed_main()
    return os.path.join(str(tmp_path), "platform.db")


def test_tenant_config_seed_defaults(tmp_path, monkeypatch):
    path = _seed_to(tmp_path, monkeypatch)
    conn = sqlite3.connect(path)
    rows = dict(
        (r[0], r[1:]) for r in conn.execute(
            "SELECT tenant_id, gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
            " rate_limit_rps FROM tenant_config"))
    conn.close()
    # A M1 T02 严格化同步（0013 课二）：factory_demo 行入列（B 两行零改动）；
    # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：factory_demo_2 行入列
    assert set(rows) == {"retail_demo_1", "retail_demo_2", "factory_demo",
                         "factory_demo_2"}
    for tid, (mode, fast, quality, key_ref, rps) in rows.items():
        assert mode == "rule_stand_in", tid  # 种子默认替身模式
        assert fast == MOCK_URL and quality == MOCK_URL, tid
        assert key_ref == "MODEL_API_KEY", tid  # 环境变量名引用，非值（契约 §5）
        assert rps == 5, tid


def test_tenant_config_key_ref_is_env_name_not_value(tmp_path, monkeypatch):
    path = _seed_to(tmp_path, monkeypatch)
    conn = sqlite3.connect(path)
    vals = [r[0] for r in conn.execute("SELECT api_key_ref FROM tenant_config")]
    conn.close()
    # 全库无 key 值：字段内容必须是环境变量名（不含值本身）
    # A M1 T02 严格化同步：全部环境变量名引用（不含值本身，契约 §5）；
    # A M4-1 T01 严格化同步（D-T01-1）：四行（factory_demo_2 行同款）
    assert vals == ["MODEL_API_KEY", "MODEL_API_KEY", "MODEL_API_KEY",
                    "MODEL_API_KEY"]


def test_tenant_config_idempotent(tmp_path, monkeypatch):
    _seed_to(tmp_path, monkeypatch)
    path = _seed_to(tmp_path, monkeypatch)  # 重跑幂等
    conn = sqlite3.connect(path)
    n = conn.execute("SELECT COUNT(*) FROM tenant_config").fetchone()[0]
    conn.close()
    # A M1 T02 严格化同步：tenant_config 2→3（factory_demo 行）；
    # A M4-1 T01 严格化同步（D-T01-1 用户亲批 2026-11-20）：3→4（factory_demo_2 行）
    assert n == 4


# ============ T03：decide_chain 纯函数穷举（design §5） ============

def test_decide_chain_model_mode_key_set():
    from base.gateway.gateway import decide_chain
    chain, reason = decide_chain({"gateway_mode": "model"}, key_available=True)
    assert chain == ["fast", "quality", "rule_stand_in"]
    assert reason is None


def test_decide_chain_model_mode_key_unset():
    from base.gateway.gateway import decide_chain
    chain, reason = decide_chain({"gateway_mode": "model"}, key_available=False)
    assert chain == ["rule_stand_in"]
    assert reason == "key_ref_unset"


def test_decide_chain_stand_in_mode_no_chain():
    from base.gateway.gateway import decide_chain
    chain, reason = decide_chain({"gateway_mode": "rule_stand_in"}, key_available=True)
    assert chain == []
    assert reason is None
    chain, reason = decide_chain({"gateway_mode": "rule_stand_in"}, key_available=False)
    assert chain == []
    assert reason is None


def test_decide_chain_all_branches_exhaustive():
    from base.gateway.gateway import decide_chain
    for mode in ("model", "rule_stand_in"):
        for key in (True, False):
            chain, reason = decide_chain({"gateway_mode": mode}, key_available=key)
            assert isinstance(chain, list) and (reason is None or isinstance(reason, str))
            if mode == "model" and key:
                assert chain == ["fast", "quality", "rule_stand_in"] and reason is None
            elif mode == "model" and not key:
                assert chain == ["rule_stand_in"] and reason == "key_ref_unset"
            else:
                assert chain == [] and reason is None


# ============ 纯函数：回复模板（design §3 逐字） ============

def test_build_reply_contains_synthetic_label():
    r = build_reply("请问订单 SO-1-001 什么时候发货？")
    assert "合成演示数据" in r
    assert r.startswith("MOCK-REPLY: ")
    assert "mock 端点，非真实模型" in r


def test_build_reply_prefix_is_first_40_chars():
    text = "".join(chr(0x4e00 + i) for i in range(60))  # 前 60 个互不相同汉字
    r = build_reply(text)
    assert text[:40] in r
    assert text[41] not in r  # 第 41 字符起截断


def test_build_reply_deterministic():
    assert build_reply("你好") == build_reply("你好")


# ============ 纯函数：确定性 usage（design §3） ============

def test_compute_usage_prompt_tokens_is_char_count():
    assert compute_usage("abcd")["prompt_tokens"] == 4
    assert compute_usage("")["prompt_tokens"] == 0


def test_compute_usage_completion_tokens_fixed():
    assert compute_usage("任意输入")["completion_tokens"] == completion_tokens_fixed
    assert completion_tokens_fixed == 17  # design §3 固定值


# ============ 纯函数：单价表与 cost_cents（整数分向上取整，契约 §4） ============

def test_price_table_quality_is_4x_fast():
    from scripts.mock_model_server import PRICE_TABLE
    for key in ("prompt", "completion"):
        assert PRICE_TABLE["quality"][key] == PRICE_TABLE["fast"][key] * 4


def test_cost_cents_fast_ceil():
    # fast: 1分/1000 prompt + 2分/1000 completion → 1500/1000*1 + 17/1000*2 = 1.534 → ceil 2
    assert cost_cents("fast", 1500, 17) == 2


def test_cost_cents_quality_4x_ceil():
    # quality: 4x → 6.136 → ceil 7
    assert cost_cents("quality", 1500, 17) == 7


def test_cost_cents_zero_tokens_zero_cost():
    assert cost_cents("fast", 0, 0) == 0


def test_cost_cents_always_integer():
    for pt in (0, 1, 999, 1000, 1001):
        for ct in (0, 17, 2000):
            for tier in ("fast", "quality"):
                v = cost_cents(tier, pt, ct)
                assert isinstance(v, int) and v == math.ceil(v)


# ============ B-S5 T11：allowlist 单源化等价断言（CHANGE-PLAN-B5-ADJ-v1 C03） ============

def test_gateway_check8_allowlist_single_source_equivalence():
    """单源读取集合 == 冻结字面集（行为等价；节缺失→None 由检查 8 显式 FAIL）。
    REF1 T10/T11 等价迁移：test_gateway 纯文件切分派生 test_gateway_model.py
    （同字面量随代码走）→ 冻结集 7→8 项（specs/refactor1-batch tasks T10/T11 授权）。
    A M4-2 T09：团队双轨测试三文件（fixture env 契约演示值随代码走）→ 冻结集
    8→11 项（specs/a-m4-2-ops-team-roi tasks T09+CHANGE-PLAN-A4-2-v1 授权；
    0007 判定式=REF1 先例∧只增不减∧一行可回滚∧RETURN 申报）。"""
    from scripts.accept_gateway import load_gateway_check8_allowlist
    frozen = {"scripts/accept_gateway.py", "tests/test_gateway.py",
              "tests/test_gateway_model.py",
              "docs/adr/ADR-006-模型网关.md",
              "specs/b-m4-gateway/tasks.md", "specs/b-m4-gateway/design.md",
              "specs/b-m4-gateway/RETURN.md", "specs/b-m4-gateway/RETURN-fix1.md",
              "tests/factory/test_factory_team.py",
              "tests/factory/test_factory_team_guard.py",
              "tests/factory/test_factory_team_model.py"}
    loaded = load_gateway_check8_allowlist()
    assert loaded == frozen
    assert len(frozen) == 11


# ============ REF1 T04：judge_fn 注入消环（specs/refactor1-batch specs.md S4，tasks T04） ============

def _ref1_pack():
    from apps.service.judge import load_pack
    return load_pack(os.path.join("apps", "service", "packs",
                                  "retail_aftersales.json"))


def _ref1_db():
    from tests.helpers import reset_state
    reset_state()
    return sqlite3.connect(os.path.join("data", "tenants", "retail_demo_1.db"))


def test_reply_without_judge_fn_type_error():
    """缺省 judge_fn=None → 首次判定调用即 TypeError（fail closed，S4 逐字）。"""
    from base.gateway.gateway import reply
    with pytest.raises(TypeError):
        reply("req-t04", "retail_demo_1", {"gateway_mode": "rule_stand_in"},
              "text", {}, None)


def test_stand_in_reply_without_judge_fn_type_error():
    """stub 同口径：缺省 judge_fn=None → TypeError（fail closed）。"""
    from base.gateway.stub import stand_in_reply
    with pytest.raises(TypeError):
        stand_in_reply("text", {}, None)


def test_reply_injected_judge_equivalent():
    """注入 judge → 与直调 judge 逐字等价（stand_in 模式行为零改动，S4）。"""
    from apps.service.judge import judge
    from base.gateway.gateway import reply
    pack = _ref1_pack()
    db = _ref1_db()
    try:
        for text in ("我要投诉", "我要退这个已拆封的商品", "我要退款",
                     "完全不相关的问法 xyz"):
            direct = judge(text, pack, db)
            via_reply = reply("req-t04-eq", "retail_demo_1",
                              {"gateway_mode": "rule_stand_in"}, text, pack, db,
                              judge_fn=judge)
            assert via_reply["status"] == direct["status"]
            assert via_reply["answer"] == direct["answer"]
            assert via_reply["intent"] == direct["intent"]
            assert via_reply["hits"] == direct["hits"]
            assert via_reply["mode"] == "rule_stand_in"
            assert via_reply["answer_source"] == "rule_stand_in"
    finally:
        db.close()


def test_stand_in_reply_injected_judge_equivalent():
    """stub 注入 judge → 返回与直调 judge 全等（dict 逐字段）。"""
    from apps.service.judge import judge
    from base.gateway.stub import stand_in_reply
    pack = _ref1_pack()
    db = _ref1_db()
    try:
        assert stand_in_reply("我要投诉", pack, db, judge_fn=judge) == \
            judge("我要投诉", pack, db)
        assert stand_in_reply("我要退款", pack, db, judge_fn=judge) == \
            judge("我要退款", pack, db)
    finally:
        db.close()


def test_base_zero_apps_imports():
    """grep 判据机器化（S4）：base/ 全部 .py 源码零 `from apps.service` 命中。"""
    import pathlib
    hits = [str(p) for p in sorted(pathlib.Path("base").rglob("*.py"))
            if "from apps.service" in p.read_text(encoding="utf-8")]
    assert hits == []
