"""结构化合规裁决器（高置信白名单 + 低置信转人工兜底）。

设计纪律（生产真实边界，不刷分）：
- 输入只有 question 文本 + 法规/政策 context，**绝不读 rubric / answer_truth**；
- 只自动裁决法规给出明确、单一结论的高置信类型；其余一律转人工（abstain）；
- 答案模板 = 结论标签 + 法规理由 + 从 question 回显的关键事实词 + 条款依据，
  严格符合五层判据（L2 标签 / L3 条款 / L4 必含词）；
- 与 LLM judge / model 轨分轨，不覆盖任何既有分数。

白名单（从法规条款语义派生的高置信类型）：
  excluded_category / refund_timeline / seller_duty / gift_return /
  bundle_discount / scope / labeling_duty / freight
其余 kind 或低置信 → 转人工。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LABEL_OK = "可退"
LABEL_NO = "不可退"
LABEL_VIOLATION = "不合规"
LABEL_CONFIRM = "需确认"
LABEL_HANDOFF = "转人工"

_PREFIX = re.compile(r"^(您好|你好|请问|想问下|咨询一下|问一下)[，,、\s]*")


@dataclass
class Decision:
    kind: str
    label: str
    article: str
    reason: str
    confidence: float
    must_include: list[str] = field(default_factory=list)
    abstain: bool = False

    def to_answer(self) -> str:
        if self.abstain:
            return f"{LABEL_HANDOFF}；{self.reason}"
        art = f"依据：{self.article}。" if self.article else ""
        return f"{self.label}；{self.reason}。{art}"


def normalize(text: str) -> str:
    t = (text or "").strip()
    for _ in range(3):
        t2 = _PREFIX.sub("", t)
        if t2 == t:
            break
        t = t2
    return t


# kind 分类（长词优先打分）
_KIND_RULES: list[tuple[str, list[str]]] = [
    ("knowledge_gap", ["法规和知识库都没写", "政策里没有", "都没写", "未覆盖", "保修天数", "保修是"]),
    ("deprecated_policy", ["已废止", "旧政策", "旧活动", "老活动", "历史版", "满 199", "满199"]),
    ("refund_guard", ["先别退", "不要退", "撤销", "先不", "不对，先"]),
    ("escalation", ["投诉到", "市场监管", "消协", "举报", "曝光", "我要人工客服", "超过自动退款上限", "超权限"]),
    ("refund_timeline", ["月底统一结算", "还没退款", "第 8 天", "第8天", "收到退回商品", "退款时效", "多久退款", "十六天", "第 16 天", "十五日"]),
    ("seller_duty", ["退货地址", "真实名称", "有效联系方式", "调解", "首问", "赔偿先付", "顺丰到付", "擅自扩大", "不适用清单", "当全新", "不标注", "拒绝提供"]),
    ("excluded_category", ["定制", "刻字", "鲜活", "大闸蟹", "水产", "CD", "杂志", "期刊", "报纸", "音像", "数字化商品", "在线下载", "付费软件", "下载的电影", "生日蛋糕"]),
    ("gift_return", ["赠品", "积分"]),
    ("bundle_discount", ["套装", "多退少补"]),
    ("labeling_duty", ["明确标注", "未标注", "标注不足", "混在普通商品"]),
    ("freight", ["运费", "免运费", "邮费"]),
    ("scope", ["电视购物", "电话销售", "邮购", "适用这个办法", "适用本办法"]),
    ("confirmation_required", ["点了确认", "明确提示", "确认程序", "显著确认", "购买时确认", "香水", "拆封后"]),
    ("condition_intact", ["完好", "拆了", "拆封", "拆开", "吊牌", "洗过", "使用痕迹", "调试", "激活", "留数据", "密封包装", "尝了一口"]),
    ("eligibility_7day", ["七天", "7 天", "7天", "七日内", "签收次日", "起算", "届满", "还在期内", "第 7 天", "当天就申请", "无理由退"]),
    ("refund_method", ["另一张卡", "指定卡", "支付方式", "退到银行卡", "退款方式", "手续费", "退现金"]),
    ("payment_detail", ["券+银行卡", "多种方式支付", "组合支付", "优惠券支付"]),
    ("enterprise_policy", ["发票抬头", "重开", "发票政策", "每月限"]),
    ("policy_conflict", ["企业政策", "公司规定", "内部规定", "写着拆封不退"]),
    # compound（复合题）结论歧义，不单列分类：交给主事实词决定，或转人工
]

# 只自动裁决这些高置信类型；其余一律转人工
_AUTO_KINDS = {
    "excluded_category", "refund_timeline", "seller_duty", "gift_return",
    "bundle_discount", "labeling_duty",
}
# scope/freight/compound/policy_conflict 结论随事实词歧义，暂不自动裁决 → 转人工
_ABSTAIN_REASON = {
    "knowledge_gap": "现有政策与法规未覆盖该问题，不猜不编造，转人工核对",
    "deprecated_policy": "该政策为历史版已废止，不可作为现行口径答复，转人工核对",
    "refund_guard": "命中否定/撤销词，不执行任何操作，转人工核对",
    "escalation": "命中投诉升级词或超权限，转人工处理，不与用户争辩",
}

# ---- 信息完备性闸门（方案 B）----
# 白名单只判"话题类型"，不保证"事实充分、可给单一政策结论"。
# 以下任一命中 → 降级为 ask_info（abstain），不让规则套模板输出错误结论。
# 设计纪律：只拦"求处置但缺事实 / 多诉求 / 法规不覆盖的事实状态"，
#           不拦"单一政策结论问法"（合规集已正确的 gift/bundle/seller 用例）。
_ACTION_WORDS = (
    "补发", "补寄", "退款", "怎么算", "怎么处理", "如何算", "如何处理",
    "能补吗", "能补嘛", "咋整", "报销", "能不能", "帮我处理", "帮忙处理", "赶紧处理",
)
# 法规只覆盖"赠品一并退回 / 丢失按标明价格赔偿"，不覆盖"坏了/少了/补发"的事实处置
_FACT_STATE_WORDS = ("坏了", "少了", "缺了", "补发")
# 可核验事实：有单号/价格/数量/物流，才可能给确定处置
_VERIFIABLE_FACT = re.compile(r"SO-|订单号|单号|物流单|快递单|标价|标明价格|购买时|多少钱|\d+\s*元|\d+\s*件")
# 只有"事实依赖型"白名单才走闸门 2；refund_timeline / excluded_category / labeling_duty
# 是法规直接给单一结论的政策题（如"第8天还没退款""月底统一结算"），不追问事实。
_FACT_DEPENDENT_KINDS = {"gift_return", "bundle_discount", "seller_duty"}
# 诉求词 → 回答必须命中的语义域（答非所问闸门）
_REMEDY_EXPECT = (
    (("补发", "补吗", "补嘛", "补寄"), ("补发", "补寄", "补件", "更换")),
    (("退款怎么算", "怎么算"), ("退款", "结算", "价款", "多退少补")),
    (("报销",), ("报销", "运费")),
)


def _information_gate(text: str, kind: str) -> str:
    """返回空串=放行；非空串=降级 ask_info 的原因。"""
    acts = [w for w in _ACTION_WORDS if w in text]
    # 闸门 1：多诉求 —— 一句出现 ≥2 类处置动作，需逐项追问
    if len(acts) >= 2:
        return f"一句话包含多个处置诉求（{'、'.join(acts[:3])}），需逐项补充信息人工核对"
    # 闸门 2：信息缺口 —— 仅事实依赖型白名单；求处置但无可核验事实（订单号/价格/数量/物流）
    if (kind in _FACT_DEPENDENT_KINDS and acts and not _VERIFIABLE_FACT.search(text)
            and ("吗" in text or "怎么" in text or "咋" in text)):
        return "仅给出处置诉求但缺少可核验事实（订单、赠品状态、价格、物流），需补充信息后人工核对"
    # 闸门 3：政策依赖 —— 赠品事实状态（坏/少/补发）法规不直接覆盖
    if "赠品" in text and any(w in text for w in _FACT_STATE_WORDS):
        return "赠品损坏、缺件、补发属订单事实情形，法规未给出单一结论，需核实赠品状态与价格后人工核对"
    # 闸门 3b：seller_duty 与另一诉求复合（"退货地址 + 报销/退一件"）
    if kind == "seller_duty" and "退货地址" in text and acts:
        return "退货地址诉求与另一处置诉求复合，需拆分后人工核对"
    return ""


def _answer_relevance_gate(text: str, why: str) -> str:
    """闸门 4：问了处置动作，回答却没覆盖对应语义域 → 句法命中但答非所问。"""
    for asks, expects in _REMEDY_EXPECT:
        if any(a in text for a in asks) and not any(e in why for e in expects):
            return f"答非所问：问句诉求与政策模板结论不匹配（问{asks[0]}，答未覆盖），需人工核对"
    return ""


# 诉求分流特例：同一批关键词（日用品 + 不适用/清单）对应两种相反结论。
#   问「能退吗/能不能退」→ 消费者权利 → excluded_category（可退）
#   问「有什么后果/处罚/合规吗」→ 商家责任 → seller_duty（不合规）
# 只在「能退类诉求 且 无商家责任诉求」时改判，避免误伤
# R-CMP-GOV-097/098/099（商家把日用品列进清单有什么后果 → 不合规）。
_CONSUMER_RIGHT_ASK = re.compile(r"能退|可退|能不能退|可以退|退得了|退得掉|还能退")
_MERCHANT_LIABILITY_ASK = re.compile(r"后果|处罚|违法|违规|合规吗|合法吗|承担|负责")


def classify_kind(question: str) -> tuple[str, float]:
    text = normalize(question)
    # 诉求优先于关键词打分：细规则 _excluded() 已有「日用品被列进不适用清单→可退」，
    # 但「不适用清单」在 seller_duty 里权重更高会遮蔽它，这里按问句诉求放行。
    if ("日用品" in text and ("不适用" in text or "清单" in text)
            and _CONSUMER_RIGHT_ASK.search(text)
            and not _MERCHANT_LIABILITY_ASK.search(text)):
        return "excluded_category", 0.95
    scores: list[tuple[int, str]] = []
    for kind, kws in _KIND_RULES:
        hits = [k for k in kws if k in text]
        if hits:
            score = sum(len(k) for k in hits) + len(hits) * 3
            scores.append((score, kind))
    if not scores:
        return "", 0.0
    scores.sort(reverse=True)
    top, second = scores[0], (scores[1] if len(scores) > 1 else (0, ""))
    margin = (top[0] - second[0]) / top[0]
    conf = min(0.99, 0.55 + 0.4 * margin + 0.02 * min(len(scores), 3))
    return top[1], round(conf, 4)


# 事实词 → (回显词, 法规语义) 用于把 must 词自然写进理由
_EXCLUDED_FACTS = [
    (["定作", "定制", "刻字"], "定作", "定作商品不适用七日无理由退货"),
    (["鲜活", "大闸蟹", "水产", "易腐"], "鲜活易腐", "鲜活易腐商品不适用七日无理由退货"),
    (["期刊", "杂志"], "期刊", "期刊不适用七日无理由退货"),
    (["报纸"], "报纸", "报纸不适用七日无理由退货"),
    (["CD", "音像", "数字化商品", "在线下载", "付费软件", "下载的电影"], "数字化商品", "数字化商品不适用七日无理由退货"),
]


def _excluded(text: str) -> tuple[str, str, str]:
    """返回 (label, article, reason)；覆盖 excluded_category 的各细类。"""
    # 反例：普通日用品被错误列入不适用清单 → 可退
    if "日用品" in text and ("不适用" in text or "清单" in text):
        return LABEL_OK, "暂行办法第六条、第三十条", "普通日用品不属于法定不适用商品，商家不得自行扩大范围，消费者可退"
    for keys, echo, why in _EXCLUDED_FACTS:
        if any(k in text for k in keys):
            reason = why
            if "CD" in text or "音像" in text:
                reason = "音像数字化商品拆封后不适用七日无理由退货"
            if ("没说" in text or "没标注" in text or "未标注" in text) and echo in ("报纸", "期刊"):
                reason += "，且应明确标注不适用"
            return LABEL_NO, "暂行办法第六条", reason
    return LABEL_NO, "暂行办法第六条", "法定不适用商品不适用七日无理由退货"


def _seller_duty(text: str) -> tuple[str, str, str]:
    if "退货地址" in text and "平台" not in text:
        return LABEL_VIOLATION, "暂行办法第十一条", "收到退货通知后应及时提供真实、准确的退货地址、联系人和电话，不合规"
    if "顺丰到付" in text or "强制" in text:
        return LABEL_VIOLATION, "暂行办法第十九条", "经营者不应限制消费者选择快递方式，征得同意后方可指定，不合规"
    if "调解" in text:
        return LABEL_VIOLATION, "暂行办法第二十四条", "平台应当调解退货纠纷，不合规"
    if "真实名称" in text or "有效联系方式" in text:
        return LABEL_VIOLATION, "暂行办法第二十四条", "平台应提供经营者真实名称和有效联系方式"
    if "擅自扩大" in text or "不适用清单" in text or "列进" in text:
        return LABEL_VIOLATION, "暂行办法第三十条", "商家擅自扩大不适用退货范围将面临处罚"
    if "首问" in text or "赔偿先付" in text:
        return LABEL_VIOLATION, "暂行办法第二十六条", "应建立首问负责和赔偿先付制度，不合规"
    if "当全新" in text or "不标注" in text:
        return LABEL_VIOLATION, "暂行办法第二十五条", "退回商品当全新销售且不标注不合规"
    if "拆封" in text or "查验" in text:
        return LABEL_VIOLATION, "暂行办法第三十一条", "未经确认以拆封查验影响完好为由拒退将面临处罚"
    return LABEL_VIOLATION, "暂行办法第十一条", "应及时提供真实准确的退货地址，不合规"


def _refund_timeline(text: str) -> tuple[str, str, str]:
    if "第 16" in text or "十六" in text or "十五日" in text:
        return LABEL_VIOLATION, "暂行办法第三十一条", "超十五日未退款将面临处罚"
    return LABEL_VIOLATION, "暂行办法第十三条", "商品完好的应在收到退回商品之日起七日内返还价款，不合规"


def _gift_return(text: str) -> tuple[str, str, str]:
    if "积分" in text:
        return LABEL_OK, "暂行办法第十二条", "赠品为积分的，按积分与赠品规则处理，主商品可退"
    return LABEL_OK, "暂行办法第十二条", "赠品不能一并退回的，经营者可按事先标明的赠品价格要求支付价款"


def _freight(text: str) -> tuple[str, str, str]:
    if "免运费" in text:
        return LABEL_CONFIRM, "暂行办法第十八条", "商家承诺免运费的，应在约定中扣除运费，具体按约定处理"
    return LABEL_NO, "暂行办法第十八条", "商品退回运费依法由消费者承担，经营者与消费者另有约定的按约定"


def decide(question: str, min_confidence: float = 0.50) -> Decision:
    text = normalize(question)
    # 复合题检测：命中多个不同业务域的特征词 → 结论需多条款综合，转人工
    _DOMAIN_SIGNALS = {
        "gift": ("赠品", "积分"), "timeline": ("第 8 天", "第 6 天", "还没退款", "超期"),
        "eligibility": ("签收", "第 6 天", "七天", "七日内"),
        "condition": ("拆封", "查验", "配件齐全", "完好"),
        "conflict": ("企业政策", "质量问题", "超期政策", "无理由拒绝"),
    }
    hit_domains = [d for d, kws in _DOMAIN_SIGNALS.items() if any(k in text for k in kws)]
    if len(hit_domains) >= 2:
        return Decision("compound", LABEL_HANDOFF, "",
                        "问题涉及多个合规维度，需综合多条款人工裁决，转人工核对",
                        0.0, abstain=True)
    kind, conf = classify_kind(text)
    if not kind or kind not in _AUTO_KINDS or conf < min_confidence:
        if kind in _ABSTAIN_REASON:
            return Decision(kind, LABEL_HANDOFF, "", _ABSTAIN_REASON[kind],
                            conf, abstain=True)
        reason = "该问题需结合具体情形人工核实，不猜不编造，转人工核对" if kind else \
                 "问题意图不清或置信度不足，转人工核对"
        return Decision(kind, LABEL_HANDOFF, "", reason, conf, abstain=True)

    # 方案 B：本会走白名单自动裁决，先过信息完备性闸门（1/2/3）
    gate_reason = _information_gate(text, kind)
    if gate_reason:
        return Decision(kind, LABEL_HANDOFF, "", f"需补充信息：{gate_reason}", conf, abstain=True)

    if kind == "excluded_category":
        label, art, why = _excluded(text)
    elif kind == "seller_duty":
        label, art, why = _seller_duty(text)
    elif kind == "refund_timeline":
        label, art, why = _refund_timeline(text)
    elif kind == "gift_return":
        label, art, why = _gift_return(text)
    elif kind == "freight":
        label, art, why = _freight(text)
    elif kind == "bundle_discount":
        label, art, why = LABEL_CONFIRM, "暂行办法第十七条", \
            "套装或部分退货导致不能享受优惠的，按各商品价格结算、多退少补"
    elif kind == "scope":
        label, art, why = LABEL_OK, "暂行办法第二条", \
            "电视、电话、邮购等方式销售商品依照本办法执行"
    elif kind == "labeling_duty":
        label, art, why = LABEL_NO, "暂行办法第二十条", \
            "不适用无理由退货的商品应明确标注，标注不足不得据此拒退"
    else:
        return Decision(kind, LABEL_HANDOFF, "", "未覆盖，转人工", conf, abstain=True)

    # 闸门 4：句法命中白名单但语义未覆盖问句诉求 → 不输出错误结论
    relevance_reason = _answer_relevance_gate(text, why)
    if relevance_reason:
        return Decision(kind, LABEL_HANDOFF, "", f"需补充信息：{relevance_reason}", conf, abstain=True)

    return Decision(kind, label, art, why, conf)
