"""FactoryAgent 轻判定（A M1，specs/a-m1-skeleton design §1/D-A3）：四级顺序
escalation → block → intent → fallback（docs/solutions/0003 铁律，任何场景包不得重排）。

**独立实现声明**：本模块零宿主产品域 import（环禁令，grep 判据承载）；判定主干
（apps/service/judge.py）零 diff 不变——语义同构性由 tests/factory/test_factory_chat.py
对拍证明（同 pack 输入 status/answer/intent/hits 全等），不靠共享代码。

与 B 判定主干的形状差异（有意，D-A3）：本函数 pack 驱动、无 db 渲染——A M1 机加工
包答案=包内 config 回答（零占位符模板，data 槽为结构化参考数据）；hits 形状逐字同构
（命中即停、前置层记 miss、fallback 为终态层 hit=true）。
"""


def judge(text: str, pack: dict) -> dict:
    """四级判定：escalation → block → intent → fallback。

    返回 {status, answer, intent, hits}（hits=判定依据暴露，形状与 B 主干同构）。
    """
    hits = []

    def _missed(layer: str) -> dict:
        return {"layer": layer, "hit": False, "keyword": None, "intent": None}

    # 1. escalation：人工专属词先于一切
    hit = next((k for k in pack["escalation_keywords"] if k in text), None)
    if hit is not None:
        hits.append({"layer": "escalation", "hit": True, "keyword": hit, "intent": None})
        return {"status": "escalated", "answer": pack["escalation_answer"],
                "intent": None, "hits": hits}
    hits.append(_missed("escalation"))
    # 2. 包级 block：独立安全层，命中即转人工、不渲染意图模板
    hit = next((k for k in pack["block_keywords"] if k in text), None)
    if hit is not None:
        hits.append({"layer": "block", "hit": True, "keyword": hit, "intent": None})
        return {"status": "escalated", "answer": pack["block_answer"],
                "intent": None, "hits": hits}
    hits.append(_missed("block"))
    # 3. intent：按包内数组序取首个命中，答案=包内 config 回答（pack 驱动，无 db）
    for intent in pack["intents"]:
        hit = next((k for k in intent["keywords"] if k in text), None)
        if hit is not None:
            hits.append({"layer": "intent", "hit": True,
                         "keyword": hit, "intent": intent["name"]})
            return {"status": "resolved",
                    "answer": intent["answer_template"],
                    "intent": intent["name"], "hits": hits}
    hits.append(_missed("intent"))
    # 4. fallback（终态层：走到即 hit=true）
    hits.append({"layer": "fallback", "hit": True, "keyword": None, "intent": None})
    return {"status": pack.get("fallback_status", "unresolved"),
            "answer": pack["fallback_answer"], "intent": None, "hits": hits}
