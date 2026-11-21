"""A 行业黄金集 schema+消费（specs/a-m3-qa-eval S7/design §4；FR-A06 平台增量）。

G-A60 schema 冻结 v0.1（CSV 七列，UTF-8 BOM 容错）：id,query_text,answerable,
citations_truth,question_type,cost_layer,note——answerable∈{可答,应拒答}（标注列，
空=未标注）；citations_truth=分号分隔 doc_id（应拒答题留空）；question_type∈
{qa,inquiry}（**A M3 只消费 qa 行**，inquiry=A M4 CPQ）；cost_layer=L1–L5 预留
（A M4）。黄金集文件本体在仓库外私藏（E4，GA60_PATH env 指针，缺省=论证目录/
golden/），schema 冻结走 specs/a-m3-qa-eval（本文件只承载消费机制）。

挂起语义（#8/#15 先例，不造假铁律）：文件缺=missing（不假绿不假红）；标注列全空
=suspended（kappa/引用判定挂起，**不填估计值**）；有标注缺预测=missing_predictions；
有标注有预测=ok（tri_state_compare+citation_compare 全部**复用 base/eval/golden
纯函数**，零重写）。A M3 只消费 qa 行：inquiry 行跳过（skipped_inquiry 计数如实，
A M4 CPQ 消费）；标注值域保护：非{可答,应拒答}已标注行=ValueError（不静默归类）。

措辞铁律（附件 D §5）：报告必含「标注方式=同人隔时重标（协议随黄金集版本登记）」。
分母纪律：G-A60（仓外黄金集）与 A-EVAL60（仓内合成评测集）、CWRU-EXT20（公开集）
分母各自独立不得互用（S100/G-B100 命名纪律先例）。

私藏验收集 A10：仅指针登记（标注指南同款私藏纪律），不进任何回归报告分母。
"""
import csv
import os

from base.eval.golden import (
    citation_compare,
    cohens_kappa,
    kappa_ci,
    map_status_to_tri_state,
    _po_pe,
)

GA60_FILENAME = "GA60_v0.1.csv"
DEFAULT_GOLDEN_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), "golden")
GA60_COLUMNS = ["id", "query_text", "answerable", "citations_truth",
                "question_type", "cost_layer", "note"]
ANSWERABLE_MAP = {"可答": "resolved", "应拒答": "unresolved"}
ANNOTATION_METHOD = "标注方式=同人隔时重标（协议随黄金集版本登记）"
A10_POINTER = ("私藏验收集 A10：仓库外私藏（E4 不进仓库），仅指针登记"
               "（标注指南同款私藏纪律），不进任何回归报告分母")


def default_golden_path(env_dir: str = None) -> str:
    """GA60_PATH env 优先（目录或文件均可），缺省=论证目录/golden/。"""
    env = env_dir or os.environ.get("GA60_PATH")
    if env:
        return env if env.endswith(".csv") else os.path.join(env, GA60_FILENAME)
    return os.path.join(DEFAULT_GOLDEN_DIR, GA60_FILENAME)


def load_golden(path: str) -> list:
    """读 G-A60 CSV → [{id, query_text, answerable, ...}]（七列 schema）。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [dict(r) for r in csv.DictReader(f)]
    return rows


def _split_rows(rows: list) -> tuple:
    """qa/inquiry 分流（S7：A M3 只消费 qa 行；inquiry=skipped 如实计数）。"""
    qa, skipped = [], 0
    for r in rows:
        if (r.get("question_type") or "").strip() == "inquiry":
            skipped += 1
        else:
            qa.append(r)
    return qa, skipped


def _annotated(rows: list) -> tuple:
    """已标注行+值域保护（空=未标注不计入；非法值 ValueError 不静默归类）。"""
    out = []
    for r in rows:
        label = (r.get("answerable") or "").strip()
        if not label:
            continue
        if label not in ANSWERABLE_MAP:
            raise ValueError(f"G-A60 标注值域外: {r.get('id')!r} {label!r}"
                             f"（合法={sorted(ANSWERABLE_MAP)}）")
        out.append(r)
    return out


def golden_report(path: str = None, predictions: dict = None,
                  citation_predictions: dict = None) -> dict:
    """G-A60 机制报告（单一出口；runner --golden 与黄金集报告同源调用）。

    status ∈ missing（文件缺）/ suspended（qa 行标注列全空，kappa+引用判定挂起）/
    missing_predictions（有标注缺预测，如实挂起）/ ok（比对输出）。挂起路径不填
    任何估计值（不造假）。n=比对分母（qa 已标注行数）；total=G-A60 全量行数（含 inquiry，跳过数单列如实）；
    skipped_inquiry=inquiry 行数（A M4）。
    """
    p = path or default_golden_path()
    if not os.path.exists(p):
        return {"status": "missing", "path": p,
                "message": "黄金集机制挂起：GA60_PATH 指向文件不存在（不假绿不假红）"}
    rows = load_golden(p)
    qa_rows, skipped_inquiry = _split_rows(rows)
    total_all = len(rows)  # G-A60 全量行数（含 inquiry，跳过数单列如实）
    annotated = _annotated(qa_rows)
    # 引用判定子报告（挂起语义独立，与 kappa 主报告同构 base 先例）
    cit_truth = {}
    for r in annotated:
        raw = (r.get("citations_truth") or "").strip()
        if raw:
            cit_truth[r["id"]] = [d.strip() for d in raw.split(";") if d.strip()]
    if not cit_truth:
        citations = {"status": "suspended", "annotated": 0,
                     "total": total_all,
                     "message": "引用判定挂起：citations_truth 列空（0/"
                                f"{len(annotated)} 已标注），待标注，不填估计值"}
    elif not citation_predictions:
        citations = {"status": "missing_predictions", "annotated": len(cit_truth),
                     "total": total_all,
                     "message": "存在引用真值但无引用预测输入，比对不可进行（如实挂起）"}
    else:
        citations = citation_compare(cit_truth, citation_predictions)
        citations.update({"status": "ok", "annotated": len(cit_truth),
                          "total": len(qa_rows)})
    if not annotated:
        return {"status": "suspended", "n": len(qa_rows), "annotated": 0,
                "total": total_all, "skipped_inquiry": skipped_inquiry,
                "kappa": None, "ci95": None, "citations": citations,
                "message": (f"kappa 挂起：qa 行标注列空（0/{len(qa_rows)} 已标注），"
                            f"待标注，不填估计值（人力项=G-A60 标注执行）")}
    if not predictions:
        return {"status": "missing_predictions", "n": len(annotated),
                "annotated": len(annotated), "total": total_all,
                "skipped_inquiry": skipped_inquiry, "citations": citations,
                "message": "存在标注但无判定预测输入，比对不可进行（如实挂起）"}
    tri_annotations = {r["id"]: map_status_to_tri_state(
        ANSWERABLE_MAP[(r.get("answerable") or "").strip()]) for r in annotated}
    tri_predictions = {rid: map_status_to_tri_state(s)
                       for rid, s in predictions.items() if rid in tri_annotations}
    case_ids = sorted(tri_annotations)
    a = [tri_annotations[c] for c in case_ids]
    # SEC1 T09（探针⑮同修）：部分预测=missing 进 mismatches（predicted=None）
    b = [tri_predictions.get(c) for c in case_ids]
    po, pe = _po_pe(a, b)
    kappa = cohens_kappa(a, b)
    mismatches = [{"case_id": c, "expected": x, "predicted": y}
                  for c, x, y in zip(case_ids, a, b) if x != y]
    rep = {"status": "ok", "n": len(case_ids), "annotated": len(annotated),
           "total": total_all, "skipped_inquiry": skipped_inquiry,
           "agreement": sum(1 for x, y in zip(a, b) if x == y) / len(a),
           "kappa": kappa, "ci95": kappa_ci(kappa, po, pe, len(a)),
           "ci_note": "CI 仅供参考（n 小）" if len(a) < 30 else None,
           "citations": citations,
           "mismatches": mismatches,
           "annotation_method": ANNOTATION_METHOD}
    return rep


def format_report(rep: dict) -> str:
    """机制报告打印（runner --golden 输出口径，含 n 与分母定义+措辞铁律）。"""
    if rep["status"] == "missing":
        return (f"黄金集评测（G-A60）[status=missing]：机制挂起——{rep['message']}（{rep['path']}）"
                f"｜{A10_POINTER}")
    skipped = rep.get("skipped_inquiry", 0)
    tail = f"｜inquiry 跳过={skipped}（A M4 CPQ）｜{A10_POINTER}"
    if rep["status"] == "suspended":
        return (f"黄金集评测（G-A60）[status=suspended]：n={rep['total']}（qa 行全量，分母=仓外黄金集"
                f"G-A60，与 A-EVAL60/CWRU-EXT20 不得互用）｜{rep['message']}{tail}")
    cit = rep.get("citations")
    cit_line = ""
    if cit is not None:
        if cit["status"] == "suspended":
            cit_line = f"｜引用判定：挂起——{cit['message']}"
        elif cit["status"] == "missing_predictions":
            cit_line = f"｜引用判定：n={cit['annotated']}（已标注引用真值）｜{cit['message']}"
        else:
            s = cit["summary"]
            cit_line = (f"｜引用判定：n={cit['n']}（已标注 {cit['annotated']}/"
                        f"{cit['total']}）｜correct={s['correct']} "
                        f"missing={s['missing']} extra={s['extra']}")
            for c in cit["cases"]:
                if c["state"] != "correct":
                    cit_line += (f"｜引用分歧 case_id={c['case_id']} "
                                 f"state={c['state']} 缺失={c['missing']} "
                                 f"多余={c['extra']}")
    if rep["status"] == "missing_predictions":
        return (f"黄金集评测（G-A60）[status=missing_predictions]：n={rep['n']}（qa 已标注）｜{rep['message']}"
                f"{cit_line}{tail}")
    lo, hi = rep["ci95"]
    note = f"（{rep['ci_note']}）" if rep.get("ci_note") else ""
    lines = [f"黄金集评测（G-A60）[status=ok]：n={rep['n']}（qa 已标注 {rep['annotated']}/"
             f"{rep['total']}，分母=仓外黄金集 G-A60，与 A-EVAL60/CWRU-EXT20 不得互用）"
             f"｜三态一致率={rep['agreement']:.2%}｜Cohen's kappa={rep['kappa']:.4f}"
             f"｜95% CI=[{lo:.4f}, {hi:.4f}]{note}｜{rep['annotation_method']}"
             f"{cit_line}{tail}"]
    for m in rep.get("mismatches", []):
        lines.append(f"  分歧 case_id={m['case_id']} 期望={m['expected']} "
                     f"预测={m['predicted']}")
    return "\n".join(lines)
