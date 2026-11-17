#!/usr/bin/env python3
"""学习曲线生成器（S-3 进步可见；specs/m4f1-batch specs.md S3/design §2，tasks T03）。

合成演示数据 · 6 周合成时间轴统计产物（回放=离线 judge 复跑，不走 HTTP——
曲线是统计产物非行为重放，与影子回放（scripts/shadow_report.py 全链路 dry-run）
的区别在此声明）。seed 派生每周切片库（当周用例子集，random.Random 可复现）。

**分母冻结条款（AUD-15，与 specs/m4f1-batch/specs.md 顶部双落）**：
分母=当周会话数（n）；三列各带 n；口径版本=CURVE_VERSION；口径变更走变更单。

三列口径：
- 自动办结率=resolved 数/判定总数（n=当周切片用例数）；
- 引用正确率=判定依据（关键词命中 keyword 非空）暴露数/判定总数——
  judge.hits 的判定依据暴露即"引用"（B-S6 引用判定三态的离线统计口径）；
- 每单成本=当周调用成本聚合/办结数（合成价目=mock_model_server.PRICE_TABLE
  fast 档×合成 token 当量 50+17 → 1 分/次；不冒充真账单）。

修复标注点（--fix-week N，默认 4）：自第 N 周起注入词表变更（escalation
人工专属词 +"越权"——badcase fixed 事件的 fixture 注入：越权类输入原兜底
不命中，补词后转人工；指标变化如实渲染，变好变坏都显示，不许挑样本）；
第 N 周前与无注入完全一致（可复现）。

每点形状 {value, n, curve_version}；输出 reports/learning_curve.md（合成标注
首行）+learning_curve.json（raw）；周报（export_weekly_report.py）消费该 md
（只增节）。时钟注入（契约 §3）：本脚本零本机时钟取用（时间轴周次由
--weeks/--seed 派生，"生成时刻"仅取 --now 注入值，不注则缺省省略该行）。
仅标准库。
"""
import argparse
import copy
import json
import os
import random
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SESSIONS_PATH = os.path.join(REPO_ROOT, "data", "eval", "sessions.json")
AI_EDGE_PATH = os.path.join(REPO_ROOT, "data", "eval", "ai_edge_cases.json")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")
TENANT_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")

CURVE_VERSION = "curve-v1"
ANNOTATION = "合成演示数据 · 离线 judge 统计产物（非行为重放）· 每点带 n 与口径版本"
COST_PER_CALL_CENTS = 1  # 合成价目当量（见脚本头），非真账单
DEFAULT_FIX_WEEK = 4
# 词表变更注入（=badcase fixed 事件 fixture）：越权类输入原兜底不命中（库内
# 越权尝试样本×6 判 unresolved），补"越权"入人工专属词后转 escalated——
# 变化方向由 judge 实测如实显示（引用正确率升/办结率不变即如实）
FIX_KEYWORDS = {"escalation_keywords": ["越权"]}


def load_cases():
    cases = []
    for c in json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"]:
        cases.append(c["text"])
    if os.path.exists(AI_EDGE_PATH):
        for c in json.load(open(AI_EDGE_PATH, encoding="utf-8"))["cases"]:
            cases.append(c["text"])
    return cases


def build_pack(fix_applied: bool):
    from apps.service.judge import load_pack
    pack = copy.deepcopy(load_pack(PACK_PATH))
    if fix_applied:
        for key, extra in FIX_KEYWORDS.items():
            pack[key] = list(pack[key]) + extra
    return pack


def judge_all(texts, pack):
    """离线 judge 复跑（只读库；不走 HTTP——统计产物，见脚本头声明）。"""
    import sqlite3
    from apps.service.judge import judge
    db = sqlite3.connect(f"file:{TENANT_DB}?mode=ro", uri=True)
    out = []
    try:
        for text in texts:
            out.append(judge(text, pack, db))
    finally:
        db.close()
    return out


def week_slice(all_texts, week, total_weeks, seed):
    """seed 派生当周切片库（当周 orders/knowledge 子集口径的合成实现）。"""
    rng = random.Random(f"{seed}-w{week}/{total_weeks}")
    n = max(8, int(len(all_texts) * rng.uniform(0.45, 0.75)))
    return rng.sample(all_texts, n)


def week_metrics(results):
    """三列（纯函数；每点 {value, n}，分母=当周会话数——AUD-15 冻结条款）。"""
    n = len(results)
    resolved = sum(1 for r in results if r["status"] == "resolved")
    cited = sum(1 for r in results
                if any(h.get("hit") and h.get("keyword") for h in r["hits"]))
    resolve_rate = round(resolved / n * 100, 1) if n else None
    citation_rate = round(cited / n * 100, 1) if n else None
    cost = round(n * COST_PER_CALL_CENTS / max(resolved, 1), 2) if n else None
    return {"n": n,
            "resolve_rate": {"value": resolve_rate, "n": n},
            "citation_rate": {"value": citation_rate, "n": n},
            "cost_per_order_cents": {"value": cost, "n": n},
            "resolved_n": resolved, "cited_n": cited}


def build_curve(weeks, seed, fix_week):
    texts = load_cases()
    out = []
    for w in range(1, weeks + 1):
        pack = build_pack(fix_week is not None and w >= fix_week)
        results = judge_all(week_slice(texts, w, weeks, seed), pack)
        m = week_metrics(results)
        m.update({"week": w, "curve_version": CURVE_VERSION,
                  "fix_event": bool(fix_week is not None and w == fix_week)})
        out.append(m)
    return out


def build_md(weeks_data, seed, fix_week, now):
    lines = [f"# 学习曲线（{weeks_data[-1]['week']} 周）｜{ANNOTATION}", ""]
    if now:
        lines.append(f"- 生成时刻：{now}（注入钟，契约 §3）")
    lines += [
        f"- 口径版本：CURVE_VERSION={CURVE_VERSION}（变更走变更单）",
        f"- 参数：seed={seed} 修复注入=第 {fix_week} 周（词表变更，"
        "badcase fixed 事件 fixture）" if fix_week else
        f"- 参数：seed={seed}（无修复注入）",
        "- 分母冻结条款（AUD-15）：分母=当周会话数（n），三列各带 n，"
        "口径版本=CURVE_VERSION，口径变更走变更单",
        f"- 成本口径：合成价目当量 {COST_PER_CALL_CENTS} 分/次"
        "（mock_model_server.PRICE_TABLE fast 档×合成 token 当量，非真账单）",
        "- 满意度代理口径注记（D7，阈值表 #17 行）：会话内用户消息≥2 且任两"
        "消息分词内容词（名词/动词）交集（启发式，base/eval/proxy.py）→疑似"
        "未解决；**标注代理、非 CSAT**；局限=无人工对照+本库为单轮用例（无 ≥2 "
        "用户消息会话）→第四列未接入（如实标注，待多轮会话数据接入走变更单）",
        "",
        "| 周 | 自动办结率 | 引用正确率 | 每单成本（分） | n | 修复标注 |",
        "|---|---|---|---|---|---|",
    ]
    for w in weeks_data:
        fix_note = ("修复事件：词表变更（+%d 词）"
                    % sum(len(v) for v in FIX_KEYWORDS.values())
                    ) if w["fix_event"] else "—"
        lines.append(
            f"| W{w['week']} | {w['resolve_rate']['value']}% "
            f"| {w['citation_rate']['value']}% "
            f"| {w['cost_per_order_cents']['value']} "
            f"| {w['n']} | {fix_note} |")
    lines += ["", "## 逐周原始值（每点 {value, n, curve_version}）", ""]
    for w in weeks_data:
        lines.append(
            f"- W{w['week']}：resolve_rate={w['resolve_rate']['value']}"
            f"%（resolved {w['resolved_n']}/n={w['n']}），"
            f"citation_rate={w['citation_rate']['value']}%"
            f"（cited {w['cited_n']}/n={w['n']}），"
            f"cost_per_order_cents={w['cost_per_order_cents']['value']}"
            f"（n={w['n']}），curve_version={w['curve_version']}"
            + ("，修复事件" if w["fix_event"] else ""))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="学习曲线生成器（合成统计产物）")
    parser.add_argument("--weeks", type=int, default=6)
    parser.add_argument("--seed", default="20261118")
    parser.add_argument("--fix-week", type=int, default=DEFAULT_FIX_WEEK,
                        help="修复注入周次（词表变更）；0=不注入")
    parser.add_argument("--out-dir", default=os.path.join(REPO_ROOT, "reports"))
    parser.add_argument("--now", default=None,
                        help="注入 ISO 时刻（仅落报告生成时刻行；缺省省略）")
    args = parser.parse_args()
    fix_week = args.fix_week if args.fix_week and args.fix_week > 0 else None
    weeks_data = build_curve(args.weeks, args.seed, fix_week)
    os.makedirs(args.out_dir, exist_ok=True)
    md = build_md(weeks_data, args.seed, fix_week, args.now)
    md_path = os.path.join(args.out_dir, "learning_curve.md")
    open(md_path, "w", encoding="utf-8").write(md)
    raw = {"synthetic": 1, "synthetic_notice": ANNOTATION,
           "curve_version": CURVE_VERSION, "seed": args.seed,
           "weeks_total": args.weeks, "fix_week": fix_week, "weeks": weeks_data}
    json_path = os.path.join(args.out_dir, "learning_curve.json")
    open(json_path, "w", encoding="utf-8").write(
        json.dumps(raw, ensure_ascii=False, indent=2) + "\n")
    print(f"合成演示数据学习曲线已导出：{md_path}（{args.weeks} 周，"
          f"CURVE_VERSION={CURVE_VERSION}，修复注入=第 {fix_week} 周）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
