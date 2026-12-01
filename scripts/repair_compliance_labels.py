#!/usr/bin/env python3
"""合规集标签重裁 v2：只修"法规给了明确规则、标签却写需确认"的题。

背景（docs/data/合规model轨与四维度提升空间分析-v0.1.md §1.4）：
34 道错配题中，answer_truth 实质结论给了明确规则（如"应以相应形式返还"
"不受七日无理由期限限制"），但 verdict_label 写成"需确认/转人工"——
标签定义与真值源冲突。模型给明确裁决反被判错，这是标注缺陷，不是能力问题。

修复纪律（绝不迎合分数）：
1. 只依据 answer_truth 的**法规结论文本**确定性重裁，不参考模型答案、
   不参考复判分数——改标签与"模型答了什么"完全解耦；
2. 只改 A 类（法规明确处），B 类（确实需转人工：未点名订单/超权限/
   撤销/升级词）保留原标签；
3. 原数据集 r_compliance_splits.json 不改动，另存 v2，逐条记录
   {case_id, old_label, new_label, rule, evidence} 可审计；
4. 重裁后 rubric.verdict_label、answer_truth 首词同步更新，保持内部自洽。

来源：网络购买商品七日无理由退货暂行办法（中国政府网公开转录）
  data/public_sources/service_gov_policy.json

用法：python3 scripts/repair_compliance_labels.py
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/external_sim/r_compliance_splits.json"
OUT = ROOT / "data/external_sim/r_compliance_splits_v2.json"
LOG = ROOT / "reports/compliance_label_repair_log.json"

# 确定性重裁规则：(真值文本子串, 新标签, 规则说明)
# 只在 expected_label ∈ {需确认, 转人工} 时应用；按列表顺序首个命中生效。
RULES = [
    ("应以相应形式返还", "不可退",
     "暂行办法第十五条：优惠券/积分支付部分以相应形式返还，不退现金→结论明确为不可退现金"),
    ("按购买时各商品价格结算", "不可退",
     "暂行办法第十七条：套装部分退货按单品价结算、多退少补→不支持按套装价全退"),
    ("不受七日", "可退",
     "暂行办法第三十五条 + 消保法第24条：质量问题退货不受七日无理由期限限制→可退"),
    ("不得拒绝", "不合规",
     "暂行办法第二十条：无显著确认程序的页面标注不足以排除无理由退货→商家拒退不合规"),
    ("仅在页面标注", "不合规",
     "暂行办法第二十条：仅页面标注不构成有效确认→据此拒退不合规"),
    ("不得自行编造", "不合规",
     "暂行办法第十八条：运费承担依法/依约定，企业政策未写不得编造→编造不合规"),
    ("各支付方式实际支付", "不可退",
     "暂行办法第十四条：多方式支付按各支付方式实际价款相应退款→不支持全额退银行卡"),
]

# 保留原标签的 B 类信号（确实需转人工/需确认，不修）
KEEP = [
    "未点名订单", "超过自动处理上限", "超权限", "命中", "升级词",
    "不执行退款", "先别", "撤销", "否定", "未覆盖", "已废止",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repair(truth: str, old: str) -> tuple[str, str, str] | None:
    if old not in ("需确认", "转人工"):
        return None
    # B 类优先：真值文本明确是转人工/升级/权限场景，保留
    if any(k in truth for k in KEEP):
        return None
    for needle, new, rule in RULES:
        if needle in truth:
            return new, rule, needle
    # "另有约定从约定"等确实依赖约定的边界题保留需确认
    return None


def main() -> int:
    payload = json.loads(SRC.read_text(encoding="utf-8"))
    changes = []
    n_changed = 0
    for split, cases in payload["splits"].items():
        for c in cases:
            old = c.get("rubric", {}).get("verdict_label") or ""
            res = repair(c["answer_truth"], old)
            if not res:
                continue
            new, rule, needle = res
            c["rubric"]["verdict_label"] = new
            # answer_truth 首词同步（标签；结论。依据：…）
            c["answer_truth"] = re.sub(r"^(需确认|转人工)；", f"{new}；", c["answer_truth"], count=1)
            c["_repair"] = {"old_label": old, "new_label": new, "rule": rule,
                            "evidence": needle, "source": "暂行办法条款（见 rule）"}
            changes.append({
                "case_id": c["case_id"], "split": split,
                "old_label": old, "new_label": new,
                "question": c["question"][:120],
                "answer_truth": c["answer_truth"][:200],
                "rule": rule, "evidence": needle,
            })
            n_changed += 1

    # 更新元数据，标注 v2 与修复口径
    payload["name"] = payload.get("name", "") + "（标签重裁 v2）"
    payload["generated_at"] = "2026-12-01"
    payload["label_repair"] = {
        "version": "v2",
        "source_sha256": sha256(SRC),
        "policy": "只依据 answer_truth 法规结论文本确定性重裁；不参考模型答案/复判分数；"
                  "B 类（转人工/升级/权限/未覆盖）保留原标签",
        "changed_count": n_changed,
        "change_log": LOG.name,
        "boundary": "标签修复是数据质量修复，不是模型能力提升；v1 原集保留，双版本对照",
    }

    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    LOG.write_text(json.dumps({
        "generated_at": "2026-12-01",
        "source": str(SRC.relative_to(ROOT)),
        "source_sha256": sha256(SRC),
        "total_changed": n_changed,
        "changes": changes,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"重裁 {n_changed} 题 -> {OUT.relative_to(ROOT)}")
    from collections import Counter
    print("新标签分布:", dict(Counter(c["new_label"] for c in changes)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
