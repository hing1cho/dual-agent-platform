"""T04 CPQ 生成器测试（specs/a-m4-1-cpq specs.md S2/design §7；TDD 先写先红）。

- 两次运行 diff=0（seed=20261120；生成器零 RNG=静态本体表+内嵌独立算式，
  结构性确定）+已提交语料==再生成（data/factory/cpq/ 入 git）；
- **数量逐 ID 点数 40/20**（0013 课一：不凭类别直觉——逐 ID 枚举连续序号断言，
  历史报价 40=20/租户、询盘 20=10/租户）；
- 本体行数 manifest 对账（parts≥6 含 TK-2026-0001/0002/设备≥4/材料≥4）；
- **历史报价独立真值算式 vs 引擎重算逐层全等**（双实现对拍=judge_lite 先例；
  40 条逐条：DB 装载行+费率卡 v1.0 参数→compute_layers→逐层+总价==存储真值；
  D-T06-1"同源恒真假绿"教训预防=生成器不 import 引擎，grep 判据承载）；
- 应拒单 part_no 不在本体/难档单构成（磨削或外协或工序>3）；
- manifest synthetic:true+seed 指针；种子装载后 DB 行数/状态/签名在位。
"""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from data.synthetic.seed import main as seed_main  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN = os.path.join(REPO, "scripts", "gen_factory_cpq_data.py")
CORPUS_DIR = os.path.join(REPO, "data", "factory", "cpq")
TENANTS = ("factory_demo", "factory_demo_2")
QUOTE_TOTAL, INQ_TOTAL = 40, 20  # S2 冻结数量（20/10 每租户）


def _run_gen(out_dir):
    r = subprocess.run([sys.executable, GEN, "--out", out_dir],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-500:]
    return sorted(os.listdir(out_dir))


def _load(name):
    with open(os.path.join(CORPUS_DIR, name), encoding="utf-8") as f:
        return json.load(f)


# ---------- 两次 diff=0 + 提交语料==再生成 ----------


def test_two_runs_byte_identical(tmp_path):
    d1, d2 = os.path.join(str(tmp_path), "r1"), os.path.join(str(tmp_path), "r2")
    files1 = _run_gen(d1)
    files2 = _run_gen(d2)
    assert files1 == files2
    for name in files1:
        with open(os.path.join(d1, name), "rb") as f1, \
                open(os.path.join(d2, name), "rb") as f2:
            assert f1.read() == f2.read(), name


def test_committed_corpus_matches_regeneration(tmp_path):
    files = _run_gen(str(tmp_path))
    assert "manifest.json" in files
    for name in files:
        with open(os.path.join(tmp_path, name), "rb") as f_new, \
                open(os.path.join(CORPUS_DIR, name), "rb") as f_committed:
            assert f_new.read() == f_committed.read(), name


# ---------- 数量逐 ID 点数 40/20（0013 课一） ----------


def test_quote_and_inquiry_counts_by_id_enumeration():
    all_qids, all_iids = [], []
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        qids = sorted(q["id"] for q in data["quotes"])
        iids = sorted(i["id"] for i in data["inquiries"])
        assert len(qids) == 20, tenant   # 20/租户
        assert len(iids) == 10, tenant   # 10/租户
        no = "0" if tenant == "factory_demo" else "2"
        assert qids == [f"Q-{no}-{k:04d}" for k in range(1, 21)], tenant  # 连续序号
        assert iids == [f"INQ-{no}-{k:04d}" for k in range(1, 11)], tenant
        all_qids += qids
        all_iids += iids
    assert len(all_qids) == QUOTE_TOTAL == len(set(all_qids))  # 逐 ID 点数 40
    assert len(all_iids) == INQ_TOTAL == len(set(all_iids))    # 逐 ID 点数 20


def test_ontology_counts_reconcile_manifest():
    manifest = _load("manifest.json")
    assert manifest["synthetic"] is True and manifest["seed"] == 20261120
    assert manifest["totals"]["quotes"] == 40 and manifest["totals"]["inquiries"] == 20
    assert manifest["seed_pointer"]  # seed.py 装载函数指针在场
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        declared = manifest["tenants"][tenant]
        assert declared["parts"] == len(data["parts"]) >= 6
        assert declared["equipment"] == len(data["equipment"]) >= 4
        assert declared["materials"] == len(data["materials"]) >= 4
        assert declared["processes"] == len(data["processes"])
        assert declared["quotes"] == 20 and declared["inquiries"] == 10
        part_nos = {p["part_no"] for p in data["parts"]}
        assert {"TK-2026-0001", "TK-2026-0002"} <= part_nos  # A M2 工艺卡对齐
        assert all(p["synthetic"] == 1 for p in data["parts"])


def test_processes_include_grinding_and_outsourced_samples():
    """S2：工序含外协与磨削样本（每租户至少各 1）。"""
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        assert any("磨削" in p["name"] for p in data["processes"]), tenant
        assert any(p["outsourced"] == 1 for p in data["processes"]), tenant


# ---------- 双实现对拍：独立真值算式 vs 引擎重算（40 条逐层全等） ----------


def test_generator_does_not_import_engine():
    src = open(GEN, encoding="utf-8").read()
    assert "from apps.factory.costing" not in src
    assert "import costing" not in src
    assert "from apps.factory import costing" not in src


def test_all_40_quotes_engine_recompute_layer_equal():
    """40 条历史报价：本体行+费率卡 v1.0（ratecard 常量）→引擎重算→逐层+总价
    ==存储真值（独立算式双实现对拍；season/repeat 读存储 L3 inputs）。"""
    from apps.factory.costing import compute_layers
    from apps.factory.ratecard import RATE_CARD_V10_PARAMS
    rate_card = {"version": "v1.0", "params": RATE_CARD_V10_PARAMS}
    checked = 0
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        parts = {p["part_no"]: p for p in data["parts"]}
        equip = {e["equipment_id"]: e for e in data["equipment"]}
        materials = {m["grade"]: m for m in data["materials"]}
        proc_by_part = {}
        for pr in data["processes"]:
            proc_by_part.setdefault(pr["part_no"], []).append(pr)
        for q in data["quotes"]:
            part = parts[q["part_no"]]
            route = proc_by_part[q["part_no"]]
            material = materials[part["material_grade"]]
            stored_layers = {l["layer"]: l for l in q["layers"]}
            season = stored_layers["L3"]["inputs"]["season_flag"]
            repeat = stored_layers["L3"]["inputs"]["repeat_flag"]
            result = compute_layers(part, route, equip, material, rate_card,
                                    q["qty"], season, repeat)
            for eng, layer_id in zip(result["layers"], ("L1", "L2", "L3", "L4", "L5")):
                assert eng["amount_cents"] == stored_layers[layer_id]["amount_cents"], \
                    f"{q['id']} {layer_id}"
            assert result["total_cents"] == q["total_cents"], q["id"]
            checked += 1
    assert checked == QUOTE_TOTAL


def test_quote_signature_stored_hex64():
    """历史报价签名在位（64 hex）——S7 bump 失效验签的存储前提。"""
    import re
    for tenant in TENANTS:
        for q in _load(f"{tenant}.json")["quotes"]:
            assert q["status"] == "issued" and q["rate_card_version"] == "v1.0"
            assert re.fullmatch(r"[0-9a-f]{64}", q["signature"]), q["id"]


# ---------- 应拒单/难档单构成 ----------


def test_refusal_inquiries_part_not_in_ontology():
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        part_nos = {p["part_no"] for p in data["parts"]}
        refused = [i for i in data["inquiries"] if i["part_no"] not in part_nos]
        assert len(refused) >= 2, tenant  # 应拒单在册（询盘有效，报价环节拒答）
        assert all(i["part_no"].startswith("TK-2026-9") for i in refused)


def test_hard_tier_inquiries_present():
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        hard_parts = set()
        for pr in data["processes"]:
            if "磨削" in pr["name"] or pr["outsourced"] == 1:
                hard_parts.add(pr["part_no"])
        proc_count = {}
        for pr in data["processes"]:
            proc_count[pr["part_no"]] = proc_count.get(pr["part_no"], 0) + 1
        hard_parts |= {p for p, n in proc_count.items() if n > 3}
        hard_inq = [i for i in data["inquiries"] if i["part_no"] in hard_parts]
        assert hard_inq, tenant  # 难档单在册（快估 refused 的亲测载体）


# ---------- 种子装载（seed.py 接线入库） ----------


def _db_tables(tmp_path, tenant):
    return sqlite3.connect(os.path.join(str(tmp_path), f"{tenant}.db"))


def test_seed_loads_corpus_rows(tmp_path, monkeypatch):
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    for tenant in TENANTS:
        data = _load(f"{tenant}.json")
        conn = _db_tables(tmp_path, tenant)
        try:
            assert conn.execute("SELECT COUNT(*) FROM factory_parts"
                                ).fetchone()[0] == len(data["parts"])
            assert conn.execute("SELECT COUNT(*) FROM factory_processes"
                                ).fetchone()[0] == len(data["processes"])
            assert conn.execute("SELECT COUNT(*) FROM factory_quotes"
                                ).fetchone()[0] == 20
            assert conn.execute("SELECT COUNT(*) FROM factory_quote_layers"
                                ).fetchone()[0] == 100  # 20 报价×5 层
            assert conn.execute("SELECT COUNT(*) FROM factory_inquiries"
                                ).fetchone()[0] == 10
            assert conn.execute("SELECT COUNT(*) FROM factory_quotes WHERE"
                                " status='issued' AND synthetic=1"
                                ).fetchone()[0] == 20
            row = conn.execute("SELECT tenant_id, rate_card_version, total_cents"
                               " FROM factory_quotes ORDER BY id LIMIT 1"
                               ).fetchone()
            assert row[0] == tenant and row[1] == "v1.0" and row[2] > 0
            layer = conn.execute("SELECT inputs, refs FROM factory_quote_layers"
                                 " WHERE layer='L1' ORDER BY quote_id LIMIT 1"
                                 ).fetchone()
            assert "blank_weight_g" in json.loads(layer[0])   # inputs 可重算输入集
            assert json.loads(layer[1])["rate_card_version"] == "v1.0"  # refs
        finally:
            conn.close()
