"""中文问答100题按生产三态口径重判（correct/wrong/not_attempted）。

输入：reports/chinese_qa_table_100.json（二态 judge：ok 0/1）
判据：base/eval/rag_metrics.py 的 verdict_of / attribute_error / 惩罚分
  - 拒答（"知识库未覆盖"等）→ not_attempted（惩罚 0，不是 wrong −4）
  - 非拒答且语义等价（原 ok=1）→ correct（+1）
  - 非拒答且语义不等价（原 ok=0）→ wrong（−4）
错误归因：无上下文→retrieval；有上下文却拒答→abstention；有上下文答错→generation
旧二态结果不覆盖，新增 tri_state / penalty / attribution 三列，Excel 同步追加。
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from base.eval.rag_metrics import (  # noqa: E402
    ATTRIBUTION_ABSTENTION, ATTRIBUTION_GENERATION, ATTRIBUTION_NONE,
    ATTRIBUTION_RETRIEVAL, SCORE_ABSTAIN, SCORE_CORRECT, SCORE_WRONG,
    VERDICT_CORRECT, VERDICT_NOT_ATTEMPTED, VERDICT_WRONG,
)

IN = ROOT / "reports/chinese_qa_table_100.json"
OUT = ROOT / "reports/chinese_qa_table_100_tristate.json"
XLSX = Path("/Users/zuxing-mac/WorkBuddy/2026-11-30-10-23-00/中文问答100题明细表.xlsx")
REFUSAL = ("知识库未覆盖", "未覆盖", "没有相关", "无法确认", "不编造", "不知道", "无法回答")


def is_refused(answer: str) -> bool:
    return any(k in (answer or "") for k in REFUSAL)


def rejudge(results: list) -> list:
    out = []
    for x in results:
        refused = is_refused(x["answer"])
        contexts = [h.get("content", "") for h in (x.get("rag_refs") or [])]
        if refused:
            verdict = VERDICT_NOT_ATTEMPTED
        elif x.get("ok"):
            verdict = VERDICT_CORRECT
        else:
            verdict = VERDICT_WRONG
        penalty = {VERDICT_CORRECT: SCORE_CORRECT, VERDICT_WRONG: SCORE_WRONG,
                   VERDICT_NOT_ATTEMPTED: SCORE_ABSTAIN}[verdict]
        if verdict == VERDICT_CORRECT:
            attr = ATTRIBUTION_NONE
        elif not contexts:
            attr = ATTRIBUTION_RETRIEVAL
        elif refused:
            attr = ATTRIBUTION_ABSTENTION
        else:
            attr = ATTRIBUTION_GENERATION
        y = dict(x)
        y.update({"tri_state": verdict, "penalty": penalty,
                  "refused": refused, "attribution": attr})
        out.append(y)
    return out


def summary(results: list) -> dict:
    v = Counter(x["tri_state"] for x in results)
    a = Counter(x["attribution"] for x in results)
    n = len(results)
    return {
        "total": n,
        "verdicts": dict(v),
        "accuracy_correct_only": round(v[VERDICT_CORRECT] / n, 4),
        "score_total": sum(x["penalty"] for x in results),
        "score_max": n * SCORE_CORRECT,
        "score_rate": round(sum(x["penalty"] for x in results) / (n * SCORE_CORRECT), 4),
        "attributions": dict(a),
        "old_binary_accuracy": sum(1 for x in results if x.get("ok")) / n,
        "refusal_count": sum(1 for x in results if x["refused"]),
    }


def update_xlsx(results: list, xlsx: Path) -> bool:
    try:
        import openpyxl
    except ImportError:
        return False
    if not xlsx.exists():
        return False
    wb = openpyxl.load_workbook(xlsx)
    ws = wb.active
    header = [c.value for c in ws[1]]
    want = ["三态判定", "惩罚分", "错误归因"]
    col = {}
    for name in want:
        if name not in header:
            col[name] = ws.max_column + 1
            ws.cell(1, col[name], name)
        else:
            col[name] = header.index(name) + 1
    for i, x in enumerate(results, start=2):
        ws.cell(i, col["三态判定"], x["tri_state"])
        ws.cell(i, col["惩罚分"], x["penalty"])
        ws.cell(i, col["错误归因"], x["attribution"])
    wb.save(xlsx)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=str(IN))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--xlsx", default=str(XLSX))
    ap.add_argument("--no-xlsx", action="store_true")
    args = ap.parse_args()
    inp_path = Path(args.inp).resolve()
    src = json.loads(inp_path.read_text(encoding="utf-8"))
    results = rejudge(src["results"])
    s = summary(results)
    try:
        source_label = str(inp_path.relative_to(ROOT))
    except ValueError:
        source_label = str(inp_path)
    rep = {
        "name": "中文问答100题 三态口径重判（不覆盖原二态结果）",
        "source": source_label,
        "judge_basis": "base/eval/rag_metrics.py verdict_of/attribute_error + 惩罚分 +1/-4/0",
        "boundary": [
            "三态口径把拒答归 not_attempted（惩罚 0），不是 wrong（−4）",
            "本批题知识在库内但检索未召回，拒答≠知识缺口 canary，故归因 retrieval/abstention 而非 none",
            "原二态 judge（ok 0/1）保留在 results[].ok，与 tri_state 并列不覆盖",
        ],
        "summary": s,
        "results": results,
    }
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    xlsx_ok = False if args.no_xlsx else update_xlsx(results, Path(args.xlsx))
    print("summary:", json.dumps(s, ensure_ascii=False))
    print("xlsx_updated:", xlsx_ok)


if __name__ == "__main__":
    main()
