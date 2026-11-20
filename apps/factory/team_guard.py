"""团队守卫校验器（A M4-2 T06 固化，specs/a-m4-2-ops-team-roi S4 检查⑦判据的
共享判定单点；tests/factory/test_factory_team_guard.py 与 scripts/accept_a4_2.py
检查⑦同源复用——判定逻辑只存一份，防测试与验收两套口径漂移）。

三判据（S4）：
①对拍=编排产出（factory_quote_layers 存储行）vs 独立 compute_layers 直调
（同输入：本体行+费率卡 v1.0 参数+询盘 qty+season/repeat 标志从 L3 inputs 回读）
**逐层全等+总价全等，误差 0**（A M4-1 双实现对拍先例同款方法）；
②快估不进签发=载荷零 quick 暗示字段（结构性排除守卫）；
③费率卡版本在位=版本==latest_published（bump 失效语义同源）。

纯函数/直读库形态；只依赖 apps/factory 既有消费面（零宿主域 import）。
"""
import json

from apps.factory.costing import compute_layers

QUICK_TRACK_KEYS = ("quick", "quick_estimate", "quick_tier",
                    "quick_estimate_cents_label")


def verify_no_quick_track(payload: dict) -> bool:
    """快估不进签发守卫：载荷顶层与五层行内零 quick 暗示字段。"""
    if any(k in payload for k in QUICK_TRACK_KEYS) and payload.get("quick") is not None:
        return False
    for key in QUICK_TRACK_KEYS:
        if key in payload:
            if key == "quick" and payload.get("quick") is None:
                continue  # 显式 null=声明无快估（合规判据允许形态）
            return False
    for layer in payload.get("layers") or []:
        text = json.dumps(layer, ensure_ascii=False).lower()
        if "quick" in text:
            return False
    return True


def verify_rate_card_current(version, latest_published_version) -> bool:
    """费率卡版本在位守卫（S7 bump 失效同源语义）。"""
    return version == latest_published_version


def verify_layers_match(db_path: str, quote_id: str) -> list:
    """对拍守卫（检查⑦固化入口）：同输入独立 compute_layers 重算 vs 存储逐层行
    +总价。返回不一致清单（空=误差 0）；报价不存在=KeyError（调用方处理）。"""
    from apps.factory.ratecard import RATE_CARD_V10_PARAMS
    conn = __import__("sqlite3").connect(db_path)
    try:
        qrow = conn.execute(
            "SELECT part_no, qty, rate_card_version, total_cents"
            " FROM factory_quotes WHERE id=?", (quote_id,)).fetchone()
        if qrow is None:
            raise KeyError(quote_id)
        part_no, qty, rc_version, total_cents = qrow
        part_row = conn.execute(
            "SELECT part_no, name, blank_l_mm, blank_w_mm, blank_h_mm,"
            " material_grade FROM factory_parts WHERE part_no=?",
            (part_no,)).fetchone()
        if part_row is None:
            return [{"quote_id": quote_id, "reason": "part_not_in_ontology"}]
        part = dict(zip(("part_no", "name", "blank_l_mm", "blank_w_mm",
                         "blank_h_mm", "material_grade"), part_row))
        route = [dict(zip(("seq", "name", "equipment_id", "minutes_per_piece",
                           "outsourced"), r)) for r in conn.execute(
            "SELECT seq, name, equipment_id, minutes_per_piece, outsourced"
            " FROM factory_processes WHERE part_no=? ORDER BY seq",
            (part_no,))]
        equip = {r[0]: {"equipment_id": r[0], "name": r[1],
                        "rate_cents_per_hour": r[2]} for r in conn.execute(
            "SELECT equipment_id, name, rate_cents_per_hour FROM factory_equipment")}
        mat = conn.execute(
            "SELECT grade, unit_price_cents_per_kg, density_g_cm3 FROM"
            " factory_materials WHERE grade=?",
            (part["material_grade"],)).fetchone()
        if mat is None or not route:
            return [{"quote_id": quote_id, "reason": "ontology_incomplete"}]
        material = dict(zip(("grade", "unit_price_cents_per_kg", "density_g_cm3"),
                            mat))
        l3 = conn.execute(
            "SELECT inputs FROM factory_quote_layers WHERE quote_id=? AND"
            " layer='L3'", (quote_id,)).fetchone()
        season_flag = repeat_flag = 0
        if l3 and l3[0]:
            l3_inputs = json.loads(l3[0])
            season_flag = int(l3_inputs.get("season_flag") or 0)
            repeat_flag = int(l3_inputs.get("repeat_flag") or 0)
        stored = {r[0]: r[1] for r in conn.execute(
            "SELECT layer, amount_cents FROM factory_quote_layers"
            " WHERE quote_id=? ORDER BY layer", (quote_id,)).fetchall()}
        rate_card = {"version": rc_version, "params": RATE_CARD_V10_PARAMS}
        result = compute_layers(part, route, equip, material, rate_card,
                                qty, season_flag, repeat_flag)
    finally:
        conn.close()
    mismatches = []
    for layer in result["layers"]:
        if stored.get(layer["layer"]) != layer["amount_cents"]:
            mismatches.append({"layer": layer["layer"],
                               "stored": stored.get(layer["layer"]),
                               "independent": layer["amount_cents"]})
    if sum(stored.values()) != result["total_cents"]:
        mismatches.append({"layer": "total", "stored": sum(stored.values()),
                           "independent": result["total_cents"]})
    return mismatches
