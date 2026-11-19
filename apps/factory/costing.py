"""五层成本引擎（A M4-1 T02，specs/a-m4-1-cpq specs.md S3/design §3；FR-A05）。

公式结构=specs S3 冻结的 Demo 合成口径（PRD-A §4.1 授权冻结——层名 L1–L5=材料/
加工/管理/利润/税 逐字引自 PRD-A §4.1，公式结构与舍入点=本 spec 冻结，不自行
"优化"；口径来源与诚实边界=PRD-A §4.1：对合成真值的重算一致性口径，非真实工厂
估算精度）。QuoteFlow【实跑】数字不在本引擎参考面（proposal 关键事实 2）。

  毛坯重量_g=(长+2×余量)×(宽+2×余量)×(高+2×余量)÷1000×密度
  L1 材料=cents(重量_g÷1000×单价_分/kg×(1+毛坯损耗))×数量   ← 单件舍入后再乘数量
  L2 加工=Σ_工序 cents(工时÷60×设备费率×数量÷良率×(1+外协管理 if 外协 else 1))
  L3 管理=cents((L1+L2)×管理费率×(1+季节上浮×season_flag−学习曲线×repeat_flag))
  L4 利润=cents((L1+L2+L3)×利润率)
  L5 税  =cents((L1+L2+L3+L4)×税率)；总价=五层之和

精确算术（design §3）：费率参数 JSON 字面量→Decimal(str(v))；尺寸/密度/工时列
TEXT→Decimal（浮点不入库）；**cents()=本模块头部唯一舍入点**（quantize
ROUND_HALF_UP；float 进位漂移零容忍——F1 L4=73710.5→73711 哨兵，测试承载）。
**引擎零硬编码费率**（design §3）：公式系数全部来自费率卡 params——参数改值=
费率卡对象操作，非代码变更。档位边界常量（S4 冻结）随 T03 单处集中于头部。

输入校验 fail closed（S3）：qty≤0/良率≤0/缺设备或材料/负尺寸→ValueError
（端点映射 422 E_VALIDATION）。时钟注入不涉（纯函数无时间语义）；process_card
KB 引用=调用方注入（纯函数不触库，refs.process_card=null=留空不猜——S8 下钻
字段的可空语义）。
"""
from decimal import Decimal, ROUND_HALF_UP

# 层名逐字（PRD-A §4.1：L1–L5=材料/加工/管理/利润/税，不本地改值）
LAYER_NAMES = (("L1", "材料"), ("L2", "加工"), ("L3", "管理"),
               ("L4", "利润"), ("L5", "税"))


def cents(x: Decimal) -> int:
    """唯一舍入点（design §3）：quantize ROUND_HALF_UP→int（整数分，契约 §4）。"""
    return int(Decimal(x).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _dec(v) -> Decimal:
    """JSON 字面量/TEXT 列→Decimal（str 转换防二进制漂移；design §3 逐字）。"""
    return Decimal(str(v))


def _params(rate_card: dict) -> dict:
    """费率卡 params→Decimal 字典（缺键=fail closed——零硬编码兜底）。"""
    raw = rate_card.get("params")
    if not isinstance(raw, dict):
        raise ValueError("费率卡 params 缺失（fail closed）")
    return {k: _dec(v) for k, v in raw.items()}


def compute_layers(part: dict, route: list, equipment_map: dict,
                   material, rate_card: dict, qty: int, season_flag: int,
                   repeat_flag: int, process_card_ref=None) -> dict:
    """五层成本试算（S3 主入口，纯函数可重放）。

    part=本体零件行（含密度透传列）；route=工序行列表（seq/name/equipment_id/
    minutes_per_piece/outsourced）；equipment_map=设备行字典；material=材料行
    （None=fail closed）；rate_card={"version","params"}；season_flag/repeat_flag
    ∈{0,1}（询盘月份∈{11,12}/同零件历史报价存在——调用方判定，S3 冻结语义）；
    process_card_ref=同零件 published 工艺卡 KB 引用（调用方解析，缺省 None）。
    返回 {"layers": [L1..L5], "total_cents": int}；每层 refs={rate_card_version,
    hours_source(L2=工序行标识+设备费率行列表，其余 None), process_card}。
    """
    if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        raise ValueError(f"数量非法（须为正整数）: {qty!r}")
    if material is None:
        raise ValueError("材料行缺失（fail closed）")
    p = _params(rate_card)
    if p["yield_rate"] <= 0:
        raise ValueError("良率非法（≤0）: fail closed")
    if not route:
        raise ValueError("工艺路线为空（fail closed）")
    density = _dec(material["density_g_cm3"])
    if density <= 0:
        raise ValueError("材料密度非法（≤0）: fail closed")

    # 毛坯重量与 L1 材料（单件舍入后再乘数量，S3 冻结次序）
    margin = p["margin_mm"]
    l_dim, w_dim, h_dim = (_dec(part["blank_l_mm"]), _dec(part["blank_w_mm"]),
                           _dec(part["blank_h_mm"]))
    if l_dim <= 0 or w_dim <= 0 or h_dim <= 0:
        raise ValueError(f"毛坯尺寸非法（负/零值）: {part['part_no']!r}")
    weight_g = (l_dim + 2 * margin) * (w_dim + 2 * margin) * \
        (h_dim + 2 * margin) / Decimal(1000) * density
    unit_price = material["unit_price_cents_per_kg"]
    if _dec(unit_price) <= 0:
        raise ValueError("材料单价非法（≤0）: fail closed")
    l1_unit = cents(weight_g / Decimal(1000) * _dec(unit_price)
                    * (Decimal(1) + p["blank_loss_rate"]))
    l1 = l1_unit * qty

    # L2 加工（Σ_工序：每工序项先 cents 再求和，S3 冻结次序）
    l2_items, l2_sources, l2 = [], [], 0
    for step in route:
        eid = step.get("equipment_id")
        equip = (equipment_map or {}).get(eid)
        if equip is None:
            raise ValueError(f"设备缺失: {eid!r}（fail closed）")
        minutes = _dec(step["minutes_per_piece"])
        if minutes <= 0:
            raise ValueError(f"工时非法（≤0）: {step!r}")
        rate = equip["rate_cents_per_hour"]
        outsourced = int(step.get("outsourced") or 0)
        factor = (Decimal(1) + p["outsource_overhead_rate"]) if outsourced \
            else Decimal(1)
        amount = cents(minutes / Decimal(60) * _dec(rate) * Decimal(qty)
                       / p["yield_rate"] * factor)
        l2 += amount
        l2_sources.append(
            f"seq={step['seq']} {step['name']}@{eid} rate={rate}分/时")
        l2_items.append({"seq": step["seq"], "name": step["name"],
                         "equipment_id": eid,
                         "minutes_per_piece": str(minutes),
                         "rate_cents_per_hour": rate, "outsourced": outsourced,
                         "amount_cents": amount})
    l1_inputs = {"blank_l_mm": str(l_dim), "blank_w_mm": str(w_dim),
                 "blank_h_mm": str(h_dim), "margin_mm": str(margin),
                 "density_g_cm3": str(density),
                 "unit_price_cents_per_kg": unit_price,
                 "blank_loss_rate": str(p["blank_loss_rate"]), "qty": qty,
                 "blank_weight_g": str(weight_g)}

    # L3 管理 / L4 利润 / L5 税（基数累进，单点舍入）
    season = 1 if season_flag else 0
    repeat = 1 if repeat_flag else 0
    l3 = cents((Decimal(l1) + Decimal(l2)) * p["overhead_rate"]
               * (Decimal(1) + p["season_uplift_rate"] * season
                  - p["learning_curve_rate"] * repeat))
    l4 = cents((Decimal(l1) + Decimal(l2) + Decimal(l3)) * p["profit_rate"])
    l5 = cents((Decimal(l1) + Decimal(l2) + Decimal(l3) + Decimal(l4))
               * p["tax_rate"])
    total = l1 + l2 + l3 + l4 + l5

    def _refs(hours_source):
        return {"rate_card_version": rate_card.get("version"),
                "hours_source": hours_source,
                "process_card": process_card_ref}

    layers = [
        {"layer": "L1", "name": "材料", "amount_cents": l1,
         "inputs": l1_inputs, "refs": _refs(None)},
        {"layer": "L2", "name": "加工", "amount_cents": l2,
         "inputs": {"items": l2_items, "yield_rate": str(p["yield_rate"]),
                    "qty": qty}, "refs": _refs(l2_sources)},
        {"layer": "L3", "name": "管理", "amount_cents": l3,
         "inputs": {"base_cents": l1 + l2,
                    "overhead_rate": str(p["overhead_rate"]),
                    "season_uplift_rate": str(p["season_uplift_rate"]),
                    "season_flag": season,
                    "learning_curve_rate": str(p["learning_curve_rate"]),
                    "repeat_flag": repeat},
         "refs": _refs(None)},
        {"layer": "L4", "name": "利润", "amount_cents": l4,
         "inputs": {"base_cents": l1 + l2 + l3,
                    "profit_rate": str(p["profit_rate"])},
         "refs": _refs(None)},
        {"layer": "L5", "name": "税", "amount_cents": l5,
         "inputs": {"base_cents": l1 + l2 + l3 + l4,
                    "tax_rate": str(p["tax_rate"])},
         "refs": _refs(None)},
    ]
    return {"layers": layers, "total_cents": total}
