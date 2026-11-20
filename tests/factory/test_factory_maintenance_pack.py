"""T02 maintenance pack 测试（specs/a-m4-2-ops-team-roi S1/design §2；TDD 先写先红）。

F-13 异构再证：工单域包=只加包与数据、控制面代码哈希不变（accept_scenepack 既有
检查零回归）；**无成本模型槽位**（异构=工单域不触 costing，成本域词不进本包——
0003"行业词进包机制进控制面"域隔离精神）；E6 错装拒载反题亲测（platform=service
副本 → LoadError）。

注册表=apps/factory/packs/registry.json（工厂自持，machining 行字面零 diff 守护）。
评测零干扰结构性判据（D-T02-1）：maintenance 包不入 factory_demo 租户 tenant_config
（pack_id 恒 machining_query）→ chat/评测路径零触碰；本文件断言租户配置不变。
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from base.packs.loader import LoadError, load_pack, resolve_pack_path  # noqa: E402
from tests.contract.base_schema import (  # noqa: E402
    INTENT_REQUIRED_KEYS,
    PACK_REQUIRED_KEYS,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACK_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "maintenance.json")
REGISTRY_PATH = os.path.join(REPO_ROOT, "apps", "factory", "packs", "registry.json")
FACTORY_REGISTRY_PATH = REGISTRY_PATH

# 成本域词（工单域不触 costing——0003 域隔离；出现在包文本=违例）
COST_DOMAIN_WORDS = ("成本", "报价", "费率", "单价", "价格", "快估", "利润", "税率")


def _pack():
    return load_pack(PACK_PATH, expect_platform="factory")


def test_maintenance_pack_loads_factory_platform():
    """S1：schema v1 校验通过、platform=factory、scenario=maintenance、
    pack_version=1.0.0、synthetic=true（铁律 1）。"""
    pack = _pack()
    assert pack["platform"] == "factory"
    assert pack["scenario"] == "maintenance"
    assert pack["pack_version"] == "1.0.0"
    assert pack["synthetic"] is True


def test_slots_complete():
    """S1：escalation/block/intents/fallback 槽位齐全（base_schema 唯一口径）。"""
    pack = _pack()
    missing = PACK_REQUIRED_KEYS - set(pack)
    assert not missing, f"maintenance 包缺必填槽位: {missing}"
    assert isinstance(pack["escalation_keywords"], list) and pack["escalation_keywords"]
    assert isinstance(pack["block_keywords"], list)
    assert pack["fallback_status"] == "unresolved"
    assert pack["fallback_answer"].strip()
    for intent in pack["intents"]:
        miss = INTENT_REQUIRED_KEYS - set(intent)
        assert not miss, f"intent {intent.get('name')!r} 缺槽位: {miss}"
    # S1 槽位语义：工单域三意图（故障查询/维修历史/工单进度）
    assert {i["name"] for i in pack["intents"]} == \
        {"fault_query", "repair_history", "workorder_progress"}


def test_no_cost_model_slot():
    """S1 异构判据：无成本模型槽位（工单域不触 costing）——cost_model 扩展点
    不声明、无费率/单价字段、包文本零成本域词（0003 域隔离）。"""
    pack = _pack()
    assert "cost_model" not in pack
    assert "extension_points" not in pack  # 工单域包不声明任何扩展点占位
    for bad in ("cost_model", "rates", "rate_card", "params", "pricing"):
        assert bad not in pack, bad
    for equip in pack["data"]["equipment"]:
        for key in equip:
            assert "rate" not in key.lower() and "费" not in key and "价" not in key, \
                f"设备行 {equip.get('equipment_id')} 含成本域字段 {key}"
    texts = [pack["escalation_answer"], pack["block_answer"],
             pack["fallback_answer"]] + [i["answer_template"] for i in pack["intents"]]
    for t in texts:
        for w in COST_DOMAIN_WORDS:
            assert w not in t, f"包文本含成本域词 {w!r}: {t[:40]}"


def test_equipment_seed_five():
    """design §2 种子：设备 5 台（equipment_id/name 合成 config，随包 data 槽）。"""
    pack = _pack()
    equip = pack["data"]["equipment"]
    assert len(equip) == 5
    ids = [e["equipment_id"] for e in equip]
    assert len(set(ids)) == 5 and all(e["name"].strip() for e in equip)


def test_e6_wrong_platform_rejected():
    """S1：E6 错装拒载反题亲测——platform=service 副本 → LoadError（消息含
    「platform 校验失败」契约短语，consumer_a 兼容口径）。"""
    pack = json.load(open(PACK_PATH, encoding="utf-8"))
    pack["platform"] = "service"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as tmp:
        json.dump(pack, tmp, ensure_ascii=False)
        bad_path = tmp.name
    try:
        try:
            load_pack(bad_path, expect_platform="factory")
        except LoadError as e:
            assert "platform 校验失败" in str(e)
        else:
            raise AssertionError("platform=service 的包未被拒载（E6 失效）")
    finally:
        os.unlink(bad_path)


def test_registry_registered_machining_unchanged():
    """S1：注册表登记 maintenance（工厂自持注册表）；machining 行字面零 diff
    守护（既有包行为零回归）。"""
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        registry = json.load(f)
    assert registry["maintenance"] == os.path.join("apps", "factory", "packs",
                                                   "maintenance.json")
    assert registry["machining_query"] == os.path.join("apps", "factory", "packs",
                                                       "machining_query.json")
    path = resolve_pack_path("maintenance", registry_path=FACTORY_REGISTRY_PATH)
    assert os.path.exists(path) and _pack()["scenario"] == "maintenance"


def test_control_plane_hash_unchanged():
    """S1 F-13 硬验收：新增包+数据后控制面哈希检查通过（check_control_plane
    manifest 全一致——代码零改动；registry/maintenance 行=T02 授权重算随任务）。"""
    r = subprocess.run([sys.executable, "scripts/check_control_plane.py"],
                       cwd=REPO_ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_factory_demo_pack_id_unchanged():
    """评测零干扰结构性判据（D-T02-1）：factory_demo/factory_demo_2 的 pack_id
    恒 machining_query——maintenance 包不进任何种子租户配置，chat/评测路径零触碰。"""
    from data.synthetic.seed import TENANT_CONFIG_DEFAULTS
    packs = {row[0]: row[6] for row in TENANT_CONFIG_DEFAULTS}
    assert packs["factory_demo"] == "machining_query"
    assert packs["factory_demo_2"] == "machining_query"
    assert "maintenance" not in set(packs.values())
