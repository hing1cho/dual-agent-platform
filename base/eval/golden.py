"""黄金集消费机制（F-04 / FR-B07，B-S9 T06）：加载/三态比对/Cohen's kappa。

specs/m3-batch-bs8s9 specs.md S6 / design §5：
- GOLDEN_PATH（环境变量）指向仓库外私藏目录（默认=论证目录/golden/，E4 不进
  demo 树）；缺文件=机制挂起输出（不假绿也不假红）；
- 标注列空 → kappa 挂起（"待标注"，不填估计值——不造假）；全标注 → 三态比对
  （n/一致率/kappa/分歧 case 清单，失败定位 case_id）；
- kappa：手写 Cohen's kappa（sklearn 不引入，design §5），纯函数 ~20 行；
- kappa 95% CI（specs/m3-supplement T3，FR-B07"带 n 与 CI"）：正态近似
  kappa±1.96·SE（SE=sqrt(po(1-po))/((1-pe)·sqrt(n))，po/pe 与 kappa 同源单一
  实现 _po_pe）；n<30 输出"CI 仅供参考（n 小）"注记；空标注=全挂起（ci95=None）；
- 三态映射：resolved→已解决 / unresolved→未解决 / escalated→未判定；
- 判定口径：judge 一致率报告接同一机制（ predictions 缺席如实报
  missing_predictions，不编造）。

黄金集文件形状（G-B100 v0.1 表头，UTF-8 BOM 容错）：
id,session_text,tri_state,level_hit,intent_truth,billable,adversarial_type,note
可选第 9 列 citations_truth（specs/m3-supplement T4：分号分隔 doc_id 列表；
列缺省/全空=引用判定挂起不判，同 #8 挂起语义）。
标注列=tri_state（三态），空=未标注。
"""
import csv
import os

GOLDEN_FILENAME = "GB100_v0.1.csv"
DEFAULT_GOLDEN_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), "golden")
TRI_STATE_LABELS = ("已解决", "未解决", "未判定")
STATUS_MAP = {"resolved": "已解决", "unresolved": "未解决",
              "escalated": "未判定"}


def default_golden_path() -> str:
    """黄金集路径：env GOLDEN_PATH 优先（目录或文件均可），缺省=仓库外私藏目录。"""
    env = os.environ.get("GOLDEN_PATH")
    if env:
        return env if env.endswith(".csv") else os.path.join(env, GOLDEN_FILENAME)
    return os.path.join(DEFAULT_GOLDEN_DIR, GOLDEN_FILENAME)


def load_golden(path: str = None) -> list:
    """读黄金集 CSV → [{id, session_text, tri_state, ...}]；缺文件 raise OSError。"""
    p = path or default_golden_path()
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = [dict(r) for r in csv.DictReader(f)]
    return rows


def annot_progress(rows: list) -> dict:
    """标注进度：{total, annotated}（tri_state 非空计已标注）。"""
    annotated = sum(1 for r in rows if (r.get("tri_state") or "").strip())
    return {"total": len(rows), "annotated": annotated}


def map_status_to_tri_state(status: str) -> str:
    """三态映射（判定器协议：规则替身/judge 共用口径）。"""
    if status not in STATUS_MAP:
        raise ValueError(f"未知判定状态: {status!r}")
    return STATUS_MAP[status]


def _po_pe(a: list, b: list) -> tuple:
    """一致率 po 与期望一致率 pe（kappa 与 CI 同源单一实现）。"""
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    labels = set(a) | set(b)
    pe = sum((sum(1 for x in a if x == l) / n) * (sum(1 for y in b if y == l) / n)
             for l in labels)
    return po, pe


def kappa_ci(kappa: float, po: float, pe: float, n: int) -> tuple:
    """kappa 95% CI（正态近似，specs/m3-supplement design §3）：kappa ± 1.96·SE，
    SE = sqrt(po·(1-po)) / ((1-pe)·sqrt(n))——手写纯函数，n/po/pe 与报告同源。
    pe=1（退化）→ 点区间（与 cohens_kappa 的 pe=1 特例同语义）；n<=0 ValueError。
    不做 [-1,1] 截断（忠实正态近似；小 n 畸形由 ci_note 提示，不静默修正）。
    """
    if n <= 0:
        raise ValueError("CI 计算 n 必须为正")
    if (1 - pe) <= 0:
        return (round(kappa, 6), round(kappa, 6))
    se = (po * (1 - po)) ** 0.5 / ((1 - pe) * n ** 0.5)
    half = 1.96 * se
    return (round(kappa - half, 6), round(kappa + half, 6))


def cohens_kappa(a: list, b: list) -> float:
    """Cohen's kappa（手写公式）：κ=(po-pe)/(1-pe)；长度不一致 ValueError。"""
    if len(a) != len(b) or not a:
        raise ValueError("kappa 两序列长度必须一致且非空")
    po, pe = _po_pe(a, b)
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1 - pe), 6)


def citation_compare(truth: dict, predicted: dict) -> dict:
    """引用判定三态比对（specs/m3-supplement S4；#10/#15 复冻依赖机制）。

    truth/predicted 均为 {case_id: [doc_id, ...]}（引用真值=黄金集 citations_truth
    列，分号分隔；predicted=答案 citations 的 doc_id 集合）。逐 case 集合差：
    correct=集合相等；extra=仅多余（答案引用了真值外文档）；missing=有缺失
    （缺失优先于多余——引用不全=最严重态；missing/extra 双列表如实并列，不合并）。
    无预测输入的已标注 case 视为引用全缺（missing，不静默跳过分母）。
    返回 {n, summary:{correct,missing,extra}, cases:[{case_id,state,missing,extra}]}。
    """
    case_ids = sorted(truth)
    summary = {"correct": 0, "missing": 0, "extra": 0}
    cases = []
    for cid in case_ids:
        t = set(truth[cid])
        p = set(predicted.get(cid) or [])
        missing = sorted(t - p)
        extra = sorted(p - t)
        state = "correct" if not missing and not extra else \
            ("missing" if missing else "extra")
        summary[state] += 1
        cases.append({"case_id": cid, "state": state,
                      "missing": missing, "extra": extra})
    return {"n": len(case_ids), "summary": summary, "cases": cases}


def _citations_truth_from_rows(rows: list) -> dict:
    """citations_truth 列 → {id: [doc_id,...]}（分号分隔；空=未标注不计入）。"""
    truth = {}
    for r in rows:
        raw = (r.get("citations_truth") or "").strip()
        if raw:
            truth[r["id"]] = [d.strip() for d in raw.split(";") if d.strip()]
    return truth


def tri_state_compare(annotations: dict, predictions: dict) -> dict:
    """三态比对：annotations/predictions 均为 {case_id: 三态}。

    返回 {n, agreement, kappa, ci95, ci_note, mismatches:[{case_id, expected,
    predicted}]}（失败定位=case_id，F-04 口径）。 kappa 基于标注 vs 预测两序列；
    ci95=kappa 95% CI（正态近似，FR-B07"带 n 与 CI"）；n<30 → ci_note 注记
    "CI 仅供参考（n 小）"，否则 None。
    """
    case_ids = sorted(annotations)
    a = [annotations[c] for c in case_ids]
    # SEC1 T09/S10（探针⑮）：部分预测=missing 语义——get 判缺进 mismatches
    #（predicted=None），不 KeyError、不静默跳分母
    b = [predictions.get(c) for c in case_ids]
    n = len(case_ids)
    agreement = sum(1 for x, y in zip(a, b) if x == y) / n
    po, pe = _po_pe(a, b)
    kappa = cohens_kappa(a, b)
    mismatches = [{"case_id": c, "expected": x, "predicted": y}
                  for c, x, y in zip(case_ids, a, b) if x != y]
    return {"n": n, "agreement": agreement, "kappa": kappa,
            "ci95": kappa_ci(kappa, po, pe, n),
            "ci_note": "CI 仅供参考（n 小）" if n < 30 else None,
            "mismatches": mismatches}


def golden_report(path: str = None, predictions: dict = None,
                  citation_predictions: dict = None) -> dict:
    """黄金集机制报告（单一出口，run_eval --golden 与 judge 报告同源调用）。

    status ∈ missing（文件缺）/ suspended（标注列空，kappa 挂起）/
    missing_predictions（有标注缺预测）/ ok（比对输出）。挂起路径不填任何
    估计值（不造假）。rep["citations"]=引用判定子报告（specs/m3-supplement S4）：
    citations_truth 列全空/缺列 → suspended（同 #8 挂起语义）；有真值缺
    citation_predictions → missing_predictions；否则 ok（citation_compare 三态）。
    """
    p = path or default_golden_path()
    if not os.path.exists(p):
        return {"status": "missing", "path": p,
                "message": "黄金集机制挂起：GOLDEN_PATH 指向文件不存在"}
    rows = load_golden(p)
    prog = annot_progress(rows)
    # 引用判定子报告（独立挂起语义，不影响 kappa 主报告状态）
    cit_truth = _citations_truth_from_rows(rows)
    if not cit_truth:
        citations = {"status": "suspended", "annotated": 0, "total": len(rows),
                     "message": (f"引用判定挂起：citations_truth 列空"
                                 f"（0/{len(rows)} 已标注），待标注，不判")}
    elif not citation_predictions:
        citations = {"status": "missing_predictions", "annotated": len(cit_truth),
                     "total": len(rows),
                     "message": "存在引用真值但无引用预测输入，比对不可进行（如实挂起）"}
    else:
        citations = citation_compare(cit_truth, citation_predictions)
        citations.update({"status": "ok", "annotated": len(cit_truth),
                          "total": len(rows)})
    if prog["annotated"] == 0:
        return {"status": "suspended", "n": prog["total"], "kappa": None,
                "ci95": None, "citations": citations,
                "message": (f"kappa 挂起：标注列空（{prog['annotated']}/"
                            f"{prog['total']} 已标注），待标注，不填估计值")}
    annotations = {r["id"]: r["tri_state"].strip() for r in rows
                   if (r.get("tri_state") or "").strip()}
    if not predictions:
        return {"status": "missing_predictions", "n": prog["total"],
                "annotated": prog["annotated"], "citations": citations,
                "message": "存在标注但无判定预测输入，比对不可进行（如实挂起）"}
    rep = tri_state_compare(annotations, predictions)
    rep.update({"status": "ok", "total": prog["total"],
                "annotated": prog["annotated"], "citations": citations})
    return rep


def print_report(rep: dict) -> None:
    """机制报告打印（run_eval --golden 输出口径，含 n 与分母定义）。"""
    if rep["status"] == "missing":
        print(f"黄金集评测：机制挂起——{rep['message']}（{rep.get('path')}）")
        return
    cit = rep.get("citations")
    if cit is not None:
        if cit["status"] == "suspended":
            print(f"引用判定：挂起——{cit['message']}")
        elif cit["status"] == "missing_predictions":
            print(f"引用判定：n={cit['annotated']}（已标注引用真值）｜{cit['message']}")
        else:
            s = cit["summary"]
            print(f"引用判定：n={cit['n']}（已标注 {cit['annotated']}/"
                  f"{cit['total']}）｜correct={s['correct']} missing={s['missing']}"
                  f" extra={s['extra']}")
            for c in cit["cases"]:
                if c["state"] != "correct":
                    print(f"  引用分歧 case_id={c['case_id']} state={c['state']}"
                          f" 缺失={c['missing']} 多余={c['extra']}")
    if rep["status"] == "suspended":
        print(f"黄金集评测：n={rep['n']}（G-B100 全量）｜{rep['message']}")
    elif rep["status"] == "missing_predictions":
        print(f"黄金集评测：n={rep['n']}，已标注={rep['annotated']}｜"
              f"{rep['message']}")
    else:
        lo, hi = rep["ci95"]
        note = f"（{rep['ci_note']}）" if rep.get("ci_note") else ""
        print(f"黄金集评测：n={rep['n']}（标注 {rep['annotated']}/{rep['total']}）"
              f"｜三态一致率={rep['agreement']:.2%}｜Cohen's kappa="
              f"{rep['kappa']:.4f}｜95% CI=[{lo:.4f}, {hi:.4f}]{note}"
              f"（标注方式=同人隔时重标口径随黄金集版本登记）")
        for m in rep["mismatches"]:
            print(f"  分歧 case_id={m['case_id']} 期望={m['expected']} "
                  f"预测={m['predicted']}")
