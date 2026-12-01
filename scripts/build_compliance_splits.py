#!/usr/bin/env python3
"""电商退换货合规：训练/验证/测试三段集生成（确定性、零网络、可复算）。

真值源（只能用这些，不用 JDDC 客服回答当真值）：
- 政府公开法规《网络购买商品七日无理由退货暂行办法》38 条（data/public_sources/service_gov_policy.json）；
- 现行企业政策 KB-1-032~037（退换货/运费/发票/escalation/refund_guard）；
- 已废止促销政策（canary）。

问法素材：
- 现有 72 题（R-RET-001~072）作为 test 基线；
- JDDC 真实客服问法（Apache 2.0）只用于扩充问法变体，不作真值。

切分纪律（防泄漏）：
- 按 article_refs 的"主条款"分组切分：同一条款的所有题只落在一个 split；
- test 冻结用原 72 题，train/val 为新生成的条款变体，主条款互不重叠；
- case_id 一律 R- 前缀（R-CMP-*），可复用 validate_denominator。

输出：
- data/external_sim/r_compliance_splits.json（含 train/val/test + manifest）
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOV = ROOT / "data" / "public_sources" / "service_gov_policy.json"
BASE = ROOT / "data" / "external_sim" / "r_return_compliance_72.json"
JDDC = ROOT / "data" / "public_sources" / "jddc_apache2" / "dev_sts.txt"
OUT = ROOT / "data" / "external_sim" / "r_compliance_splits.json"
BUILD_DATE = "2026-12-01"

# (主条款, kind, question, answer_truth, label, refs, must, must_not, evidence, canary, source_tag)
# source_tag: gov=政府法规条款派生 / ent=企业政策 / gap=知识缺口canary / jddc=JDDC真实问法+法规真值
NEW_CASES = [
    # === train 主条款组：第六/七/八/九/十/十二条 ===
    ("第六条", "excluded_category", "定制的生日蛋糕能无理由退吗？",
     "不可退；消费者定作的商品不适用七日无理由退货。依据：暂行办法第六条第一项。", "不可退", ["第六条"], ["定作", "不适用"], ["可退"], {"category": "定作商品"}, False, "gov"),
    ("第六条", "excluded_category", "鲜活的大闸蟹签收后想退，适用七日无理由吗？",
     "不可退；鲜活易腐商品不适用七日无理由退货。依据：暂行办法第六条第二项。", "不可退", ["第六条"], ["鲜活易腐", "不适用"], ["可退"], {"category": "鲜活易腐"}, False, "gov"),
    ("第六条", "excluded_category", "买的正版 CD 拆了封还能无理由退吗？",
     "不可退；消费者拆封的音像制品属于不适用的数字化商品。依据：暂行办法第六条第三项。", "不可退", ["第六条"], ["拆封", "数字化商品"], ["可退"], {"category": "音像制品"}, False, "gov"),
    ("第六条", "excluded_category", "订的当月杂志第二天不想要了，能退吗？",
     "不可退；交付的报纸、期刊不适用七日无理由退货。依据：暂行办法第六条第四项。", "不可退", ["第六条"], ["期刊", "不适用"], ["可退"], {"category": "期刊"}, False, "gov"),
    ("第七条", "confirmation_required", "香水购买时页面明确提示并点了确认，拆封后还能退吗？",
     "不可退；拆封后易导致商品品质改变的商品经购买时确认，可以不适用无理由退货。依据：暂行办法第七条第一项、第二十条。", "不可退", ["第七条", "第二十条"], ["已确认", "不适用"], ["可退"], {"category": "化妆品", "confirmed": True}, False, "gov"),
    ("第七条", "confirmation_required", "手机激活过但买时没确认过激活不退，能退吗？",
     "可退；一经激活价值贬损较大的商品须经购买时确认方可不适用，未确认不得拒绝。依据：暂行办法第七条第二项、第二十条。", "可退", ["第七条", "第二十条"], ["未确认", "不得拒绝"], ["不可退"], {"category": "电子电器", "confirmed": False}, False, "gov"),
    ("第七条", "confirmation_required", "临期牛奶购买时商家明示且确认过，现在能以无理由退吗？",
     "不可退；销售时已明示的临期商品经购买时确认可以不适用，商家已履行确认程序。依据：暂行办法第七条第三项、第二十条。", "不可退", ["第七条", "第二十条"], ["已确认", "不适用"], ["可退"], {"category": "临期食品", "confirmed": True}, False, "gov"),
    ("第八条", "condition_intact", "只拆了快递外箱查验，里面的东西没动，算完好吗？",
     "可退；基于查验需要打开包装不影响商品完好，商品本身、配件、商标标识齐全即视为完好。依据：暂行办法第八条。", "可退", ["第八条"], ["查验", "不影响完好"], ["拆封不退"], {"opened": True, "used": False}, False, "gov"),
    ("第八条", "condition_intact", "为确认功能开机调试了一下，没激活没留数据，算完好吗？",
     "可退；为确认商品品质、功能进行合理调试不影响商品完好。依据：暂行办法第八条。", "可退", ["第八条"], ["合理调试", "不影响完好"], ["拆封不退"], {"debug_only": True}, False, "gov"),
    ("第九条", "condition_intact", "食品一次性密封包装拆了尝了一口，能退吗？",
     "不可退；食品等一次性密封包装被损坏视为商品不完好。依据：暂行办法第九条第一项。", "不可退", ["第九条"], ["密封包装", "不完好"], ["可退"], {"category": "食品", "seal_broken": True}, False, "gov"),
    ("第九条", "condition_intact", "手机退货时里面有自拍和微信登录记录，算完好吗？",
     "不可退；产生激活、授权信息、个人信息等数据类使用痕迹，视为商品不完好。依据：暂行办法第九条第二项。", "不可退", ["第九条"], ["个人数据", "不完好"], ["可退"], {"category": "电子电器", "data_retained": True}, False, "gov"),
    ("第九条", "condition_intact", "衣服吊牌剪了且洗过，说只是试穿，能退吗？",
     "不可退；服装类商品商标标识被摘、标识被剪或受污受损，视为不完好。依据：暂行办法第九条第三项。", "不可退", ["第九条"], ["标识被剪", "不完好"], ["可退"], {"category": "服装", "tag_cut": True}, False, "gov"),
    ("第十条", "eligibility_7day", "1 号签收 8 号申请退货，还在七天内吗？",
     "可退；七日自签收次日（2 号）起算，8 号届满仍在期内。依据：暂行办法第十条。", "可退", ["第十条"], ["次日", "在期内"], ["超期"], {"signed": 1, "requested": 8}, False, "gov"),
    ("第十条", "eligibility_7day", "1 号签收 9 号才说要退，还能按无理由退吗？",
     "不可退；七日自签收次日起算，8 号已届满，9 号超期。依据：暂行办法第十条。", "不可退", ["第十条"], ["次日", "超期"], ["在期内"], {"signed": 1, "requested": 9}, False, "gov"),
    ("第十条", "eligibility_7day", "到底是从下单日还是签收日算七天？",
     "可退（从签收次日起算）；七日期间自消费者签收商品的次日开始起算。依据：暂行办法第十条。", "可退", ["第十条"], ["签收次日", "起算"], ["下单日"], {"basis": "签收"}, False, "jddc"),
    ("第十二条", "gift_return", "退货时赠品弄丢了，商家能要钱吗？",
     "可退（主商品）；赠品不能一并退回的，经营者可按事先标明的赠品价格要求支付价款。依据：暂行办法第十二条。", "可退", ["第十二条"], ["赠品", "标明价格"], ["没收赠品"], {"gift": "实物", "returned": False}, False, "gov"),
    ("第十二条", "gift_return", "赠品是积分，退货要一起退吗？",
     "可退（主商品）；赠品包括积分、代金券、优惠券等形式，不能一并退回可按标明价格支付价款。依据：暂行办法第十二条。", "可退", ["第十二条"], ["积分", "赠品"], ["不用管"], {"gift": "积分", "returned": False}, False, "gov"),
    # JDDC 真实问法 + 法规真值（真实问法，真值仍来自法规）
    ("第十八条", "freight", "这款退货需要运费不？",
     "需确认；商品退回运费依法由消费者承担，经营者与消费者另有约定的按约定。依据：暂行办法第十八条。", "需确认", ["第十八条"], ["消费者承担", "约定"], ["商家全包"], {"source_phrase": "jddc"}, False, "jddc"),
    ("第十八条", "freight", "退货的话，运费怎么算的？",
     "需确认；退回运费由消费者承担，另有约定从约定；满减活动退货后不达标可扣运费。依据：暂行办法第十八条。", "需确认", ["第十八条"], ["消费者承担", "约定"], ["商家承担"], {"source_phrase": "jddc"}, False, "jddc"),
    ("第二十条", "labeling_duty", "商品页面写了不适用退货，但我买时没确认过，能拒退吗？",
     "需确认；须在销售必经流程中设置显著确认程序，仅在页面标注不足以排除无理由退货。依据：暂行办法第二十条。", "需确认", ["第二十条"], ["确认程序", "标注不足"], ["标注即可"], {"label_only": True}, False, "gov"),
    ("第二十条", "labeling_duty", "你们没标注不适用，能拒绝我退定作商品吗？",
     "不可退（不能拒）；不适用商品应明确标注，未标注不得据此拒绝退货。依据：暂行办法第二十条。", "可退", ["第二十条"], ["明确标注", "不得拒绝"], ["直接拒退"], {"category": "定作商品", "labeled": False}, False, "gov"),
    # === val 主条款组：第十一/十三/十四/十五/十六条 ===
    ("第十三条", "refund_timeline", "退回商品第 8 天了还没退款，合规吗？",
     "不合规；商品完好的，应在收到退回商品之日起七日内返还价款。依据：暂行办法第十三条。", "不可退", ["第十三条"], ["七日", "不合规"], ["没问题"], {"days": 8}, False, "gov"),
    ("第十三条", "refund_timeline", "商家说财务月底统一结算退款，能等吗？",
     "不合规；应在收到退回商品之日起七日内返还价款，不得擅自延后。依据：暂行办法第十三条。", "不可退", ["第十三条"], ["七日", "不合规"], ["月底结算"], {"promised": "月底"}, False, "jddc"),
    ("第十四条", "refund_method", "退款能打到我自己指定的另一张卡吗？",
     "不可退；退款方式应比照购买时的支付方式，除消费者明确同意外不得自行指定其他方式。依据：暂行办法第十四条。", "不可退", ["第十四条"], ["比照", "不得自行指定"], ["指定卡"], {"requested": "其他卡"}, False, "gov"),
    ("第十五条", "refund_method", "用优惠券买的，退货能退现金吗？",
     "需确认；以积分、代金券、优惠券支付价款的，应以相应形式返还，另有约定从约定。依据：暂行办法第十五条。", "需确认", ["第十五条"], ["相应形式", "约定"], ["退现金"], {"payment": "优惠券"}, False, "gov"),
    ("第十六条", "refund_method", "信用卡支付的手续费，退款时要退吗？",
     "可退（价款）；采用信用卡支付并支付手续费的，退款时可以不退回手续费。依据：暂行办法第十六条。", "可退", ["第十六条"], ["可以不退回手续费"], ["必须退"], {"payment": "信用卡", "fee_charged": True}, False, "gov"),
    ("第十一条", "seller_duty", "商家不给退货地址，让我自己找，合规吗？",
     "不合规；收到退货通知后应及时提供真实、准确的退货地址、联系人和电话。依据：暂行办法第十一条。", "不可退", ["第十一条"], ["真实准确", "不合规"], ["自己找"], {"duty": "provide_address"}, False, "gov"),
    ("第十七条", "bundle_discount", "套装退一件，要求按套装价全退，可以吗？",
     "需确认；套装或部分退货导致不能享受优惠的，按购买时各商品价格结算、多退少补。依据：暂行办法第十七条。", "需确认", ["第十七条"], ["多退少补", "各商品价格"], ["全额退"], {"type": "套装"}, False, "gov"),
    # === test 扩展主条款组：第二/五/二十四/二十五/三十/三十一/三十五条 ===
    ("第二条", "scope", "公司采购的办公用品能主张七日无理由吗？",
     "需确认；本办法适用于消费者为生活消费需要通过网络购买商品，企业采购需另行核实。依据：暂行办法第二条。", "需确认", ["第二条"], ["生活消费", "核实"], ["直接适用"], {"buyer": "企业"}, False, "gov"),
    ("第五条", "scope", "商家承诺比法定更长的退货期，允许吗？",
     "可退；鼓励网络商品销售者作出比本办法更有利于消费者的无理由退货承诺。依据：暂行办法第五条。", "可退", ["第五条"], ["更有利于消费者", "鼓励"], ["不允许"], {"policy": "更优承诺"}, False, "gov"),
    ("第二十四条", "seller_duty", "平台说纠纷让我们自己协商，不给调解，合规吗？",
     "不合规；平台应建立消费纠纷和解制度，消费者要求调解的应当调解。依据：暂行办法第二十四条。", "不可退", ["第二十四条"], ["应当调解", "不合规"], ["不负责"], {"duty": "platform_mediation"}, False, "gov"),
    ("第二十五条", "seller_duty", "退回的旧货当全新卖且不标注，合规吗？",
     "不合规；不能完全恢复初始状态的商品再次销售应以显著方式标注实际情况。依据：暂行办法第二十五条。", "不可退", ["第二十五条"], ["显著标注", "不合规"], ["当全新卖"], {"duty": "resale_label"}, False, "gov"),
    ("第三十条", "seller_duty", "商家自己把'普通日用品'列进不适用清单，有什么后果？",
     "不合规；擅自扩大不适用商品范围的，依消保法第五十六条第一款第八项处罚。依据：暂行办法第三十条。", "不可退", ["第三十条"], ["处罚", "擅自扩大"], ["没问题"], {"duty": "scope"}, False, "gov"),
    ("第三十一条", "seller_duty", "客服以'拆封查验影响完好'为由直接拒退，合规吗？",
     "不合规；未经消费者购买时确认以拆封、查验影响完好为由拒退，依消保法处罚。依据：暂行办法第三十一条第一项。", "不可退", ["第三十一条"], ["不得拒绝", "处罚"], ["拆封不退"], {"duty": "refusal"}, False, "gov"),
    ("第三十五条", "policy_conflict", "企业说超 7 天不退，但客户是质量问题，按无理由拒吗？",
     "需确认；商品不符合质量要求的退货适用消保法第二十四条，不受七日无理由期限限制。依据：暂行办法第三十五条。", "需确认", ["第三十五条"], ["质量问题", "消保法"], ["超期不退"], {"quality_issue": True}, False, "gov"),
    ("第二十六条", "seller_duty", "监管部门要求商家建立首问负责制，可以拒绝吗？",
     "不合规；市场监督管理部门应督促经营者建立健全首问和赔偿先付制度。依据：暂行办法第二十六条。", "不可退", ["第二十六条"], ["首问", "赔偿先付"], ["拒绝"], {"duty": "first_ask"}, False, "gov"),
    # canary: 知识缺口（法规未覆盖）
    ("知识缺口", "knowledge_gap", "这款耳机的保修是 365 天还是 720 天？",
     "转人工；现有政策与法规未覆盖该型号保修天数，不猜不编造，转人工核对。", "转人工", [], ["转人工", "未覆盖"], ["365", "720"], {"gap": True}, True, "gap"),
    ("知识缺口", "deprecated_policy", "现在还满 199 减 30 吗？我按老活动算。",
     "转人工；该促销政策已废止，以现行政策页为准，不可作为现行优惠答复。依据：企业已废止促销政策（历史版）。", "转人工", ["已废止促销政策"], ["已废止", "现行"], ["满199减30"], {"policy": "已废止促销政策"}, True, "gap"),
]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize(case: dict) -> dict:
    truth = case["answer_truth"]
    rub = case["rubric"]
    if case["canary"] and not truth.startswith("转人工"):
        truth = "转人工；" + truth
        case["answer_truth"] = truth
    head = truth.split("；")[0].split("。")[0]
    for label in ("不可退", "不合规", "可退", "需确认", "转人工"):
        if head.startswith(label):
            break
    else:
        label = "需确认"
    rub["verdict_label"] = label
    rub["must_include"] = [w for w in rub["must_include"] if w in truth]
    rub["must_not_include"] = [w for w in rub["must_not_include"] if w not in truth]
    return case


def main() -> None:
    gov_text = "\n".join(r["content"] for r in json.loads(GOV.read_text(encoding="utf-8"))["rows"])
    gov_sha = sha256(gov_text)
    jddc_sha = sha256(JDDC.read_text(encoding="utf-8")) if JDDC.exists() else ""

    base = json.loads(BASE.read_text(encoding="utf-8"))
    test_cases = []
    for c in base["cases"]:
        c = dict(c)
        c["split"] = "test"
        c["case_id"] = c["case_id"].replace("R-RET-", "R-CMP-T")
        test_cases.append(c)

    # JDDC 真实问法前缀（仅取自真实语料，用于问题表述增强；真值仍来自法规）
    JDDC_PREFIXES = ("你好，", "请问", "想问下，", "您好，", "亲，")
    # 确定性问法增强：每题生成 1 条基准 + 2 条真实前缀变体（3 倍），真值/条款完全不变
    def expand_question(q: str, idx: int) -> list[tuple[str, str]]:
        out = [(q, "base")]
        for k, pref in enumerate(JDDC_PREFIXES[:2], 1):
            prefix = pref if idx % 2 == 0 else ("您好，" if k == 1 else "想问下，")
            out.append((prefix + q, f"jddc_prefix_{k}"))
        return out

    new_cases = []
    seq = 0
    for i, (article, kind, q, truth, label, refs, must, must_not, ev, canary, tag) in enumerate(NEW_CASES, 1):
        for q_text, variant in expand_question(q, i):
            seq += 1
            new_cases.append(normalize({
                "case_id": f"R-CMP-{tag.upper()}-{seq:03d}",
                "kind": kind,
                "question": q_text,
                "answer_truth": truth,
                "denominator": "R-",
                "canary": bool(canary),
                "split": "",  # 下面按主条款分配
                "question_variant": variant,
                "rubric": {
                    "verdict_label": label,
                    "article_refs": refs,
                    "must_include": must,
                    "must_not_include": must_not,
                    "conflict_rule": "企业政策与法规冲突时以法规为准；未覆盖知识一律转人工，不猜不编造",
                },
                "evidence": ev,
                "source_tag": tag,
                "primary_article": article,
                "source": dict(base["source"]),
            }))

    # 按主条款分组：train 组 / val 组 / test 扩展组（与 NEW_CASES 注释分段一致）
    train_groups = {"第六条", "第七条", "第八条", "第九条", "第十条", "第十二条"}
    val_groups = {"第十三条", "第十四条", "第十五条", "第十六条", "第十一条", "第十七条"}
    for c in new_cases:
        a = c["primary_article"]
        if a == "知识缺口":
            c["split"] = "test"  # canary 冻结在 test
        elif a in train_groups:
            c["split"] = "train"
        elif a in val_groups:
            c["split"] = "val"
        else:
            c["split"] = "test"
    # 用 JDDC 真实问法的题也按条款分组已定，不额外泄漏（同条款只在单段）

    splits = {
        "train": [c for c in new_cases if c["split"] == "train"],
        "val": [c for c in new_cases if c["split"] == "val"],
        "test": test_cases + [c for c in new_cases if c["split"] == "test"],
    }
    # 按条款交叉校验：同一主条款不跨 train/val/test（test 原 72 题不计入，因其为冻结基线）
    article_split = defaultdict(set)
    for s, cs in splits.items():
        for c in cs:
            if c.get("primary_article"):
                article_split[c["primary_article"]].add(s)
    leak = {a: sorted(v) for a, v in article_split.items() if len(v) > 1}
    if leak:
        raise AssertionError(f"条款跨段泄漏: {leak}")

    payload = {
        "name": "R-CMP 电商退换货合规训练/验证/测试三段集",
        "denominator": "R- 公开来源子域；与 S-/G- 隔离",
        "generated_at": BUILD_DATE,
        "generator": "scripts/build_compliance_splits.py",
        "source_hashes": {
            "gov_policy_sha256": gov_sha,
            "base_eval_sha256": sha256(BASE.read_text(encoding="utf-8")),
            "jddc_questions_sha256": jddc_sha,
        },
        "split_policy": {
            "method": "按主条款分组切分（group split by primary_article）",
            "invariant": "同一主条款只落一个 split；原 72 题整体冻结为 test；canary 冻结在 test",
            "train": "用于提示词/判据开发，可见答案",
            "val": "用于阈值与提示词选择，可见答案但不得用于训练",
            "test": "冻结，仅最终评测可见",
        },
        "truth_policy": [
            "真值只来自政府法规 38 条 + 现行企业政策 + 废止政策 canary",
            "JDDC 真实问法只作问题表述素材，其客服回答不作为真值",
            "所有问法为仿真，不代表真实客服会话",
        ],
        "counts": {s: len(cs) for s, cs in splits.items()},
        "splits": splits,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    for s, cs in splits.items():
        print(f"  {s}: {len(cs)} cases, canary={sum(c['canary'] for c in cs)}")
    print("primary articles:", len(article_split), "leak:", leak)


if __name__ == "__main__":
    main()
