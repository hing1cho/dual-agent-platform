#!/usr/bin/env python3
"""满意度代理指标（D7=A；specs/m4f1-batch specs.md S4/design §3，tasks T04）。

**代理指标（重开+二次追问），非 CSAT**——M4 D4=A 的 CSAT 口径分立（真 CSAT
采集=范围外，labels 批次后接人工对照）。纯函数、仅依赖既有 jieba 通路。

启发式口径（阈值基线表 #17 行登记，⏸ provisional）：
- 定义：会话内用户消息 ≥2 且任两消息分词内容词（名词/动词）交集非空 →
  疑似未解决会话（重开+二次追问形态）；
- 分母=计算代理的会话数（n 各带，报表引用须带分母）；
- 局限：无人工对照（labels 批次后校准）、单轮仿真库暂无 ≥2 用户消息会话
  （学习曲线第四列未接入=如实标注，接入走变更单）。
"""
METRIC = "满意度代理（重开+二次追问）"
MIN_MESSAGES = 2


def _content_words(text):
    """jieba 词性标注取内容词（名词/动词，长度≥2；启发式，见脚本头局限声明）。"""
    import jieba.posseg as pseg
    return {w for w, f in pseg.cut(text)
            if len(w) >= 2 and (f.startswith("n") or f.startswith("v"))}


def compute_proxy(messages):
    """代理判定（纯函数）：{proxy_flag, metric, not_csat, n_user_messages,
    shared_keywords, reason}。"""
    msgs = [m.strip() for m in (messages or []) if m and m.strip()]
    result = {"metric": METRIC, "not_csat": True, "proxy_flag": False,
              "n_user_messages": len(msgs), "shared_keywords": [],
              "reason": ""}
    if len(msgs) < MIN_MESSAGES:
        result["reason"] = (f"用户消息 {len(msgs)} 条 < {MIN_MESSAGES}"
                            "（不构成二次追问）")
        return result
    sets = [_content_words(m) for m in msgs]
    shared = set()
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            shared |= sets[i] & sets[j]
    if shared:
        result["proxy_flag"] = True
        result["shared_keywords"] = sorted(shared)
        result["reason"] = "任两消息内容词（名词/动词）交集非空（二次追问形态，疑似未解决）"
    else:
        result["reason"] = "两两消息内容词无交集（启发式不判代理）"
    return result
