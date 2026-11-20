"""CPQ 语料装载层（A M4-1 T11 自纠拆分：seed.py 超 check_health files_over_400
上限——仓库健康规则不削弱，纯装载面独立成模块，eval_factory_metrics 先例）。

承载 gen_factory_cpq_data.py 产物（data/factory/cpq/，入 git diff=0）→租户库
装载（本体四表+历史报价 20+逐层 100+询盘 10 每租户）；seed.py seed_factory_
tenant 循环调用。**入库零改写**（数字=生成器内嵌独立算式真值）；synthetic=1
（铁律 1）；refs/inputs JSON 文本透传（可重算输入集，契约 §4 整数分纪律延伸）。
"""
import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# A M4-1 T04：CPQ 语料目录（gen_factory_cpq_data.py 产物，入 git diff=0）
CPQ_CORPUS_DIR = os.path.join(REPO_ROOT, "data", "factory", "cpq")


def load_cpq_corpus(conn, tenant_id: str) -> None:
    """CPQ 语料装载（specs/a-m4-1-cpq S2/design §7）：本体四表+历史报价 20+
    逐层行 100+询盘 10（每租户；数字=生成器内嵌独立算式真值，入库零改写）。

    幂等前提=库先删后建（seed_factory_tenant 同源）；synthetic=1（铁律 1）；
    refs/inputs JSON 文本透传（可重算输入集，契约 §4 整数分纪律延伸）。
    """
    path = os.path.join(CPQ_CORPUS_DIR, f"{tenant_id}.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    conn.executemany(
        "INSERT INTO factory_parts(tenant_id, part_no, name, blank_l_mm,"
        " blank_w_mm, blank_h_mm, material_grade, drawing_no, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,1)",
        [(tenant_id, p["part_no"], p["name"], p["blank_l_mm"], p["blank_w_mm"],
          p["blank_h_mm"], p["material_grade"], p["drawing_no"])
         for p in data["parts"]])
    conn.executemany(
        "INSERT INTO factory_processes(tenant_id, part_no, seq, name,"
        " equipment_id, minutes_per_piece, outsourced, synthetic)"
        " VALUES(?,?,?,?,?,?,?,1)",
        [(tenant_id, pr["part_no"], pr["seq"], pr["name"], pr["equipment_id"],
          pr["minutes_per_piece"], pr["outsourced"]) for pr in data["processes"]])
    conn.executemany(
        "INSERT INTO factory_equipment(tenant_id, equipment_id, name,"
        " rate_cents_per_hour, synthetic) VALUES(?,?,?,?,1)",
        [(tenant_id, e["equipment_id"], e["name"], e["rate_cents_per_hour"])
         for e in data["equipment"]])
    conn.executemany(
        "INSERT INTO factory_materials(tenant_id, grade,"
        " unit_price_cents_per_kg, density_g_cm3, synthetic)"
        " VALUES(?,?,?,?,1)",
        [(tenant_id, m["grade"], m["unit_price_cents_per_kg"],
          m["density_g_cm3"]) for m in data["materials"]])
    conn.executemany(
        "INSERT INTO factory_quotes(id, tenant_id, inquiry_id, part_no, qty,"
        " status, rate_card_version, total_cents, created_by, created_at,"
        " issued_by, issued_at, signature, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
        [(q["id"], tenant_id, q["inquiry_id"], q["part_no"], q["qty"],
          q["status"], q["rate_card_version"], q["total_cents"],
          q["created_by"], q["created_at"], q["issued_by"], q["issued_at"],
          q["signature"]) for q in data["quotes"]])
    conn.executemany(
        "INSERT INTO factory_quote_layers(quote_id, tenant_id, layer, name,"
        " amount_cents, inputs, refs, synthetic) VALUES(?,?,?,?,?,?,?,1)",
        [(q["id"], tenant_id, l["layer"], l["name"], l["amount_cents"],
          json.dumps(l["inputs"], ensure_ascii=False, sort_keys=True),
          json.dumps(l["refs"], ensure_ascii=False, sort_keys=True))
         for q in data["quotes"] for l in q["layers"]])
    conn.executemany(
        "INSERT INTO factory_inquiries(id, tenant_id, part_no, qty,"
        " requirements, status, created_by, created_at, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,1)",
        [(i["id"], tenant_id, i["part_no"], i["qty"], i["requirements"],
          i["status"], i["created_by"], i["created_at"])
         for i in data["inquiries"]])


