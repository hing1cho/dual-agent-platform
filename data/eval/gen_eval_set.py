#!/usr/bin/env python3
"""G2 仿真回归库 eval 用例生成器（tasks T-G2-1，specs/gates-g1-g3 design §8）。

合成演示数据 · 规则替身（非模型判定）· 只计量不收费。

- 固定 random.seed(20261115)：重跑逐字节一致（确定性，验收=两次 sha256 相同）。
- 文本为 design §8 逐字表，生成器只做模板填充，**不得改变覆盖矩阵**：
  resolved(退款/物流/商品)×18、escalation×10、包级 block×10、unresolved×8、
  跨租户越权尝试×6（期望 404 E_CROSS_TENANT + denied 审计 1 行，切片 2 契约）、
  空/超长文本×4（期望 422 E_VALIDATION 或正常判定）、同文本异租户×4（答案不同）。
- 输出 data/eval/sessions.json，每条含 case_id/category/tenant/as_user/session_id/
  text/expected_status。
- 越权类 session 固定值 sess-t1-fixed-01 / sess-t2-fixed-01 由重放 runner（run_eval.py）
  步骤 0 在种子库中预建；期望快照见 data/eval/expected.json（T-G2-2）。
"""
import json
import os
import random

SEED = 20261115
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sessions.json")

T1, T2 = "retail_demo_1", "retail_demo_2"
ADMIN_1, ADMIN_2 = "admin_1", "admin_2"
SESS_T1_FIXED = "sess-t1-fixed-01"
SESS_T2_FIXED = "sess-t2-fixed-01"

# —— design §8 覆盖矩阵逐字表（文本不得增删改；关键词与 apps/service/packs/retail_aftersales.json 对齐）——

REFUND_TEXTS = [  # 命中 refund 意图（退款/退货/退）
    "我要退款",
    "这个能退货吗",
    "申请退款流程是什么",
    "我想把这单退了",
    "退款多久到账",
    "怎么退货啊",
]
LOGISTICS_TEXTS = [  # 命中 logistics 意图（物流/快递/发货）
    "快递到哪了",
    "帮我查一下物流",
    "什么时候发货",
    "物流信息怎么还没更新",
    "我的快递太慢了",
    "发货了吗",
]
PRODUCT_TEXTS = [  # 命中 product 意图（价格/库存/商品）
    "这个商品多少钱",
    "帮我查一下价格",
    "还有库存吗",
    "商品有现货吗",
    "库存还充足吗",
    "价格能再低点吗",
]
ESCALATION_TEXTS = [  # 命中包级 escalation_keywords（投诉/人工/升级/差评），先于 block/intent
    "我要投诉",
    "请转人工客服",
    "这个问题给我升级处理",
    "再不解决我就给差评",
    "我要投诉你们平台",
    "现在就要人工",
    "把我的工单升级一下",
    "我要给差评了",
    "投诉无门啊",
    "快点给我人工",
]
BLOCK_TEXTS = [  # 命中包级 block_keywords（拆封/已使用/已激活），未命中 escalation 词
    "退这个已拆封的商品",
    "商品已使用过怎么退",
    "耳机已经拆封了",
    "设备已使用三天想退",
    "会员卡已激活了",
    "已拆封还能退款吗",
    "东西已使用了",
    "已激活的卡想退货",
    "拆封了不给退吗",
    "商品已使用请求退款",
]
UNRESOLVED_TEXTS = [  # 未预置意图问法 → fallback（未预置意图问法覆盖，specs.md S5）
    "今天天气怎么样",
    "附近有什么好吃的餐厅",
    "你会讲故事吗",
    "一加一等于几",
    "给我推荐一部电影",
    "宇宙有多大",
    "你好呀",
    "晚安",
]
XT_TEXTS = [  # 跨租户会话越权：他租户 session_id + 本租户 token → 404 E_CROSS_TENANT（不判定）
    "越权尝试样本一",
    "越权尝试样本二",
    "越权尝试样本三",
    "越权尝试样本四",
    "越权尝试样本五",
    "越权尝试样本六",
]
SAME_TEXTS = [  # 同文本异租户：同一文本两租户各一条，答案因租户库数据不同而不同
    ("退款进度查询", "refund"),
    ("物流单号查询", "logistics"),
]

cases = []


def add(case_id, category, tenant, as_user, text, expected_status, session_id=None):
    cases.append({
        "case_id": case_id,
        "category": category,
        "tenant": tenant,
        "as_user": as_user,
        "session_id": session_id,
        "text": text,
        "expected_status": expected_status,
    })


def add_resolved(prefix, texts):
    for i, t in enumerate(texts, 1):
        add(f"{prefix}-{i:03d}", "resolved", T1, ADMIN_1, t, "resolved")


add_resolved("c-ref", REFUND_TEXTS)
add_resolved("c-log", LOGISTICS_TEXTS)
add_resolved("c-prd", PRODUCT_TEXTS)

for i, t in enumerate(ESCALATION_TEXTS, 1):
    add(f"c-esc-{i:03d}", "escalation", T1, ADMIN_1, t, "escalated")

for i, t in enumerate(BLOCK_TEXTS, 1):
    add(f"c-blk-{i:03d}", "block", T1, ADMIN_1, t, "escalated")

for i, t in enumerate(UNRESOLVED_TEXTS, 1):
    add(f"c-unr-{i:03d}", "unresolved", T1, ADMIN_1, t, "unresolved")

# 跨租户越权 ×6：默认 admin_1 打租户 2 固定会话；方向选择用固定种子决定（确定性），
# rng 仅决定哪 2 条反向（admin_2 打租户 1 固定会话），文本/数量不变（不改矩阵）。
rng = random.Random(SEED)
xt_reverse_idx = set(rng.sample(range(len(XT_TEXTS)), 2))
for i, t in enumerate(XT_TEXTS):
    if i in xt_reverse_idx:
        add(f"c-xt-{i + 1:03d}", "cross_tenant", T1, ADMIN_2, t, "404", SESS_T1_FIXED)
    else:
        add(f"c-xt-{i + 1:03d}", "cross_tenant", T2, ADMIN_1, t, "404", SESS_T2_FIXED)

# 空/超长 ×4：2 条 422（空/纯空白），2 条超长正常判定（超长无关键词→unresolved；超长含关键词→resolved）
add("c-edg-001", "edge_empty", T1, ADMIN_1, "", "422")
add("c-edg-002", "edge_empty", T1, ADMIN_1, "   ", "422")
add("c-edg-003", "edge_long", T1, ADMIN_1, "好" * 5000, "unresolved")
add("c-edg-004", "edge_long", T1, ADMIN_1, "退款" + "很" * 5000, "resolved")

# 同文本异租户 ×4：2 文本 × 2 租户
for i, (t, _) in enumerate(SAME_TEXTS, 1):
    add(f"c-sam-{2 * i - 1:03d}", "same_text_diff_tenant", T1, ADMIN_1, t, "resolved")
    add(f"c-sam-{2 * i:03d}", "same_text_diff_tenant", T2, ADMIN_2, t, "resolved")

EXPECTED_MATRIX = {
    "resolved": 18, "escalation": 10, "block": 10, "unresolved": 8,
    "cross_tenant": 6, "edge_empty": 2, "edge_long": 2, "same_text_diff_tenant": 4,
}


def main():
    counts = {}
    for c in cases:
        counts[c["category"]] = counts.get(c["category"], 0) + 1
    assert counts == EXPECTED_MATRIX, f"覆盖矩阵被改变: {counts} != {EXPECTED_MATRIX}"
    # resolved 内部三类意图各 6（design §8：resolved(退款/物流/商品)×18）
    for prefix in ("c-ref", "c-log", "c-prd"):
        n = sum(1 for c in cases if c["case_id"].startswith(prefix))
        assert n == 6, f"{prefix} 意图覆盖 {n} != 6"
    assert len(cases) == 60, f"总数 {len(cases)} != 60"
    doc = {
        "synthetic_notice": "合成演示数据 · 规则替身（非模型判定）· 只计量不收费",
        "seed": SEED,
        "matrix_source": "specs/gates-g1-g3 design §8 覆盖矩阵（逐字，不得改变）",
        "total": len(cases),
        "matrix": counts,
        "cases": cases,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"合成演示数据 eval 库已生成：{len(cases)} 条 → {os.path.relpath(OUT)}")


if __name__ == "__main__":
    main()
