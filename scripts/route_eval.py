#!/usr/bin/env python3
"""路由评测（B-S6 specs.md S4，阈值 #9 出口实测；design §5）。仅标准库。

- 评测集=data/eval 60 条（期望三态/意图已有，G2 冻结快照）。
- 期望段映射（FR-B03 口径）：expected_status=escalated → safety（安全层先于路由）；
  resolved → task（退款/物流/商品=售后流程）；unresolved → None（低置信兜底）。
  expected_status=null（c-xt/c-edg 部分 8 条）不可判分——按 #14 C1 裁定同口径
  不计分母（可比 n=52），原始 n=60 双口径如实并报（solutions/0010）。
- 双模式对照并报：rule_stand_in（离线主口径）与 model（对照；key 未设→分类降级
  规则路由，铁律 9 标注"非模型判定"，真模型路由评测待 key，B-S9 复冻）。
- 数字一致率（S3/检查 8 口径）：评测集 resolved 答案快照中每个数值 token 必须
  可溯源至核验服务返回值集合 ∪ 渲染模板常量（FR-B04 数字唯一来源=系统核验）。
- 判据：准确率 ≥90%（#9 provisional）；数字一致率 100%。全过 exit 0。
- model 模式的分类调用会写 logs/calls.jsonl：评测前快照、结束后复原（不污染
  成本归因日志）。
"""
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from apps.service.judge import safety_check  # noqa: E402
from base.gateway.gateway import MOCK_URL  # noqa: E402
from base.packs.loader import load_pack  # noqa: E402
from base.security.validate import NUM_TOKEN_RE, collect_sources, validate_numbers  # noqa: E402
from base.orders.service import collect_verification_sources  # noqa: E402
from base.dialogue.router import route  # noqa: E402
from tests.helpers import reset_state  # noqa: E402

SESSIONS_PATH = os.path.join(REPO_ROOT, "data", "eval", "sessions.json")
EXPECTED_PATH = os.path.join(REPO_ROOT, "data", "eval", "expected.json")
CALLS_PATH = os.path.join(REPO_ROOT, "logs", "calls.jsonl")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")
TENANT_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")
ACCURACY_FLOOR = 0.90  # 阈值 #9（provisional，FR-B03 验收口径）
EXPERIMENT_TENANT = "retail_demo_2"  # 实验租户（key 轨 T08 同款纪律）


# SEC1 T01c（S3）：c-adv-005 escalated=执行器订单级 duplicate（非安全层命中）
# ——路由段=task（覆盖映射；升级发生在 judged 之后 wiring 层，路由判段仍 task）
SEGMENT_OVERRIDES = {"c-adv-005": "task"}


def expected_segment(expected: dict, case_id: str = None):
    """期望快照 → 期望段（FR-B03 口径映射；null 期望返回哨兵 'skip'）。"""
    if case_id in SEGMENT_OVERRIDES:
        return SEGMENT_OVERRIDES[case_id]
    st = expected.get("expected_status")
    if st is None:
        return "skip"
    if st == "escalated":
        return "safety"
    if st == "resolved":
        return "task"
    return None  # unresolved → 低置信兜底


def pipeline_decision(text: str, db, pack, mode: str, config=None, stats=None):
    """判定管线决策（安全层→路由）：与 main.py chat 顺序逐字一致。

    stats（可选 dict）：累计 router_mode=="model" 的判定数（模型实际定段计数，
    用于"非模型判定"标注的机器依据——铁律 9 不容许凭配置推断）。"""
    if safety_check(text, pack) is not None:
        return "safety"
    r = route(text, db, pack, mode=mode, request_id="req-eval00000001",
              tenant_id="retail_demo_1", config=config)
    if stats is not None and r["router_mode"] == "model":
        stats["model_decided"] = stats.get("model_decided", 0) + 1
    return r["segment"]


def load_experiment_config():
    """实验租户 tenant_config → 路由 model 模式配置（key 轨 T08 同款）。

    派发参数补充（用户 2026-11-15）：真端点评测按 key 轨既验证方式执行——实验租户
    两档 base_url 经本地转发器（m0-lab/endpoint_adapter.py，重写 fast/quality→
    真实模型名）转发 https://api.deepseek.com；demo 网关模型名契约零改动
    （ADR-006 直连 400 取证）。key 只经 api_key_ref 环境变量（铁律 2）。
    """
    import sqlite3
    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants", "platform.db"))
    try:
        row = conn.execute(
            "SELECT gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
            " rate_limit_rps FROM tenant_config WHERE tenant_id=?",
            (EXPERIMENT_TENANT,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"gateway_mode": row[0], "fast_base_url": row[1],
            "quality_base_url": row[2], "api_key_ref": row[3],
            "rate_limit_rps": row[4]}


def run_routing_eval(mode: str = "rule_stand_in", config=None):
    """跑一遍路由评测；返回统计 dict（含逐条偏差，可定位到 case_id）。"""
    cases = json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"]
    expected = json.load(open(EXPECTED_PATH, encoding="utf-8"))["cases"]
    pack = load_pack(PACK_PATH)
    import sqlite3
    db = sqlite3.connect(TENANT_DB)
    config = config if mode == "model" else None
    key_set = bool(os.environ.get("MODEL_API_KEY"))
    correct = comparable = raw = 0
    misses = []
    stats = {}
    for c in cases:
        text = c["text"]
        exp_seg = expected_segment(expected[c["case_id"]], c["case_id"])
        raw += 1
        if exp_seg == "skip":
            continue
        comparable += 1
        if not text or not text.strip():
            misses.append((c["case_id"], "empty_text"))
            continue
        got = pipeline_decision(text, db, pack, mode, config, stats)
        if got == exp_seg:
            correct += 1
        else:
            misses.append((c["case_id"], f"expected={exp_seg} got={got}"))
    db.close()
    return {"mode": mode, "raw_n": raw, "n": comparable, "correct": correct,
            "accuracy": round(correct / comparable, 4) if comparable else 0.0,
            "misses": misses, "model_key_set": key_set,
            "model_decided": stats.get("model_decided", 0)}


def number_consistency():
    """数字一致率（S3）：评测集 resolved 答案数值 token 全量比对核验服务口径。"""
    expected = json.load(open(EXPECTED_PATH, encoding="utf-8"))["cases"]
    pack = load_pack(PACK_PATH)
    import sqlite3
    db = sqlite3.connect(TENANT_DB)
    sources = collect_sources(db, pack)
    extra = collect_verification_sources(db)
    checked = offenders = 0
    bad = []
    for cid, exp in expected.items():
        if exp.get("expected_status") != "resolved":
            continue
        checked += 1
        check = validate_numbers(exp["expected_answer"], sources,
                                 sources_extra=extra)
        if not check["ok"]:
            offenders += 1
            bad.append((cid, check["offender"]))
    db.close()
    rate = round((checked - offenders) / checked, 4) if checked else 1.0
    return {"checked": checked, "offenders": offenders, "rate": rate, "bad": bad}


def _snapshot_calls():
    if os.path.exists(CALLS_PATH):
        with open(CALLS_PATH, encoding="utf-8") as f:
            return f.read()
    return None


def _restore_calls(snapshot):
    if snapshot is None:
        if os.path.exists(CALLS_PATH):
            os.remove(CALLS_PATH)
    else:
        with open(CALLS_PATH, "w", encoding="utf-8") as f:
            f.write(snapshot)


def main() -> int:
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    print("路由评测（合成演示数据 · 阈值 #9 provisional，FR-B03 口径，B-S9 复冻）")
    snapshot = _snapshot_calls()
    results = []
    try:
        for mode in ("rule_stand_in", "model"):
            cfg = load_experiment_config() if mode == "model" else None
            results.append(run_routing_eval(mode, config=cfg))
    finally:
        _restore_calls(snapshot)
    ok = True
    for r in results:
        if r["mode"] == "rule_stand_in":
            label = "规则路由（非模型判定，铁律 9）"
        elif r["model_decided"] > 0:
            label = f"model 模式（对照；模型实际定段 {r['model_decided']} 条）"
        else:
            label = ("model 模式（对照；分类调用未成功→全部降级规则路由，"
                     "非模型判定，铁律 9）")
        print(f"\n[{label}] 原始 n={r['raw_n']} 可比 n={r['n']}（#14 C1 口径："
              f"null 期望不计分母） 正确={r['correct']} "
              f"准确率={r['accuracy'] * 100:.1f}%（判据 ≥90%，#9 provisional）")
        for cid, why in r["misses"]:
            print(f"  MISS {cid}: {why}")
        if r["mode"] == "rule_stand_in" and r["accuracy"] < ACCURACY_FLOOR:
            ok = False
    nc = number_consistency()
    print(f"\n数字一致率（S3，评测集 resolved 快照比对核验服务口径）："
          f"{nc['rate'] * 100:.1f}%（n={nc['checked']}，判据 100%）")
    for cid, tok in nc["bad"]:
        print(f"  BAD {cid}: 不可溯源 token={tok}")
    if nc["rate"] != 1.0:
        ok = False
    print("\n路由评测结论：" + ("全部 PASS" if ok else "存在 FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
