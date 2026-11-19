"""T05 解析达标断言（specs/a-m2-knowledge S4/design §5；TDD）。

- 冻结样本集全量 parse_pdf vs truth.json 比对（去空白归一精确匹配）：
  字段准确率 ≥90%（分母=210）；分版式报告各 n=70（带 n 与耗时）；
  任一版式 <80% 独立红（S4：不得用合计掩盖版式弱点）。
- 反向红（防判据空转）：故意削弱解析器（移除行锚定+冒号必需——0002 误命中
  形态复刻）→ 达标判据转红亲测；monkeypatch 还原后绿。
- 达标值登记=阈值基线表 A 解析行（provisional，T09 文本同步；B-S9 复冻）。
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
from apps.factory import parse as parse_mod  # noqa: E402
from apps.factory.parse import parse_pdf  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAMPLES = os.path.join(REPO, "data", "factory", "parse_samples")
FIELDS = ["零件号", "名称", "版本", "工序路线", "材料", "数量", "效期止"]
LAYOUT_TARGETS = {"kv": 70, "table": 70, "drawing": 70}
THRESHOLD_TOTAL = 0.90   # FR-A02 验收口径 ≥90%（分母=210）
THRESHOLD_LAYOUT = 0.80  # S4 分版式弱点线


def _norm(s):
    return re.sub(r"\s+", "", s or "")


def _run_acceptance(parser=parse_pdf):
    """全量解析比对 → {total_fields, correct, accuracy, per_layout, per_field,
    seconds, report}（报告带分版式 n 与耗时）。"""
    truth = json.load(open(os.path.join(SAMPLES, "truth.json"), encoding="utf-8"))
    per_layout = {k: [0, 0] for k in LAYOUT_TARGETS}
    per_field = {k: [0, 0] for k in FIELDS}
    misses = []
    t0 = time.perf_counter()
    total = 0
    for name in sorted(truth):
        out = parser(os.path.join(SAMPLES, f"{name}.pdf"))
        layout = name.split("_")[0]
        for k, v in truth[name].items():
            total += 1
            ok = out["fields"].get(k) == _norm(v)
            per_layout[layout][1] += 1
            per_field[k][1] += 1
            if ok:
                per_layout[layout][0] += 1
                per_field[k][0] += 1
            else:
                misses.append(f"{name}.{k}: 期望={v} 实抽={out['fields'].get(k)}")
    seconds = time.perf_counter() - t0
    correct = sum(v[0] for v in per_layout.values())
    lines = [f"# A M2 解析达标报告（冻结样本集，合成演示数据）", "",
             f"样本 n={len(truth)} 份 ×7 字段=分母 {total}；准确率阈值 ≥{THRESHOLD_TOTAL:.0%}"
             f"（分版式 ≥{THRESHOLD_LAYOUT:.0%}）；耗时 {seconds:.2f}s。", ""]
    for layout, (ok, n) in per_layout.items():
        lines.append(f"- {layout} 版式：{ok}/{n} = {ok / n:.1%}（n={n}）")
    lines.append(f"- **合计：{correct}/{total} = {correct / total:.1%}**")
    lines.append("- 分字段：" + "，".join(f"{k} {v[0]}/{v[1]}" for k, v in per_field.items()))
    if misses:
        lines.append("- 未命中明细（前 12 条）：")
        lines.extend(f"  - {m}" for m in misses[:12])
    return {"total_fields": total, "correct": correct,
            "accuracy": correct / total if total else 0.0,
            "per_layout": per_layout, "per_field": per_field,
            "seconds": seconds, "misses": misses, "report": "\n".join(lines)}


def _assert_acceptance(rep):
    """达标断言（合计+分版式双线，S4）。"""
    assert rep["total_fields"] == 210, rep["total_fields"]
    assert rep["accuracy"] >= THRESHOLD_TOTAL, \
        f"解析达标 {rep['correct']}/210 = {rep['accuracy']:.1%} < 90%"
    for layout, (ok, n) in rep["per_layout"].items():
        assert n == LAYOUT_TARGETS[layout], (layout, n)
        assert ok / n >= THRESHOLD_LAYOUT, \
            f"{layout} 版式 {ok}/{n} < {THRESHOLD_LAYOUT:.0%}（S4 分版式弱点）"
    print(rep["report"])


def test_parse_acceptance_90pct_per_layout_report():
    """S4：全量 ≥90%+分版式各 n=70 报告（带 n 与耗时）。"""
    rep = _run_acceptance()
    _assert_acceptance(rep)


def test_weakened_parser_reverse_red(monkeypatch, capsys):
    """S4 反向红：削弱解析器=0002 朴素抽取桩复刻（移除行锚定冒号必需+禁用
    表格抽取路径——三件套支柱削弱；单削 KV 正则会被表格路径救援=反向红取证
    时实测 95.2% 仍达标，不足以证明判据咬合）→ 达标判据必须转红（合计<90%
    且 drawing 版式崩塌）；还原后绿（monkeypatch 自动还原，末尾复跑达标）。"""
    weakened = re.compile(
        r"(零件号|名称|版本|工序路线|材料|数量|效期止)[：:]?\s*(.*)")
    monkeypatch.setattr(parse_mod, "_KV_LINE_RE", weakened)
    monkeypatch.setattr(parse_mod, "_extract_from_table", lambda *a, **k: None)
    rep = _run_acceptance()
    assert rep["accuracy"] < THRESHOLD_TOTAL, \
        "削弱后仍达标=判据空转（反向红失败）"
    drawing_ok = rep["per_layout"]["drawing"][0]
    assert drawing_ok / LAYOUT_TARGETS["drawing"] < THRESHOLD_LAYOUT, \
        "削弱后 drawing 版式未崩塌=反向红证据不足"
    capsys.readouterr()  # 弱化报告输出不污染
    # 还原后绿（monkeypatch.undo 显式还原——teardown 还原晚于测试体，须测试内亲测）
    monkeypatch.undo()
    rep2 = _run_acceptance()
    _assert_acceptance(rep2)
