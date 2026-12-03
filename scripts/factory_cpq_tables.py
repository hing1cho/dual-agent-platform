"""CPQ 本体静态手工表（A M4-1 T11 自纠拆分：gen_factory_cpq_data.py 超
check_health files_over_400 上限——仓库健康规则不削弱，纯数据面独立成模块）。

双租户差异化手值（非镜像；零件≥6 含 TK-2026-0001/0002/设备≥4/材料≥4/工序含
磨削与外协样本）+历史报价/询盘规格（数量=用户拍板 40/20=20/10 每租户，
D-T01-1/D-T04-1）+人员 principal_id 域（D-T05-1）。**纯数据零逻辑**——
算式在 gen_factory_cpq_data.py（独立五层算式），消费面只本生成器+测试。
"""
import json
import os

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

# 人员（种子用户 principal_id 逐字——S6 绑定校验可比性：created_by 存
# principal_id[base resolve_token 形状]，发起≠审批主体同一身份域）
TENANT_STAFF = {
    "factory_demo": {"engineer": "U-F-002", "approver": "U-F-003"},
    "factory_demo_2": {"engineer": "U-F-004", "approver": "U-F-005"},
}


