"""客服高频共性问答类型与工具映射（单一来源）。

本模块只承载分类口径，不做检索、不做执行。
脚本 scripts/build_common_qa_taxonomy.py 与编排层共用这里的表，避免两边口径漂移。
"""
import re

# 分类优先级：分数相同时，高优先级类型胜出（如“投诉快递太慢”应归投诉而非物流）。
PRIORITY = {
    "external_action": 110, "complaint_urgent": 100, "human_handoff": 90, "return_eligibility": 85,
    "refund_return": 80, "exchange": 80, "invoice": 80, "after_sales_progress": 80,
    "quality_issue": 75, "address_change": 70, "order_cancel": 70,
    "service_appointment": 70, "review_cashback": 70, "promotion_inquiry": 65,
    "account": 60, "payment_ecard": 60, "product_recommend": 55,
    "logistics": 50, "order_status": 50, "product_knowledge": 40,
    "small_talk": 10,
}

# 高频共性问答类型：每类给中文名、匹配关键词、默认工具白名单、说明。
CATEGORIES = {
    "refund_return": {
        "zh": "退款/退货/退款进度",
        "keywords": ["退款", "退货", "退回", "退掉", "退钱", "退单", "申请退", "退么", "退吗", "能退", "可退", "track refund", "refund", "return"],
        "tools": ["verify_order", "get_refund_status", "create_after_sales",
                  "execute_refund", "create_handoff"],
        "note": "资金写仅 execute_refund 且 ≤100 元；其余建售后单/查进度。",
    },
    "logistics": {
        "zh": "物流轨迹/配送时效/收不到货",
        "keywords": ["物流", "快递", "发货", "配送", "送到", "收不到", "运单", "轨迹", "到货", "几天到", "什么时候发", "什么时候到", "多久发", "明天发", "delivery", "track order", "shipping"],
        "tools": ["get_logistics", "verify_order"],
        "note": "只读；无外部承运商 API 时返回本地沙库轨迹并标记 source=sandbox。",
    },
    "order_status": {
        "zh": "订单状态/订单金额核验",
        "keywords": ["订单状态", "查订单", "订单号", "订单进度", "我的订单", "order status", "track order"],
        "tools": ["verify_order"],
        "note": "只读，数字必须来自核验服务。",
    },
    "exchange": {
        "zh": "换货/调换/换新",
        "keywords": ["换货", "换新", "调换", "换一个", "换一台", "换个", "exchange"],
        "tools": ["create_exchange_request", "verify_order"],
        "note": "先核验订单再建 pending 申请，不自动改履约；verify_order 为只读。",
    },
    "invoice": {
        "zh": "发票开具/发票查验",
        "keywords": ["发票", "开票", "开具", "电子发票", "增值税", "invoice"],
        "tools": ["create_invoice_request", "get_invoice_status", "verify_order"],
        "note": "先核验订单再建 pending 申请；不对税务系统做外部调用；verify_order 为只读。",
    },
    "address_change": {
        "zh": "修改收货地址",
        "keywords": ["改地址", "修改地址", "更改地址", "收货地址", "换地址", "地址改为", "shipping address"],
        "tools": ["create_address_change_request", "verify_order"],
        "note": "先核验订单再建 pending 申请，不直接改订单地址；verify_order 为只读。",
    },
    "order_cancel": {
        "zh": "取消订单/取消费用",
        "keywords": ["取消订单", "取消下单", "不想要了", "取消购买", "取消费", "cancel order", "cancellation fee"],
        "tools": ["create_cancel_request", "verify_order"],
        "note": "先核验订单再建 pending 申请；不自动取消履约；verify_order 为只读。",
    },
    "payment_ecard": {
        "zh": "支付方式/E卡/余额/支付异常",
        "keywords": ["支付", "付款", "E卡", "e卡", "ecard", "礼品卡", "购物卡", "余额", "充值", "payment"],
        "tools": ["get_ecard_balance", "create_payment_issue_ticket",
                  "get_refund_status", "verify_order"],
        "note": "余额/退款进度只读；支付异常建工单，不自动扣款；verify_order 为只读。",
    },
    "complaint_urgent": {
        "zh": "投诉/加急/赔偿/催单",
        "keywords": ["投诉", "举报", "加急", "催单", "赔偿", "差评", "催一下", "complaint", "urgent"],
        "tools": ["create_complaint", "create_handoff", "verify_order"],
        "note": "有订单号先核验再建投诉单并转人工，不自动赔付；verify_order 为只读。",
    },
    "human_handoff": {
        "zh": "转人工/联系客服",
        "keywords": ["人工", "客服", "转接", "找人", "human agent", "customer service"],
        "tools": ["create_handoff", "verify_order"],
        "note": "真实写 handoffs 表；有订单号时先只读核验再转人工，便于人工接手。",
    },
    "service_appointment": {
        "zh": "预约安装/维修/上门",
        "keywords": ["预约", "安装", "维修", "上门", "schedule", "appointment"],
        "tools": ["create_service_ticket", "verify_order"],
        "note": "有订单号先核验再建 pending 预约单，无外部派工系统；verify_order 为只读。",
    },
    "review_cashback": {
        "zh": "晒单/评价/返现登记",
        "keywords": ["返现", "晒单", "晒图", "评价", "评论", "review", "cashback"],
        "tools": ["create_cashback_registration", "verify_order"],
        "note": "有订单号先核验再建 pending 登记，不自动返钱；verify_order 为只读。",
    },
    "account": {
        "zh": "账号注册/登录/注销/订阅",
        "keywords": ["账号", "注册", "登录", "注销", "密码", "订阅", "account", "password", "newsletter"],
        "tools": ["get_account_status", "create_account_request", "verify_order"],
        "note": "先查账号状态再建 pending 申请；不自动改账号状态；verify_order 为只读。",
    },
    "product_knowledge": {
        "zh": "商品/品牌/规格/价格/库存知识",
        "keywords": ["价格", "多少钱", "库存", "规格", "品牌", "产地", "主营", "系列", "product", "price", "stock", "brand"],
        "tools": ["verify_product", "search_kb"],
        "note": "价格库存来自核验服务，概念知识来自 RAG。",
    },
    "after_sales_progress": {
        "zh": "售后进度/争议处理",
        "keywords": ["售后", "进度", "处理到哪", "争议", "纠纷", " reopen", "重开"],
        "tools": ["get_after_sales", "get_refund_status", "open_dispute"],
        "note": "进度只读；争议写入 disputes 表。",
    },
    # 以下 5 类来自全量训练集逐条归类后 general_chat 的高频缺口（非拍脑袋新增）。
    "return_eligibility": {
        "zh": "退货资格合规判定（拆封/定制/时效/完好）",
        "keywords": ["无理由", "拆封", "拆了封", "未拆", "不拆", "密封", "激活",
                     "吊牌", "洗过", "签收", "起算", "完好", "适用", "不适用",
                     "定制", "定作", "七天", "7天", "能退吗", "可以退吗", "算完好"],
        "tools": ["search_kb", "create_handoff", "verify_order"],
        "note": "法规/政策只从知识库检索；未覆盖一律转人工，不猜判定；verify_order 只读。",
    },
    "quality_issue": {
        "zh": "商品瑕疵/少件/错发/漏发",
        "keywords": ["少件", "漏发", "发错", "错发", "破损", "瑕疵", "斑点",
                     "有异味", "坏了", "坏掉", "多买了", "少了", "质量问题",
                     "不对称", "变形", "起球", "发黄"],
        "tools": ["create_after_sales", "create_complaint", "verify_order",
                  "verify_product", "open_dispute"],
        "note": "有订单号先核验再建售后单；涉质量投诉另建投诉单；都不自动赔付。verify_order/verify_product 只读，open_dispute 为争议入队写。",
    },
    "product_recommend": {
        "zh": "商品推荐/选品咨询",
        "keywords": ["推荐", "想买", "选购", "哪款", "哪个好", "买哪", "好用",
                     "有什么区别", "二者区别", "求推荐", "有什么推荐"],
        "tools": ["search_kb", "verify_product"],
        "note": "推荐语料来自知识库；具体 SKU 价格库存走核验服务。",
    },
    "promotion_inquiry": {
        "zh": "优惠/议价/促销活动",
        "keywords": ["优惠", "便宜", "打折", "折扣", "降价", "活动价", "做活动",
                     "促销", "满减", "能便宜", "便宜点", "优惠价"],
        "tools": ["search_kb", "create_handoff", "verify_order"],
        "note": "活动规则只从知识库检索，不自动改价；无依据转人工；verify_order 只读。",
    },
    "small_talk": {
        "zh": "闲聊/非业务（含天气/寒暄）",
        "keywords": ["天气", "在吗", "吃了吗", "笑话", "谢谢啦", "嗯好", "⊙o⊙"],
        "tools": ["search_kb"],
        "note": "非业务不建单不执行，只做知识检索留痕或友好回复。",
    },
    # 外部动作：需要第三方凭据才能产生真实副作用，默认不支持代办，转人工登记。
    "external_action": {
        "zh": "外部代办（承运商/短信/支付通道/税务/派工）",
        "keywords": ["向邮政反馈", "反馈邮政", "联系承运商", "通知快递", "拦截快递",
                     "改派", "发短信", "短信通知", "电话通知", "推税务", "报税局",
                     "红冲发票", "税务系统", "外部派工", "派人上门", "派单",
                     "冲正", "退到我卡", "支付通道"],
        "tools": ["create_handoff"],
        "note": "无凭据不发起外部 API、不伪称已执行；只建转人工交接并明确边界话术。",
    },
    # 兜底降级类型：全量逐条抽取后既无显式标签也无关键词命中的真实口语碎片。
    # 只允许只读检索，绝不建单、不自动执行、不编造命中。
    "general_chat": {
        "zh": "未归类口语碎片（只读检索降级）",
        "keywords": [],
        "tools": ["search_kb", "create_handoff"],
        "note": "4787 条有效未归类走只读知识检索；未命中转人工交接（真实建单+审计），不编造、不自动执行资金/履约写。",
    },
}

# Bitext 27 类意图 → 共性问答类型（显式映射，不用模糊词猜）
BITEXT_INTENT_TO_CATEGORY = {
    "check_invoice": "invoice",
    "get_invoice": "invoice",
    "complaint": "complaint_urgent",
    "contact_customer_service": "human_handoff",
    "contact_human_agent": "human_handoff",
    "edit_account": "account",
    "switch_account": "account",
    "create_account": "account",
    "delete_account": "account",
    "recover_password": "account",
    "registration_problems": "account",
    "newsletter_subscription": "account",
    "check_payment_methods": "payment_ecard",
    "payment_issue": "payment_ecard",
    "check_refund_policy": "refund_return",
    "get_refund": "refund_return",
    "track_refund": "refund_return",
    "delivery_period": "logistics",
    "delivery_options": "logistics",
    "track_order": "logistics",
    "set_up_shipping_address": "address_change",
    "change_shipping_address": "address_change",
    "cancel_order": "order_cancel",
    "change_order": "order_cancel",
    "place_order": "order_status",
    "check_cancellation_fee": "order_cancel",
    "review": "review_cashback",
}

# ECom-Bench 8 类动作 → 共性问答类型
ECOMB_ACTION_TO_CATEGORY = {
    "manage_return": "refund_return",
    "manage_exchange": "exchange",
    "manage_invoice": "invoice",
    "manage_urgent": "complaint_urgent",
    "manage_order": "order_status",
    "schedule_service": "service_appointment",
    "manage_ecard": "payment_ecard",
    "register_cashback_by_review": "review_cashback",
}

# UCI Retail 派生问法 → 共性问答类型
UCIR_KIND_TO_CATEGORY = {
    "invoice_total": "invoice",
    "unit_price": "product_knowledge",
    "cancellation_invoice": "order_cancel",
}

# 中文电商概念问答 10 个子任务统一归为商品知识（另有明细 task_distribution）
CECOM_TASK_TO_CATEGORY = {
    "BC": "product_knowledge", "IC": "product_knowledge",
    "ITC": "product_knowledge", "CC": "product_knowledge",
    "IDC": "product_knowledge", "SC": "product_knowledge",
    "AC": "product_knowledge", "RLC": "product_knowledge",
    "PC": "product_knowledge", "RVC": "product_knowledge",
}


# 语境规则：关键词是纯子串，遇到「术语被语序/插入词隔开」会漏判。
# 不扩充关键词表（避免误伤），改用强约束正则补分，仅在明确句式命中时生效。
# HF-03「订单 SO-x-x 什么状态」：订单与状态词同句，但不是「订单状态」连写。
# BD-03「我要退款但没有订单号」：退款与「没有订单号」同句，退款优先于 order_status。
CONTEXT_RULES = (
    (re.compile(r"订单[^。！？]{0,40}(?:什么状态|什么进度|到哪|怎么样了|处于什么状态)"),
     "order_status"),
    (re.compile(r"(?:退款|退货|退回)[^，。！？]{0,12}(?:没|没有|缺|未提供)\s*订单号"),
     "refund_return"),
)


def classify_text(text: str) -> str:
    """按关键词给自由文本归类；无命中 general_chat。长关键词优先避免子串误伤。

    语境规则只对明确句式加分（权重 100），仍走同一套 priority 比较，
    不改变既有关键词命中行为，也不改冻结的 judge 契约。
    """
    if not isinstance(text, str):
        return "general_chat"
    low = text.lower()
    scored = []
    for cat, meta in CATEGORIES.items():
        hits = 0
        for kw in meta["keywords"]:
            if kw.lower() in low:
                hits += len(kw)
        if hits:
            scored.append((hits, PRIORITY.get(cat, 0), cat))
    # 语境规则只补"关键词切分漏判"，不覆盖更强意图（物流/退款/售后同时出现时以强意图为准）。
    strong_other = any(kw.lower() in low for kw in
                       ("物流", "快递", "发货", "配送", "退款", "退货", "售后", "投诉"))
    for pat, cat in CONTEXT_RULES:
        if pat.search(low) and not (strong_other and cat == "order_status"):
            scored.append((100, PRIORITY.get(cat, 0), cat))
    if not scored:
        return "general_chat"
    return max(scored)[2]
