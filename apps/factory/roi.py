"""ROI 看板重算器（A M4-2 T07，specs/a-m4-2-ops-team-roi S5/design §4；FR-A08）。

全重算推导（recompute 先例）：四指标全部由业务库行+审计行重算，accept 侧独立
SQL 复算对账误差 0；每指标带 n/分母定义/时间窗/来源（口径文档同源，B-S11 先例）。

①报价端到端时效中位（quote_lead_time）：INQ created→quote issued 配对样本；
**未签发（draft）按观察窗上限截尾计入中位样本+截尾计数单列**（防平均数掩盖，
design §4）；unpaired 历史报价（inquiry_id=NULL 的种子历史行）不入时效样本
（n 如实单列）；纯统计 statistics.median（stdlib）。
②签发率同屏（issue_rate）：防放弃难单刷时效（S5 逐字）。
③报价采纳率（adoption_rate）：**未修改直接签发÷草稿总数**——Demo 口径=报价行
金额/工艺路线不可变（无编辑日志），未修改=逐层引擎重算零 diff（费率卡参数取
报价自身版本行）；篡改=重算 diff（测试改库反题承载）；措辞不计（S5 逐字）；
编辑日志生产口径留生产设计（诚实矩阵登记）。
④拒答率（refusal_rate）：**runtime 口径**=audit 行重算（responded.detail.
refused=true ÷ received 总数，本租户窗口）——**与评测口径 #19 两口径并记不互算**
（0011 课一跨指标纪律，definition 字段注明）。
⑤知识命中率（knowledge_hit_rate）：加法演进（复冻批 T04，S4/D2）——compute_roi
新增 keyword-only `golden_results_path=None`（既有调用零 diff）：无输入/形态错/
qa 未标注→维持 {"status":"suspended","reason":...}（不抛异常不假绿，不填估计值）；
有输入且 qa 已标注→出数 value/numerator/denominator/source（分子=可答题中 chat
答出且 citations 非空，分母=可答题数剔除应拒答，source=G-A60 replay）。评测口径
与 refusal_rate 的 runtime 口径并记不互算（0011 课一）。

分母 0=值 None+denominator 如实 0（不假装，B-S11 先例）；时钟注入：until=注入
now（契约 §3，零系统取时）；HTML=string.Template 薄层（ADR-007，cpq_views 先例，
路由层渲染）。零宿主域 import（环禁令）。
"""
import json
import statistics
from datetime import datetime
from string import Template

SUSPENDED_REASON = ("分母=剔除应拒答题，待 G-A60 黄金集标注（挂起机制 #8/#19 "
                    "先例——机制就绪不出数，不填估计值）")
_INVALID_REASON = ("golden_results 形态不合法或 qa 行未标注（predicted_status/"
                   "answerable 缺失）——如实回落挂起，不填估计值")

DEFINITIONS = {
    "quote_lead_time": {
        "definition": "报价端到端时效中位：询盘 created→报价 issued 的秒数中位"
                      "（INQ→Q 配对样本）；报价时效中位起点=quote.created_at"
                      "（与 accept_a4_2 检查⑧独立复算同源）；未签发 draft 按观察窗"
                      "上限截尾计入中位样本，截尾计数单列；unpaired 历史报价不入"
                      "样本（n 单列）。",
        "denominator": "配对样本数 n=issued 配对+draft 截尾（unpaired 不计）",
        "window": "[since, until]（until=注入 now；since 缺省=全库）",
        "source": "factory_quotes+factory_inquiries 重算（error 0 对账）",
    },
    "issue_rate": {
        "definition": "签发率同屏（防放弃难单刷时效）：issued 报价数÷报价总数。",
        "denominator": "窗口内全部报价行数（含 draft）",
        "window": "[since, until]",
        "source": "factory_quotes 重算（error 0 对账）",
    },
    "adoption_rate": {
        "definition": "报价采纳率=未修改直接签发÷草稿总数。Demo 口径：报价行"
                      "金额/工艺路线不可变（无编辑日志），未修改=逐层引擎重算"
                      "零 diff（篡改即 diff）；措辞不计；编辑日志生产口径留生产"
                      "设计（诚实矩阵登记）。",
        "denominator": "窗口内全部报价行数（草稿总数）",
        "window": "[since, until]",
        "source": "factory_quote_layers 重算（独立引擎直调对拍）",
    },
    "refusal_rate": {
        "definition": "拒答率（runtime 口径）：refused chat÷chat 总请求"
                      "（audit 行重算）。**与评测口径 #19（A-EVAL60/G-A60）两口径"
                      "并记不互算**（0011 课一：分母域不同——runtime=本租户窗口内"
                      "全部 chat 请求；#19=评测集应拒答题分母）。",
        "denominator": "窗口内本租户 chat 请求总数（audit received 行）",
        "window": "[since, until]",
        "source": "logs/audit.jsonl 重算（received/responded 行）",
    },
    "knowledge_hit_rate": {
        "definition": "知识命中率（评测口径）：可答题中 chat 答出（predicted_status="
                      "resolved）且 citations 非空 ÷ 可答题数（剔除应拒答）。注入 "
                      "golden_results_path（G-A60 replay）后出数；无输入/形态错/qa "
                      "未标注→挂起不填估计值。与 refusal_rate 的 runtime 口径并记"
                      "不互算（0011 课一）。",
        "denominator": "可答题数（剔除应拒答题；注入 G-A60 replay 后生效）",
        "window": "G-A60 冻结集（qa 行；Demo 口径/黄金集 n=48）",
        "source": "G-A60 replay（函数级重放，rag 评分同源；frozen≠生产达标）",
    },
}


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def _in_window(ts: str, since, until_iso: str) -> bool:
    if since and ts < since:
        return False
    return ts <= until_iso  # ISO 字典序=时间序（契约 §3 naive 串口径）


def quote_lead_times(pairs: list, until_iso: str) -> dict:
    """①时效中位（纯函数）：pairs=[(created_at, issued_at|None)]（配对样本，
    unpaired 由调用方剔除）；draft→截尾=until-created 计入样本+截尾计数单列。"""
    leads, censored, issued_paired = [], 0, 0
    for created_at, issued_at in pairs:
        base = _parse(created_at)
        if issued_at:
            leads.append((_parse(issued_at) - base).total_seconds())
            issued_paired += 1
        else:
            leads.append((_parse(until_iso) - base).total_seconds())
            censored += 1
    return {"median_seconds": statistics.median(leads) if leads else None,
            "n_samples": len(leads), "censored_count": censored,
            "issued_count_paired": issued_paired,
            "unpaired_excluded": None}  # 由 compute_roi 填充


def _knowledge_hit_rate(golden_results_path) -> dict:
    """⑤知识命中率出数（S4/D2）：有合法 G-A60 replay 输入→出数带 n；否则挂起。

    判据：文件存在 + JSON dict + results 为非空 list + 每题 qa 已标注 answerable
    （可答/应拒答）+ 可答题有 predicted_status。缺一→suspended（不抛异常不假绿）。
    分子=可答题中 predicted_status=resolved 且 citations 非空；分母=可答题数。
    """
    suspended = lambda reason: {"status": "suspended", "reason": reason}
    if not golden_results_path:
        return suspended(SUSPENDED_REASON)
    try:
        with open(golden_results_path, encoding="utf-8") as f:
            payload = json.load(f)
    except (OSError, ValueError):
        return suspended(_INVALID_REASON)
    if not isinstance(payload, dict):
        return suspended(_INVALID_REASON)
    rows = payload.get("results")
    if not isinstance(rows, list) or not rows:
        return suspended(_INVALID_REASON)
    qa = []
    for r in rows:
        if not isinstance(r, dict):
            return suspended(_INVALID_REASON)
        ans = r.get("answerable")
        if ans not in ("可答", "应拒答"):  # qa 未标注 → 挂起
            return suspended(_INVALID_REASON)
        if ans == "可答":
            qa.append(r)
    if not qa:
        return suspended(_INVALID_REASON)
    for r in qa:
        if not isinstance(r.get("predicted_status"), str):
            return suspended(_INVALID_REASON)
    numerator = sum(1 for r in qa
                    if r["predicted_status"] == "resolved" and r.get("citations"))
    denominator = len(qa)
    return {"value": numerator / denominator, "numerator": numerator,
            "denominator": denominator,
            "source": payload.get("source") or "G-A60 replay（函数级重放）"}


def compute_roi(db, tenant_id: str, audit_path: str, now, since=None,
                until=None, *, golden_results_path=None) -> dict:
    """五指标全重算（纯推导，写零）：返回 metrics+definitions+window。

    golden_results_path=keyword-only（加法演进，既有调用零 diff）：G-A60 replay
    结果 JSON → knowledge_hit_rate 出数；缺省/非法→挂起（见 _knowledge_hit_rate）。
    """
    until_iso = until or (now.isoformat(timespec="seconds")
                          if hasattr(now, "isoformat") else str(now))
    quotes = db.execute(
        "SELECT q.id, q.inquiry_id, q.status, q.issued_at, q.created_at,"
        " q.total_cents, q.rate_card_version, q.qty FROM factory_quotes q"
        " WHERE q.tenant_id=? ORDER BY q.id", (tenant_id,)).fetchall()
    inq_created = {r[0]: r[1] for r in db.execute(
        "SELECT id, created_at FROM factory_inquiries WHERE tenant_id=?",
        (tenant_id,)).fetchall()}
    win_quotes = [q for q in quotes
                  if _in_window(q[4], since, until_iso)]
    pairs = [(q[4], q[3]) for q in win_quotes if q[1] and q[1] in inq_created]
    unpaired = len(win_quotes) - len(pairs)
    lt = quote_lead_times(pairs, until_iso)
    lt["unpaired_excluded"] = unpaired
    total = len(win_quotes)
    issued = sum(1 for q in win_quotes if q[2] == "issued")
    issue_rate = {"numerator": issued, "denominator": total,
                  "value": (issued / total) if total else None}
    adopted = 0
    for q in win_quotes:
        if q[2] != "issued":
            continue
        if _engine_faithful(db, q):
            adopted += 1
    adoption_rate = {"numerator": adopted, "denominator": total,
                     "value": (adopted / total) if total else None}
    refused = chat_total = 0
    try:
        with open(audit_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("tenant_id") != tenant_id:
                    continue
                # 审计 ts=毫秒+时区后缀形态（log_step astimezone ISO）；窗口比较
                # 用 19 位秒精度 naive 前缀（ISO 字典序=时间序，契约 §3）
                ts_norm = (row.get("ts") or "")[:19]
                if not _in_window(ts_norm, since, until_iso):
                    continue
                step = row.get("step")
                if step == "received":
                    chat_total += 1
                elif step == "responded" and \
                        (row.get("detail") or {}).get("refused") is True:
                    refused += 1
    except FileNotFoundError:
        pass  # 审计缺失=0 样本（不假装，n=0 如实）
    refusal_rate = {"numerator": refused, "denominator": chat_total,
                    "value": (refused / chat_total) if chat_total else None}
    metrics = {
        "quote_lead_time": lt,
        "issue_rate": issue_rate,
        "adoption_rate": adoption_rate,
        "refusal_rate": refusal_rate,
        "knowledge_hit_rate": _knowledge_hit_rate(golden_results_path),
    }
    return {"tenant_id": tenant_id, "metrics": metrics,
            "definitions": DEFINITIONS,
            "window": {"since": since, "until": until_iso},
            "synthetic": True}


def _engine_faithful(db, quote_row) -> bool:
    """未修改判据（Demo 口径）：存储逐层行 == 同输入独立引擎重算（费率卡参数取
    报价自身版本行）。"""
    from apps.factory.costing import compute_layers
    q_id, rc_version, qty = quote_row[0], quote_row[6], quote_row[7]
    rc = db.execute("SELECT params FROM factory_rate_cards WHERE version=?",
                    (rc_version,)).fetchone()
    if rc is None:
        return False
    params = json.loads(rc[0])
    prow = db.execute(
        "SELECT part_no, name, blank_l_mm, blank_w_mm, blank_h_mm,"
        " material_grade FROM factory_parts WHERE part_no=(SELECT part_no"
        " FROM factory_quotes WHERE id=?)", (q_id,)).fetchone()
    if prow is None:
        return False
    part = dict(zip(("part_no", "name", "blank_l_mm", "blank_w_mm",
                     "blank_h_mm", "material_grade"), prow))
    route = [dict(zip(("seq", "name", "equipment_id", "minutes_per_piece",
                       "outsourced"), r)) for r in db.execute(
        "SELECT seq, name, equipment_id, minutes_per_piece, outsourced"
        " FROM factory_processes WHERE part_no=? ORDER BY seq",
        (part["part_no"],))]
    equip = {r[0]: {"equipment_id": r[0], "name": r[1],
                    "rate_cents_per_hour": r[2]} for r in db.execute(
        "SELECT equipment_id, name, rate_cents_per_hour FROM factory_equipment")}
    mat = db.execute(
        "SELECT grade, unit_price_cents_per_kg, density_g_cm3 FROM"
        " factory_materials WHERE grade=?", (part["material_grade"],)).fetchone()
    if mat is None or not route:
        return False
    material = dict(zip(("grade", "unit_price_cents_per_kg", "density_g_cm3"),
                        mat))
    l3 = db.execute("SELECT inputs FROM factory_quote_layers WHERE quote_id=?"
                    " AND layer='L3'", (q_id,)).fetchone()
    if l3 is None:
        return False
    l3_inputs = json.loads(l3[0])
    stored = {r[0]: r[1] for r in db.execute(
        "SELECT layer, amount_cents FROM factory_quote_layers WHERE quote_id=?",
        (q_id,)).fetchall()}
    result = compute_layers(part, route, equip, material,
                            {"version": rc_version, "params": params},
                            qty, l3_inputs["season_flag"],
                            l3_inputs["repeat_flag"])
    return {l["layer"]: l["amount_cents"]
            for l in result["layers"]} == stored


ROI_VIEW_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="zh">
<head><meta charset="utf-8">
<title>FactoryAgent ROI 看板（合成演示数据）</title></head>
<body>
<h1>FactoryAgent ROI 看板（合成演示数据）</h1>
<p><strong>合成演示数据</strong> · 租户 $tenant · 窗口 [$since, $until]（注入钟）</p>
<table border="1" cellpadding="4" cellspacing="0">
<tr><th>指标</th><th>值</th><th>n（分子/分母）</th><th>口径</th></tr>
<tr><td>报价端到端时效中位（秒）</td><td>$lt_median</td>
<td>n=$lt_n（签发配对 $lt_issued + <strong>截尾 $lt_censored 单列</strong>；unpaired 剔除 $lt_unpaired）</td>
<td>$lt_def</td></tr>
<tr><td>签发率（同屏）</td><td>$ir_value</td><td>$ir_n</td><td>$ir_def</td></tr>
<tr><td>报价采纳率（未修改=引擎重算零 diff）</td><td>$ar_value</td><td>$ar_n</td><td>$ar_def</td></tr>
<tr><td>拒答率（runtime 口径）</td><td>$rr_value</td><td>$rr_n</td>
<td>$rr_def</td></tr>
$khr_row
</table>
<p>口径明示：截尾=draft 按观察窗上限计入中位样本并单列计数；挂起=分母待 G-A60
标注（不填估计值）；拒答率=runtime 口径，与评测口径 #19 两口径并记不互算；
采纳率 Demo 口径=无编辑日志、未修改=逐层引擎重算零 diff。</p>
</body>
</html>
""")


def render_roi_view(payload: dict) -> str:
    """HTML 渲染（string.Template 薄层，ADR-007；cpq_views 先例）。"""
    m = payload["metrics"]
    w = payload["window"]

    def _rate(r):
        return "—" if r["value"] is None else f"{r['value'] * 100:.1f}%"

    # 知识命中率两态条件段（string.Template 薄层，零 JS 零新依赖）
    khr = m["knowledge_hit_rate"]
    if khr.get("status") == "suspended":
        khr_row = ("<tr><td>知识命中率</td><td><strong>挂起（不出数，不填估计值）</strong>"
                   "</td><td>—</td><td>{}</td></tr>".format(khr["reason"]))
    else:
        khr_row = ("<tr><td>知识命中率</td><td><strong>{}</strong></td>"
                   "<td>n={}/{}</td><td>来源={}</td></tr>".format(
                       _rate(khr), khr["numerator"], khr["denominator"],
                       khr["source"]))

    return ROI_VIEW_TEMPLATE.substitute(
        tenant=payload["tenant_id"], since=w["since"] or "（全库）",
        until=w["until"],
        lt_median="—" if m["quote_lead_time"]["median_seconds"] is None
        else f"{m['quote_lead_time']['median_seconds']:.0f}",
        lt_n=m["quote_lead_time"]["n_samples"],
        lt_issued=m["quote_lead_time"]["issued_count_paired"],
        lt_censored=m["quote_lead_time"]["censored_count"],
        lt_unpaired=m["quote_lead_time"]["unpaired_excluded"],
        lt_def=DEFINITIONS["quote_lead_time"]["definition"],
        ir_value=_rate(m["issue_rate"]), ir_n=_n(m["issue_rate"]),
        ir_def=DEFINITIONS["issue_rate"]["definition"],
        ar_value=_rate(m["adoption_rate"]), ar_n=_n(m["adoption_rate"]),
        ar_def=DEFINITIONS["adoption_rate"]["definition"],
        rr_value=_rate(m["refusal_rate"]), rr_n=_n(m["refusal_rate"]),
        rr_def=DEFINITIONS["refusal_rate"]["definition"],
        khr_row=khr_row)


def _n(r: dict) -> str:
    return f"{r['numerator']}/{r['denominator']}"
