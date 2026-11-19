"""A 侧计量重算器（A M4-1 T08，specs/a-m4-1-cpq specs.md S9/design §6；F-08）。

同构独立实现（**零宿主产品域 import**，环禁令——apps/factory 不 import
apps.service；同构性=对拍测试证明，judge_lite 先例）：从 audit.jsonl 数本租户
metered 行按 event_type 分组计数。对账验收=审计 metered 行数（按 event_type）
==billable_events 表行数（按 event_type）误差 0（F-08 验收"可计费事件数=
判定/签发记录重算数"；accept_a4_cpq 检查⑧承载）。

对拍域边界：B 侧 apps.service.recompute.recompute（judged resolved 计数）与
本模块在同一 A 形态 audit fixture（每 judged resolved 恰 1 行 metered）上
resolution 计数全等——B 特有形态（24h 认账窗 billable_count/影子期/重开回滚
=FR-B09 语义）不在对拍域。stateless reducer 原则（PLAYBOOK §6）：只依赖
audit.jsonl，不读业务库；审计形状变更=口径变更（design §3 同源纪律）。
"""
import json


def recompute_by_type(audit_path: str, tenant_id: str) -> dict:
    """metered 行按 event_type 分组计数（纯函数，注入参数无需时钟）。

    计数口径：step=metered ∧ tenant_id 匹配 → detail.event_type 分组累加
    （B 侧 metered 形状 detail={"event_type": …} 逐字；A M4-1 值域=
    resolution/quote_issued）。缺 detail.event_type 的 metered 行=fail closed
    KeyError（审计形状被改=对账必红，不静默）。
    """
    counts = {}
    with open(audit_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("step") != "metered":
                continue
            if row.get("tenant_id") != tenant_id:
                continue
            event_type = (row.get("detail") or {}).get("event_type")
            if event_type is None:
                raise KeyError(f"metered 行缺 event_type（审计形状违例）: {row!r}")
            counts[event_type] = counts.get(event_type, 0) + 1
    return counts
