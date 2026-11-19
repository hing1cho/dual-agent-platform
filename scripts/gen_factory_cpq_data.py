#!/usr/bin/env python3
"""CPQ 语料生成器（A M4-1 T04，specs/a-m4-1-cpq specs.md S2/design §7；FR-A05/附件 D §2）。

seed=20261120；输出 data/factory/cpq/（本体 JSON+历史报价+询盘+manifest），
seed.py _load_cpq_corpus 接线入库（每租户分库）。**生成器内嵌独立五层算式**
（specs S3 逐字公式，零 import apps.factory.costing——judge_lite 同构对拍先例；
D-T06-1"同源恒真假绿"教训预防）：历史报价 40（20/租户）逐层金额=本算式计算并
存储为合成成本真值，验收=引擎重算 vs 存储真值逐层误差 0（tests/factory/
test_factory_cpq_gen.py 40 条逐条）。

数字来源纪律（FR-A05/附件 D §2）：全部数字=本文件手工本体表+独立算式机械计算，
**不得模型生成**；QuoteFlow【实跑】数字不在参考面（PRD-A §4.1 诚实边界）。
本体=静态手工表（零 RNG——两次 diff=0 结构性成立；"非镜像"=双租户费率/尺寸/
工时全部差异化手值）。数量逐 ID 点数（0013 课一）：报价 40（20/租户，Q-<租户号>
-<4位序> 连续）、询盘 20（10/租户），manifest 声明+测试逐 ID 枚举断言双承。

独立算式对拍证据链（第三重=手算 fixture 三组，tests/factory/test_factory_costing.py）：
  生成器独立算式（本文件）↔ 引擎 apps/factory/costing.py（spec S3 同源两实现）
仅标准库；零网络出站（check_network 白名单登记=变更单⑥：socket/urllib 零使用，
纯文件写出——如扫描命中样板再登记，EXECUTION-NOTES T04 复核）。
"""
import argparse
import hashlib
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

SEED = 20261120
DEFAULT_OUT = os.path.join("data", "factory", "cpq")

# 费率卡 v1.0 参数（PRD-A §4.1 逐字 10 项——与 ratecard.py 同值独立字面量；
# 报价签发于 v1.0，S2）
RATE_V10 = {
    "overhead_rate": "0.12", "profit_rate": "0.25", "tax_rate": "0.13",
    "yield_rate": "0.98", "blank_loss_rate": "0.05", "margin_mm": "3",
    "outsource_overhead_rate": "0.08", "season_uplift_rate": "0.15",
    "learning_curve_rate": "0.05", "quick_estimate_factor": "2.5",
}
RATE_VERSION = "v1.0"
SEASON_MONTHS = frozenset({11, 12})  # 询盘月份旺季集（S3 冻结）

LAYER_NAMES = (("L1", "材料"), ("L2", "加工"), ("L3", "管理"),
               ("L4", "利润"), ("L5", "税"))

# ============ 本体静态手工表（双租户差异化手值——非镜像） ============

TENANT_ONTOLOGY = {
    "factory_demo": {
        "tenant_no": "0",
        "equipment": [
            {"equipment_id": "M1", "name": "车床 1", "rate_cents_per_hour": 30000},
            {"equipment_id": "M2", "name": "检具", "rate_cents_per_hour": 15000},
            {"equipment_id": "M3", "name": "加工中心", "rate_cents_per_hour": 45000},
            {"equipment_id": "G1", "name": "外协磨床", "rate_cents_per_hour": 45000},
        ],
        "materials": [
            {"grade": "45钢", "unit_price_cents_per_kg": 800, "density_g_cm3": "7.85"},
            {"grade": "40Cr", "unit_price_cents_per_kg": 950, "density_g_cm3": "7.85"},
            {"grade": "20钢", "unit_price_cents_per_kg": 600, "density_g_cm3": "7.85"},
            {"grade": "6061", "unit_price_cents_per_kg": 2000, "density_g_cm3": "2.70"},
        ],
        "parts": [
            {"part_no": "TK-2026-0001", "name": "演示法兰", "blank_l_mm": "100",
             "blank_w_mm": "80", "blank_h_mm": "50", "material_grade": "45钢",
             "drawing_no": "DWG-F-001", "route": [
                 {"seq": 1, "name": "车削", "equipment_id": "M1",
                  "minutes_per_piece": "40", "outsourced": 0},
                 {"seq": 2, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0002", "name": "演示轴套", "blank_l_mm": "60",
             "blank_w_mm": "60", "blank_h_mm": "80", "material_grade": "40Cr",
             "drawing_no": "DWG-F-002", "route": [
                 {"seq": 1, "name": "下料", "equipment_id": "M1",
                  "minutes_per_piece": "15", "outsourced": 0},
                 {"seq": 2, "name": "车削", "equipment_id": "M1",
                  "minutes_per_piece": "30", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0003", "name": "演示齿轮坯", "blank_l_mm": "120",
             "blank_w_mm": "120", "blank_h_mm": "90", "material_grade": "20钢",
             "drawing_no": "DWG-F-003", "route": [
                 {"seq": 1, "name": "锻造", "equipment_id": "M3",
                  "minutes_per_piece": "35", "outsourced": 0},
                 {"seq": 2, "name": "正火", "equipment_id": "M3",
                  "minutes_per_piece": "25", "outsourced": 0},
                 {"seq": 3, "name": "车削", "equipment_id": "M1",
                  "minutes_per_piece": "30", "outsourced": 0},
                 {"seq": 4, "name": "磨削", "equipment_id": "G1",
                  "minutes_per_piece": "20", "outsourced": 0},
                 {"seq": 5, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0004", "name": "演示支架", "blank_l_mm": "150",
             "blank_w_mm": "100", "blank_h_mm": "60", "material_grade": "45钢",
             "drawing_no": "DWG-F-004", "route": [
                 {"seq": 1, "name": "铣削", "equipment_id": "M3",
                  "minutes_per_piece": "45", "outsourced": 0},
                 {"seq": 2, "name": "钻孔", "equipment_id": "M3",
                  "minutes_per_piece": "20", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0005", "name": "演示箱体", "blank_l_mm": "200",
             "blank_w_mm": "150", "blank_h_mm": "100", "material_grade": "6061",
             "drawing_no": "DWG-F-005", "route": [
                 {"seq": 1, "name": "铣削", "equipment_id": "M3",
                  "minutes_per_piece": "60", "outsourced": 0},
                 {"seq": 2, "name": "磨削", "equipment_id": "G1",
                  "minutes_per_piece": "30", "outsourced": 1},
                 {"seq": 3, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "12", "outsourced": 0}]},
            {"part_no": "TK-2026-0006", "name": "演示销轴", "blank_l_mm": "40",
             "blank_w_mm": "40", "blank_h_mm": "120", "material_grade": "40Cr",
             "drawing_no": "DWG-F-006", "route": [
                 {"seq": 1, "name": "车削", "equipment_id": "M1",
                  "minutes_per_piece": "25", "outsourced": 0},
                 {"seq": 2, "name": "磨削", "equipment_id": "G1",
                  "minutes_per_piece": "15", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "M2",
                  "minutes_per_piece": "8", "outsourced": 0}]},
        ],
    },
    "factory_demo_2": {
        "tenant_no": "2",
        "equipment": [
            {"equipment_id": "N1", "name": "数控车床", "rate_cents_per_hour": 28000},
            {"equipment_id": "N2", "name": "检具 2", "rate_cents_per_hour": 12000},
            {"equipment_id": "N3", "name": "五轴中心", "rate_cents_per_hour": 52000},
            {"equipment_id": "W1", "name": "外协磨床 2", "rate_cents_per_hour": 40000},
        ],
        "materials": [
            {"grade": "45钢", "unit_price_cents_per_kg": 850, "density_g_cm3": "7.85"},
            {"grade": "40Cr", "unit_price_cents_per_kg": 900, "density_g_cm3": "7.85"},
            {"grade": "2A12", "unit_price_cents_per_kg": 2200, "density_g_cm3": "2.78"},
            {"grade": "HT250", "unit_price_cents_per_kg": 500, "density_g_cm3": "7.20"},
        ],
        "parts": [
            {"part_no": "TK-2026-0001", "name": "演示法兰", "blank_l_mm": "110",
             "blank_w_mm": "85", "blank_h_mm": "55", "material_grade": "45钢",
             "drawing_no": "DWG-G-001", "route": [
                 {"seq": 1, "name": "车削", "equipment_id": "N1",
                  "minutes_per_piece": "35", "outsourced": 0},
                 {"seq": 2, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "12", "outsourced": 0}]},
            {"part_no": "TK-2026-0002", "name": "演示轴套", "blank_l_mm": "65",
             "blank_w_mm": "65", "blank_h_mm": "75", "material_grade": "40Cr",
             "drawing_no": "DWG-G-002", "route": [
                 {"seq": 1, "name": "下料", "equipment_id": "N1",
                  "minutes_per_piece": "12", "outsourced": 0},
                 {"seq": 2, "name": "车削", "equipment_id": "N1",
                  "minutes_per_piece": "28", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0003", "name": "演示齿轮坯", "blank_l_mm": "125",
             "blank_w_mm": "125", "blank_h_mm": "85", "material_grade": "2A12",
             "drawing_no": "DWG-G-003", "route": [
                 {"seq": 1, "name": "锻造", "equipment_id": "N3",
                  "minutes_per_piece": "30", "outsourced": 0},
                 {"seq": 2, "name": "正火", "equipment_id": "N3",
                  "minutes_per_piece": "22", "outsourced": 0},
                 {"seq": 3, "name": "车削", "equipment_id": "N1",
                  "minutes_per_piece": "26", "outsourced": 0},
                 {"seq": 4, "name": "磨削", "equipment_id": "W1",
                  "minutes_per_piece": "18", "outsourced": 0},
                 {"seq": 5, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "10", "outsourced": 0}]},
            {"part_no": "TK-2026-0004", "name": "演示支架", "blank_l_mm": "160",
             "blank_w_mm": "105", "blank_h_mm": "62", "material_grade": "HT250",
             "drawing_no": "DWG-G-004", "route": [
                 {"seq": 1, "name": "铣削", "equipment_id": "N3",
                  "minutes_per_piece": "40", "outsourced": 0},
                 {"seq": 2, "name": "钻孔", "equipment_id": "N3",
                  "minutes_per_piece": "18", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "9", "outsourced": 0}]},
            {"part_no": "TK-2026-0007", "name": "演示基板", "blank_l_mm": "180",
             "blank_w_mm": "140", "blank_h_mm": "70", "material_grade": "2A12",
             "drawing_no": "DWG-G-007", "route": [
                 {"seq": 1, "name": "铣削", "equipment_id": "N3",
                  "minutes_per_piece": "55", "outsourced": 0},
                 {"seq": 2, "name": "磨削", "equipment_id": "W1",
                  "minutes_per_piece": "25", "outsourced": 1},
                 {"seq": 3, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "11", "outsourced": 0}]},
            {"part_no": "TK-2026-0008", "name": "演示衬套", "blank_l_mm": "45",
             "blank_w_mm": "45", "blank_h_mm": "110", "material_grade": "HT250",
             "drawing_no": "DWG-G-008", "route": [
                 {"seq": 1, "name": "车削", "equipment_id": "N1",
                  "minutes_per_piece": "20", "outsourced": 0},
                 {"seq": 2, "name": "磨削", "equipment_id": "W1",
                  "minutes_per_piece": "12", "outsourced": 0},
                 {"seq": 3, "name": "检验", "equipment_id": "N2",
                  "minutes_per_piece": "7", "outsourced": 0}]},
        ],
    },
}

# 历史报价单规格（20/租户）：(part_no, qty, date)；season=月份∈{11,12}、
# repeat=同零件存在更早历史报价（按 date 升序派生，S3 冻结语义）
QUOTE_SPECS = {
    "factory_demo": [
        ("TK-2026-0001", 10, "2026-03-10"), ("TK-2026-0001", 20, "2026-04-15"),
        ("TK-2026-0001", 15, "2026-11-05"), ("TK-2026-0002", 80, "2026-03-22"),
        ("TK-2026-0002", 60, "2026-05-11"), ("TK-2026-0003", 30, "2026-04-02"),
        ("TK-2026-0003", 25, "2026-06-18"), ("TK-2026-0003", 40, "2026-11-12"),
        ("TK-2026-0004", 50, "2026-05-20"), ("TK-2026-0004", 70, "2026-07-08"),
        ("TK-2026-0004", 65, "2026-08-19"), ("TK-2026-0005", 12, "2026-06-30"),
        ("TK-2026-0005", 8, "2026-09-09"), ("TK-2026-0005", 10, "2026-11-18"),
        ("TK-2026-0006", 100, "2026-07-15"), ("TK-2026-0006", 90, "2026-08-26"),
        ("TK-2026-0006", 120, "2026-09-17"), ("TK-2026-0002", 40, "2026-10-15"),
        ("TK-2026-0001", 25, "2026-10-09"), ("TK-2026-0003", 18, "2026-10-28"),
    ],
    "factory_demo_2": [
        ("TK-2026-0001", 30, "2026-03-18"), ("TK-2026-0001", 45, "2026-05-06"),
        ("TK-2026-0001", 22, "2026-11-06"), ("TK-2026-0002", 70, "2026-03-30"),
        ("TK-2026-0002", 55, "2026-06-09"), ("TK-2026-0003", 20, "2026-04-10"),
        ("TK-2026-0003", 35, "2026-07-21"), ("TK-2026-0003", 15, "2026-11-13"),
        ("TK-2026-0004", 60, "2026-05-25"), ("TK-2026-0004", 40, "2026-08-07"),
        ("TK-2026-0004", 75, "2026-09-24"), ("TK-2026-0007", 14, "2026-06-16"),
        ("TK-2026-0007", 9, "2026-09-03"), ("TK-2026-0007", 12, "2026-11-17"),
        ("TK-2026-0008", 90, "2026-07-29"), ("TK-2026-0008", 110, "2026-08-14"),
        ("TK-2026-0008", 85, "2026-10-13"), ("TK-2026-0002", 65, "2026-10-20"),
        ("TK-2026-0001", 18, "2026-10-27"), ("TK-2026-0003", 26, "2026-10-30"),
    ],
}

# 询盘规格（10/租户）：(part_no, qty, requirements)；应拒单=part_no 不在本体
# （TK-2026-9xxx 形态，询盘本身有效、报价环节拒答——S5）；难档单=难档零件询盘
INQUIRY_SPECS = {
    "factory_demo": [
        ("TK-2026-0001", 30, "新询盘：法兰小批（合成演示数据）"),
        ("TK-2026-0002", 50, "新询盘：轴套批量（合成演示数据）"),
        ("TK-2026-0003", 20, "新询盘：齿轮坯含磨削（难档，合成演示数据）"),
        ("TK-2026-0004", 45, "新询盘：支架试制（合成演示数据）"),
        ("TK-2026-0005", 6, "新询盘：箱体外协磨（难档，合成演示数据）"),
        ("TK-2026-0006", 80, "新询盘：销轴含磨削（难档，合成演示数据）"),
        ("TK-2026-0004", 25, "新询盘：支架返单（合成演示数据）"),
        ("TK-2026-0001", 12, "新询盘：法兰加急（合成演示数据）"),
        ("TK-2026-9999", 10, "应拒单：零件不在本体（合成演示数据）"),
        ("TK-2026-9888", 5, "应拒单：零件不在本体（合成演示数据）"),
    ],
    "factory_demo_2": [
        ("TK-2026-0001", 35, "新询盘：法兰批量（合成演示数据）"),
        ("TK-2026-0002", 40, "新询盘：轴套试制（合成演示数据）"),
        ("TK-2026-0003", 18, "新询盘：齿轮坯含磨削（难档，合成演示数据）"),
        ("TK-2026-0004", 30, "新询盘：支架小批（合成演示数据）"),
        ("TK-2026-0007", 8, "新询盘：基板外协磨（难档，合成演示数据）"),
        ("TK-2026-0008", 60, "新询盘：衬套含磨削（难档，合成演示数据）"),
        ("TK-2026-0002", 22, "新询盘：轴套返单（合成演示数据）"),
        ("TK-2026-0004", 16, "新询盘：支架加急（合成演示数据）"),
        ("TK-2026-9777", 10, "应拒单：零件不在本体（合成演示数据）"),
        ("TK-2026-9666", 5, "应拒单：零件不在本体（合成演示数据）"),
    ],
}

# 人员（种子用户逐字；工厂自持角色=knowledge_engineer 发起/approver 签发）
TENANT_STAFF = {
    "factory_demo": {"engineer": "knowledge_engineer_1",
                     "approver": "approver_1"},
    "factory_demo_2": {"engineer": "knowledge_engineer_2",
                       "approver": "approver_2"},
}


# ============ 独立五层算式（specs S3 逐字；零 import 引擎） ============


def _c(x: Decimal) -> int:
    """整数分单点舍入（ROUND_HALF_UP，契约 §4；specs S3 冻结）。"""
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _d(v) -> Decimal:
    return Decimal(str(v))


def independent_layers(part, route, equip_map, material, qty, season, repeat):
    """独立真值算式（specs S3 逐字公式；与 costing.py 为同 spec 两实现）。

    返回 (layers list[dict], total_cents)；season/repeat=调用方派生（月份集/
    同零件更早历史报价）。
    """
    p = {k: _d(v) for k, v in RATE_V10.items()}
    if qty <= 0 or p["yield_rate"] <= 0:
        raise ValueError(f"输入非法（fail closed）: qty={qty!r}")
    l_dim, w_dim, h_dim = (_d(part["blank_l_mm"]), _d(part["blank_w_mm"]),
                           _d(part["blank_h_mm"]))
    margin = p["margin_mm"]
    density = _d(material["density_g_cm3"])
    # 毛坯重量_g=(长+2×余量)×(宽+2×余量)×(高+2×余量)÷1000×密度
    weight_g = (l_dim + 2 * margin) * (w_dim + 2 * margin) * \
        (h_dim + 2 * margin) / Decimal(1000) * density
    # L1 材料=cents(重量_g÷1000×单价×(1+毛坯损耗))×数量
    l1_unit = _c(weight_g / Decimal(1000) * _d(material["unit_price_cents_per_kg"])
                 * (Decimal(1) + p["blank_loss_rate"]))
    l1 = l1_unit * qty
    # L2 加工=Σ_工序 cents(工时÷60×费率×数量÷良率×(1+外协管理 if 外协 else 1))
    l2, l2_items, l2_sources = 0, [], []
    for step in route:
        rate = equip_map[step["equipment_id"]]["rate_cents_per_hour"]
        outsourced = int(step.get("outsourced") or 0)
        factor = (Decimal(1) + p["outsource_overhead_rate"]) if outsourced \
            else Decimal(1)
        amount = _c(_d(step["minutes_per_piece"]) / Decimal(60) * _d(rate)
                    * Decimal(qty) / p["yield_rate"] * factor)
        l2 += amount
        l2_sources.append(f"seq={step['seq']} {step['name']}"
                          f"@{step['equipment_id']} rate={rate}分/时")
        l2_items.append({"seq": step["seq"], "name": step["name"],
                         "equipment_id": step["equipment_id"],
                         "minutes_per_piece": step["minutes_per_piece"],
                         "rate_cents_per_hour": rate, "outsourced": outsourced,
                         "amount_cents": amount})
    # L3 管理 / L4 利润 / L5 税（基数累进，单点舍入）
    l3 = _c((Decimal(l1) + Decimal(l2)) * p["overhead_rate"]
            * (Decimal(1) + p["season_uplift_rate"] * season
               - p["learning_curve_rate"] * repeat))
    l4 = _c((Decimal(l1) + Decimal(l2) + Decimal(l3)) * p["profit_rate"])
    l5 = _c((Decimal(l1) + Decimal(l2) + Decimal(l3) + Decimal(l4)) * p["tax_rate"])
    total = l1 + l2 + l3 + l4 + l5

    def refs(hours_source):
        return {"rate_card_version": RATE_VERSION,
                "hours_source": hours_source,
                "process_card": None}  # 留空不猜（生成器无 KB 联动，S8）

    layers = [
        {"layer": "L1", "name": "材料", "amount_cents": l1,
         "inputs": {"blank_l_mm": part["blank_l_mm"],
                    "blank_w_mm": part["blank_w_mm"],
                    "blank_h_mm": part["blank_h_mm"],
                    "margin_mm": str(margin),
                    "density_g_cm3": material["density_g_cm3"],
                    "unit_price_cents_per_kg": material["unit_price_cents_per_kg"],
                    "blank_loss_rate": str(p["blank_loss_rate"]), "qty": qty,
                    "blank_weight_g": str(weight_g)},
         "refs": refs(None)},
        {"layer": "L2", "name": "加工", "amount_cents": l2,
         "inputs": {"items": l2_items, "yield_rate": str(p["yield_rate"]),
                    "qty": qty}, "refs": refs(l2_sources)},
        {"layer": "L3", "name": "管理", "amount_cents": l3,
         "inputs": {"base_cents": l1 + l2,
                    "overhead_rate": str(p["overhead_rate"]),
                    "season_uplift_rate": str(p["season_uplift_rate"]),
                    "season_flag": season,
                    "learning_curve_rate": str(p["learning_curve_rate"]),
                    "repeat_flag": repeat},
         "refs": refs(None)},
        {"layer": "L4", "name": "利润", "amount_cents": l4,
         "inputs": {"base_cents": l1 + l2 + l3,
                    "profit_rate": str(p["profit_rate"])},
         "refs": refs(None)},
        {"layer": "L5", "name": "税", "amount_cents": l5,
         "inputs": {"base_cents": l1 + l2 + l3 + l4,
                    "tax_rate": str(p["tax_rate"])},
         "refs": refs(None)},
    ]
    return layers, total


def quote_signature(quote_id, total_cents, layers):
    """签名（specs S6 冻结 canonical 形状逐字；Demo 口径防篡改指纹）：
    sha256(json.dumps([id, rate_card_version, total_cents, [(layer,amount)...]],
    sort_keys=True))——与 quotes.py（T05）同 spec 两实现，端到端 verify valid
    互证（T05b 后 quotes 内嵌哈希字面量单测+accept ⑤ 端到端双承）。"""
    payload = [quote_id, RATE_VERSION, total_cents,
               [[l["layer"], l["amount_cents"]] for l in layers]]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


# ============ 语料构建与写出 ============


def build_corpus():
    """构建全语料（确定性；数量逐 ID 点数在 build 内自检——0013 课一）。"""
    corpus = {}
    for tenant, onto in TENANT_ONTOLOGY.items():
        staff = TENANT_STAFF[tenant]
        no = onto["tenant_no"]
        equip_map = {e["equipment_id"]: e for e in onto["equipment"]}
        materials = {m["grade"]: m for m in onto["materials"]}
        parts = {p["part_no"]: p for p in onto["parts"]}
        # 历史报价（ID=列表序=Q-<no>-<4位序>；season/repeat 按 date 升序派生）
        specs = sorted(QUOTE_SPECS[tenant], key=lambda s: s[2])
        seen_parts, quotes = set(), []
        for k, (part_no, qty, date) in enumerate(specs, start=1):
            part, route = parts[part_no], parts[part_no]["route"]
            season = 1 if int(date[5:7]) in SEASON_MONTHS else 0
            repeat = 1 if part_no in seen_parts else 0
            seen_parts.add(part_no)
            layers, total = independent_layers(part, route, equip_map,
                                               materials[part["material_grade"]],
                                               qty, season, repeat)
            created_at = f"{date}T09:00:00"
            quotes.append({
                "id": f"Q-{no}-{k:04d}", "tenant_id": tenant, "inquiry_id": None,
                "part_no": part_no, "qty": qty, "status": "issued",
                "rate_card_version": RATE_VERSION, "total_cents": total,
                "created_by": staff["engineer"], "created_at": created_at,
                "issued_by": staff["approver"],
                "issued_at": f"{date}T15:00:00",
                "signature": quote_signature(f"Q-{no}-{k:04d}", total, layers),
                "layers": layers, "synthetic": 1,
            })
        quotes.sort(key=lambda q: q["id"])
        # 询盘（ID=列表序）
        inquiries = []
        for k, (part_no, qty, requirements) in enumerate(
                INQUIRY_SPECS[tenant], start=1):
            inquiries.append({
                "id": f"INQ-{no}-{k:04d}", "tenant_id": tenant,
                "part_no": part_no, "qty": qty, "requirements": requirements,
                "status": "open", "created_by": staff["engineer"],
                "created_at": "2026-11-01T09:00:00", "synthetic": 1,
            })
        # 逐 ID 点数自检（0013 课一：不凭类别直觉）
        assert len(quotes) == 20 and len(inquiries) == 10, tenant
        assert [q["id"] for q in quotes] == \
            [f"Q-{no}-{k:04d}" for k in range(1, 21)], tenant
        assert [i["id"] for i in inquiries] == \
            [f"INQ-{no}-{k:04d}" for k in range(1, 11)], tenant
        processes = [{"part_no": pn, **step} for pn, p in parts.items()
                     for step in p["route"]]
        corpus[tenant] = {
            "parts": [{**{k: v for k, v in p.items() if k != "route"},
                       "synthetic": 1} for p in onto["parts"]],
            "processes": [{**pr, "synthetic": 1} for pr in processes],
            "equipment": [{**e, "synthetic": 1} for e in onto["equipment"]],
            "materials": [{**m, "synthetic": 1} for m in onto["materials"]],
            "quotes": quotes, "inquiries": inquiries,
        }
    manifest = {
        "seed": SEED,
        "synthetic": True,
        "notice": "合成演示数据",
        "generator": "scripts/gen_factory_cpq_data.py",
        "seed_pointer": "data/synthetic/seed.py _load_cpq_corpus",
        "rate_card_pointer": "apps/factory/ratecard.py seed_rate_cards（v1.0/v1.1，PRD-A §4.1 逐字）",
        "truth_method": "生成器内嵌独立五层算式（specs S3 逐字，零 import 引擎）；验收=引擎重算逐层误差 0",
        "tenants": {t: {"parts": len(c["parts"]),
                        "processes": len(c["processes"]),
                        "equipment": len(c["equipment"]),
                        "materials": len(c["materials"]),
                        "quotes": len(c["quotes"]),
                        "inquiries": len(c["inquiries"]),
                        "quote_layers": len(c["quotes"]) * 5}
                    for t, c in corpus.items()},
        "totals": {"quotes": sum(len(c["quotes"]) for c in corpus.values()),
                   "inquiries": sum(len(c["inquiries"]) for c in corpus.values())},
    }
    assert manifest["totals"] == {"quotes": 40, "inquiries": 20}
    return corpus, manifest


def write_corpus(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    corpus, manifest = build_corpus()
    for tenant, data in corpus.items():
        with open(os.path.join(out_dir, f"{tenant}.json"), "w",
                  encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    return sorted(os.listdir(out_dir))


def main():
    ap = argparse.ArgumentParser(description="CPQ 语料生成器（seed=20261120）")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    files = write_corpus(args.out)
    corpus, manifest = build_corpus()
    print(f"CPQ 语料已生成（合成演示数据）：{args.out}")
    for t, c in corpus.items():
        print(f"  {t}: 本体 {manifest['tenants'][t]['parts']} 零件/"
              f"{manifest['tenants'][t]['processes']} 工序/"
              f"{manifest['tenants'][t]['equipment']} 设备/"
              f"{manifest['tenants'][t]['materials']} 材料+历史报价 "
              f"{len(c['quotes'])}+询盘 {len(c['inquiries'])}")
    print(f"  合计：历史报价 {manifest['totals']['quotes']}（逐 ID 点数）+询盘 "
          f"{manifest['totals']['inquiries']}（逐 ID 点数）；费率卡种子=ratecard "
          f"seed_rate_cards（v1.0/v1.1）")


if __name__ == "__main__":
    main()
