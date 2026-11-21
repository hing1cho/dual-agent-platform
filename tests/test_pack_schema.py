"""T01 pack schema v1 校验器测试（TDD：先写先红，specs.md S1）。

正/负样本 ≥3：正样本=完整包（含可选扩展点透传）可载；
负样本=缺 platform / pack_version 非语义版本 / intents 缺 answer_template → 拒载并报首个违例字段。
validate_pack 为纯函数：(ok, first_error)；不抛异常（LoadError 由 loader 层抛，T02）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.packs.schema import validate_pack  # noqa: E402


def valid_pack():
    """最小合规包（标准槽位齐全；合成演示数据）。"""
    return {
        "platform": "service",
        "scenario": "demo_scenario",
        "pack_version": "1.0.0",
        "synthetic": True,
        "escalation_keywords": ["人工"],
        "block_keywords": ["已激活"],
        "intents": [
            {"name": "warranty", "keywords": ["保修"],
             "answer_template": "保修查询模板（合成演示数据）"}
        ],
        # SEC1 T07（S8）：fallback 槽位=新必填（夹具对齐=加法，既有断言零放宽）
        "fallback_answer": "这个问题我还答不上来（合成演示）。已记录，可转人工。",
        "fallback_status": "unresolved",
    }


# ---------- 正样本（≥3） ----------

def test_valid_minimal_pack_ok():
    ok, err = validate_pack(valid_pack())
    assert ok, err
    assert err is None


def test_valid_pack_with_optional_slots_ok():
    """可选槽位：合规词表 / 评测集指针 / 扩展点占位（S6 占位透传）。"""
    pack = valid_pack()
    pack["compliance_words"] = ["假一赔十"]
    pack["eval_set_ref"] = "data/synthetic/digital3c_seed.json"
    pack["extension_points"] = {
        "documents_adapter": None,
        "cost_model": None,
        "approval_chain": None,
    }
    ok, err = validate_pack(pack)
    assert ok, err


def test_valid_factory_platform_ok():
    """platform 枚举允许 factory（A 侧包由 A-S2 提供，schema 不预设单产品）。"""
    pack = valid_pack()
    pack["platform"] = "factory"
    ok, err = validate_pack(pack)
    assert ok, err


# ---------- 负样本（≥3）：任一缺失/类型错 → 拒载并报首个违例字段 ----------

def test_missing_platform_rejected_with_field_path():
    pack = valid_pack()
    del pack["platform"]
    ok, err = validate_pack(pack)
    assert not ok
    assert "platform" in err


def test_bad_semver_rejected():
    pack = valid_pack()
    pack["pack_version"] = "v1"  # 非语义版本（design §1 正则）
    ok, err = validate_pack(pack)
    assert not ok
    assert "pack_version" in err


def test_intent_missing_answer_template_rejected():
    pack = valid_pack()
    del pack["intents"][0]["answer_template"]
    ok, err = validate_pack(pack)
    assert not ok
    assert "intents" in err and "answer_template" in err


def test_synthetic_false_rejected():
    """合成标注强制（铁律 1）：synthetic 必须 true。"""
    pack = valid_pack()
    pack["synthetic"] = False
    ok, err = validate_pack(pack)
    assert not ok
    assert "synthetic" in err


def test_escalation_keywords_type_error_rejected():
    pack = valid_pack()
    pack["escalation_keywords"] = "人工"  # 类型错：须为 list[str]
    ok, err = validate_pack(pack)
    assert not ok
    assert "escalation_keywords" in err


def test_first_error_reported_not_all():
    """报首个违例字段（specs.md S1）：多错并存时 err 只含首个违例。"""
    pack = valid_pack()
    del pack["platform"]
    del pack["scenario"]
    ok, err = validate_pack(pack)
    assert not ok
    assert "platform" in err and "scenario" not in err
