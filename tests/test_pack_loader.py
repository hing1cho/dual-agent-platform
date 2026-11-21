"""T02 加载器测试（TDD：先写先红，specs.md S2）。

- loader.load_pack(path, expect_platform)：schema 校验→platform 校验（E6 错装拒载）→返回 pack dict。
- 违规抛 LoadError(load_path, field_path)，不降级不跳过。
- judge.load_pack 迁移为 loader 薄委托（签名不变）。
- 结构断言：judge.py / main.py 无 json.load 直读 pack 路径。
- retail 包迁移 v1.1.0：schema 合规 + 判定所需字段逐字保留（S5 零回归）。
"""
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")

from base.packs.loader import LoadError, load_pack  # noqa: E402
from base.packs.schema import validate_pack  # noqa: E402


def _write_pack(tmp_path, pack, name="bad.json"):
    p = tmp_path / name
    p.write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")
    return str(p)


def factory_pack_dict():
    # SEC1 T07（S8）：fallback 槽位=新必填（夹具对齐=加法；E6 断言语义不变——
    # 归属校验先于缺失槽位报错的既有优先级保持）
    return {
        "platform": "factory",
        "scenario": "demo_factory",
        "pack_version": "1.0.0",
        "synthetic": True,
        "escalation_keywords": ["停机"],
        "block_keywords": ["带电"],
        "intents": [{"name": "query", "keywords": ["查询"],
                     "answer_template": "查询模板（合成演示数据）"}],
        "fallback_answer": "这个问题我还答不上来（合成演示）。已记录，可转人工。",
        "fallback_status": "unresolved",
    }


# ---------- 正常加载 ----------

def test_load_pack_service_ok():
    pack = load_pack(PACK_PATH, expect_platform="service")
    assert pack["scenario"] == "retail_aftersales"
    assert pack["platform"] == "service"


def test_load_pack_expect_platform_explicit_match(tmp_path):
    """expect_platform 与包一致 → 正常返回（platform 校验语义可显式驱动）。"""
    p = _write_pack(tmp_path, factory_pack_dict())
    pack = load_pack(p, expect_platform="factory")
    assert pack["platform"] == "factory"


# ---------- E6 错装拒载 ----------

def test_factory_pack_rejected_on_service_path(tmp_path):
    """E6：factory 包被 service 加载路径请求 → LoadError，不降级不跳过。"""
    p = _write_pack(tmp_path, factory_pack_dict())
    try:
        load_pack(p, expect_platform="service")
        assert False, "应拒载"
    except LoadError as e:
        assert "platform" in e.field_path
        assert p in e.load_path


def test_schema_violation_raises_load_error(tmp_path):
    pack = factory_pack_dict()
    del pack["platform"]
    p = _write_pack(tmp_path, pack)
    try:
        load_pack(p, expect_platform="service")
        assert False, "schema 违规应拒载"
    except LoadError as e:
        assert "platform" in e.field_path


def test_malformed_json_raises_load_error(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text("{not json", encoding="utf-8")
    try:
        load_pack(str(p), expect_platform="service")
        assert False, "坏 JSON 应拒载"
    except LoadError as e:
        assert e.field_path


# ---------- judge.load_pack 薄委托（S2 迁移，签名不变） ----------

def test_judge_load_pack_delegates_to_loader(monkeypatch):
    """judge.load_pack 委托 base.packs.loader.load_pack（expect_platform=service）。"""
    import base.packs.loader as loader_mod
    import apps.service.judge as judge_mod
    called = {}
    sentinel = {"platform": "service", "scenario": "sentinel"}

    def fake(path, expect_platform="service"):
        called["path"] = path
        called["expect"] = expect_platform
        return sentinel

    # judge 以别名 _loader_load_pack 绑定 loader.load_pack（导入时绑定），
    # 委托断言 patch 该别名：被调即证明 judge.load_pack 走 loader 通道。
    assert judge_mod._loader_load_pack is loader_mod.load_pack
    monkeypatch.setattr(judge_mod, "_loader_load_pack", fake)
    assert judge_mod.load_pack("some/pack.json") is sentinel
    assert called == {"path": "some/pack.json", "expect": "service"}


def test_judge_load_pack_single_arg_signature():
    """签名不变（design §2）：调用方单参调用兼容。"""
    import inspect
    import apps.service.judge as judge_mod
    sig = inspect.signature(judge_mod.load_pack)
    assert [p for p, v in sig.parameters.items()
            if v.default is inspect.Parameter.empty] == ["path"]


# ---------- 结构断言：无 json.load 直读 pack（S2） ----------

def test_no_json_load_direct_pack_read_in_judge_and_main():
    for rel in ("apps/service/judge.py", "apps/service/main.py"):
        src = open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()
        assert "json.load(" not in src, f"{rel} 存在 json.load 直读"


# ---------- retail 包版本（v1.1.0 迁移语义零变更；v1.2.0=M3 补充任务包 T01
# D9 接线：refund 模板去桩句+话术分支字段，授权链=CHANGE-PLAN-M3-ADJ-v1 C04） ----------

def test_retail_pack_migrated_v110():
    with open(PACK_PATH, encoding="utf-8") as f:
        pack = json.load(f)
    assert pack["pack_version"] == "1.2.0"
    ok, err = validate_pack(pack)
    assert ok, err


def test_retail_pack_judge_required_fields_verbatim():
    """判定所需字段逐字保留（迁移只加 schema 字段，不动 intents/话术）。"""
    with open(PACK_PATH, encoding="utf-8") as f:
        pack = json.load(f)
    assert pack["escalation_keywords"] == ["投诉", "人工", "升级", "差评"]
    assert pack["block_keywords"] == ["拆封", "已使用", "已激活"]
    assert [i["name"] for i in pack["intents"]] == ["refund", "logistics", "product"]
    assert pack["fallback_status"] == "unresolved"
