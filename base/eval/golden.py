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


def tri_state_compare(annotations: dict, predictions: dict) -> dict:
    """三态比对：annotations/predictions 均为 {case_id: 三态}。

    返回 {n, agreement, kappa, ci95, ci_note, mismatches:[{case_id, expected,
    predicted}]}（失败定位=case_id，F-04 口径）。 kappa 基于标注 vs 预测两序列；
    ci95=kappa 95% CI（正态近似，FR-B07"带 n 与 CI"）；n<30 → ci_note 注记
    "CI 仅供参考（n 小）"，否则 None。
    """
    case_ids = sorted(annotations)
    a = [annotations[c] for c in case_ids]
    b = [predictions[c] for c in case_ids]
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


def golden_report(path: str = None, predictions: dict = None) -> dict:
    """黄金集机制报告（单一出口，run_eval --golden 与 judge 报告同源调用）。

    status ∈ missing（文件缺）/ suspended（标注列空，kappa 挂起）/
    missing_predictions（有标注缺预测）/ ok（比对输出）。挂起路径不填任何
    估计值（不造假）。
    """
    p = path or default_golden_path()
    if not os.path.exists(p):
        return {"status": "missing", "path": p,
                "message": "黄金集机制挂起：GOLDEN_PATH 指向文件不存在"}
    rows = load_golden(p)
    prog = annot_progress(rows)
    if prog["annotated"] == 0:
        return {"status": "suspended", "n": prog["total"], "kappa": None,
                "ci95": None,
                "message": (f"kappa 挂起：标注列空（{prog['annotated']}/"
                            f"{prog['total']} 已标注），待标注，不填估计值")}
    annotations = {r["id"]: r["tri_state"].strip() for r in rows
                   if (r.get("tri_state") or "").strip()}
    if not predictions:
        return {"status": "missing_predictions", "n": prog["total"],
                "annotated": prog["annotated"],
                "message": "存在标注但无判定预测输入，比对不可进行（如实挂起）"}
    rep = tri_state_compare(annotations, predictions)
    rep.update({"status": "ok", "total": prog["total"],
                "annotated": prog["annotated"]})
    return rep


def print_report(rep: dict) -> None:
    """机制报告打印（run_eval --golden 输出口径，含 n 与分母定义）。"""
    if rep["status"] == "missing":
        print(f"黄金集评测：机制挂起——{rep['message']}（{rep.get('path')}）")
    elif rep["status"] == "suspended":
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
