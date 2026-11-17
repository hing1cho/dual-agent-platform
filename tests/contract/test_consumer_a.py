"""假消费者 A（制造侧）契约测试（用例 13，D3）。

用 config-only 薄包 fixture（platform="manufacturing_config_only"）断言：
1. load_pack 对非 service platform 的包**拒载**（E6 机制反向覆盖）；
2. AUDIT_STEPS / ERROR_ENVELOPE schema 常量与 base_schema 一致（import 同源，防复制两套口径）。
薄包仅用于契约测试断言 platform 校验机制，**不构成 A 产品代码**（design §7）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from apps.service.judge import load_pack  # noqa: E402
from tests.contract import base_schema  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
THIN_PACK = os.path.join(REPO, "tests", "contract", "fixtures", "pack-service-thin.json")


def test_thin_pack_fixture_shape():
    """fixture 本身符合包 schema 槽位（platform 除外——它就是要被拒载的）。"""
    import json
    pack = json.load(open(THIN_PACK, encoding="utf-8"))
    missing = base_schema.PACK_REQUIRED_KEYS - set(pack)
    assert not missing, f"薄包缺必填槽位: {missing}"
    assert pack["platform"] == "manufacturing_config_only"


def test_load_pack_rejects_non_service_platform():
    """E6：load_pack 只认 platform=='service'，A 侧薄包必须被拒载（ValueError）。"""
    try:
        load_pack(THIN_PACK)
    except ValueError as e:
        assert "platform 校验失败" in str(e)
    else:
        raise AssertionError("非 service platform 的包未被拒载（E6 失效）")


def test_schema_constants_same_source():
    """A 侧消费同一契约口径：审计五例（含 denied）/错误包络/码表与 base_schema 同源。"""
    # C03（2026-11-15）：refund/sla_breach 两例登记，常量集合同步（加 step 合规）
    assert set(base_schema.AUDIT_STEPS) == {"received", "judged", "metered",
                                            "shadow_promoted",
                                            "responded", "denied", "refund",
                                            "sla_breach"}
    assert base_schema.AUDIT_STEPS["denied"] == {"error_code", "reason"}  # C02
    assert base_schema.ERROR_ENVELOPE["error"] == {"code", "message", "request_id"}
    assert len(base_schema.ERROR_CODES) == 8  # 契约 §2 八码
