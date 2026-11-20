"""设备工单种子语料（A M4-2 T03，specs/a-m4-2-ops-team-roi design §2；seed 固定）。

15 工单 seed=20261121（两次运行 diff=0：全部字面常量+FIXED_TS 注入钟，无随机无
系统取时）；equipment_id ⊆ maintenance 包设备 5 台（EQ-M-001..005，pack data 槽
config 同源）；状态分布 4 reported+3 diagnosed+3 fix_confirmed+5 closed（两步门
载体列随状态齐备）。语料词汇=设备域（泄漏/异响/润滑/密封……），与 A-EVAL60 评测
语料（工艺卡零件域）零重叠——D-T02-1 评测零干扰结构性判据（本表为业务行，不入
知识 FTS 索引，无检索干扰面）。
"""

# 15 工单字面种子（status→载体列：diagnosed 带建议/fix_confirmed 带摘要/closed 全备）
WORKORDER_SEED = [
    # 4 reported（未诊断未处置）
    {"id": "MW-0-0001", "equipment_id": "EQ-M-001", "fault_desc": "主轴温升报警，负载下温度持续偏高", "status": "reported", "fix_plan": None, "fix_summary": None},
    {"id": "MW-0-0002", "equipment_id": "EQ-M-002", "fault_desc": "卡盘夹紧压力波动，偶发工件松脱", "status": "reported", "fix_plan": None, "fix_summary": None},
    {"id": "MW-0-0003", "equipment_id": "EQ-M-004", "fault_desc": "磨削表面出现周期性振纹", "status": "reported", "fix_plan": None, "fix_summary": None},
    {"id": "MW-0-0004", "equipment_id": "EQ-M-005", "fault_desc": "线切割钼丝断丝频率升高", "status": "reported", "fix_plan": None, "fix_summary": None},
    # 3 diagnosed（检索建议落库形态；citations=null=种子态无引用，建议为处置预案文本）
    {"id": "MW-0-0005", "equipment_id": "EQ-M-001", "fault_desc": "冷却液泄漏，机床底部积液", "status": "diagnosed", "fix_plan": "排查管路接头与密封圈老化（合成演示预案）", "fix_summary": None},
    {"id": "MW-0-0006", "equipment_id": "EQ-M-003", "fault_desc": "进给轴异响，快速移动时明显", "status": "diagnosed", "fix_plan": "检查进给轴联轴器与润滑脂状态（合成演示预案）", "fix_summary": None},
    {"id": "MW-0-0007", "equipment_id": "EQ-M-002", "fault_desc": "尾座顶紧力不足，长轴件让刀", "status": "diagnosed", "fix_plan": "校准尾座液压压力并检查碟簧（合成演示预案）", "fix_summary": None},
    # 3 fix_confirmed（已处置未回访）
    {"id": "MW-0-0008", "equipment_id": "EQ-M-003", "fault_desc": "工作台手动摇柄阻力增大", "status": "fix_confirmed", "fix_plan": "清洁丝杠并重新注脂（合成演示预案）", "fix_summary": "清洁丝杠、更换注脂点油嘴，阻力恢复正常（合成演示数据）"},
    {"id": "MW-0-0009", "equipment_id": "EQ-M-004", "fault_desc": "磨头进给刻度与实际位移不符", "status": "fix_confirmed", "fix_plan": "重新标定进给刻度盘（合成演示预案）", "fix_summary": "重新标定刻度盘并锁紧螺母，位移一致（合成演示数据）"},
    {"id": "MW-0-0010", "equipment_id": "EQ-M-005", "fault_desc": "工作液过滤不畅，泵压升高", "status": "fix_confirmed", "fix_plan": "更换过滤器滤芯（合成演示预案）", "fix_summary": "更换滤芯并清洗液箱滤网，泵压恢复（合成演示数据）"},
    # 5 closed（双步门全载体：fix_summary+fix_confirmed_at+closed_at）
    {"id": "MW-0-0011", "equipment_id": "EQ-M-001", "fault_desc": "气压报警，气源压力低于阈值", "status": "closed", "fix_plan": "检查空压机与气路泄漏点（合成演示预案）", "fix_summary": "紧固气路接头并更换老化密封圈，压力稳定（合成演示数据）"},
    {"id": "MW-0-0012", "equipment_id": "EQ-M-002", "fault_desc": "导轨润滑报警，润滑泵空转", "status": "closed", "fix_plan": "检查润滑泵与油路阻塞点（合成演示预案）", "fix_summary": "疏通油路并更换润滑泵滤网，报警消除（合成演示数据）"},
    {"id": "MW-0-0013", "equipment_id": "EQ-M-003", "fault_desc": "铣头松刀动作迟缓", "status": "closed", "fix_plan": "检查松刀缸与气路压力（合成演示预案）", "fix_summary": "更换松刀缸密封件并调整气压，动作正常（合成演示数据）"},
    {"id": "MW-0-0014", "equipment_id": "EQ-M-004", "fault_desc": "冷却喷嘴堵塞，磨削区温度偏高", "status": "closed", "fix_plan": "疏通喷嘴并过滤冷却液（合成演示预案）", "fix_summary": "更换喷嘴并过滤冷却液，温度回落（合成演示数据）"},
    {"id": "MW-0-0015", "equipment_id": "EQ-M-005", "fault_desc": "走丝速度不稳，切割面粗糙度变差", "status": "closed", "fix_plan": "检查走丝机构张紧轮（合成演示预案）", "fix_summary": "更换张紧轮轴承并校准张力，粗糙度恢复（合成演示数据）"},
]


def load_workorder_corpus(conn, tenant_id: str, fixed_ts: str) -> int:
    """种子装载（T03）：15 行字面种子入库（幂等=INSERT OR IGNORE，重跑不触碰
    既有行）；created_at=FIXED_TS 注入钟；fix_confirmed_at/closed_at=FIXED_TS
    （对应状态行齐备载体）。返回入库行数。"""
    from apps.factory.workorder import ensure_workorder_schema
    ensure_workorder_schema(conn)
    rows = []
    for w in WORKORDER_SEED:
        confirmed = fixed_ts if w["status"] in ("fix_confirmed", "closed") else None
        closed = fixed_ts if w["status"] == "closed" else None
        rows.append((w["id"], tenant_id, w["equipment_id"], w["fault_desc"],
                     w["status"], w["fix_plan"], w["fix_summary"],
                     f"seed-{w['id']}", fixed_ts, confirmed, closed))
    conn.executemany(
        "INSERT OR IGNORE INTO factory_workorders(id, tenant_id, equipment_id,"
        " fault_desc, status, fix_plan, fix_summary, created_request_id,"
        " created_at, fix_confirmed_at, closed_at, synthetic)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,1)", rows)
    conn.commit()
    return conn.execute(
        "SELECT COUNT(*) FROM factory_workorders WHERE tenant_id=?",
        (tenant_id,)).fetchone()[0]
