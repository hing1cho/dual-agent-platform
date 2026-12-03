"""受控实验：证明 answer 链路里真模型看到的是「规则答案模板」而非用户问题。

回答两个问题：
1) 当前 model 模式下，模型实际收到的 prompt 是什么？——patch _model_call 抓取；
2) 规则判 unresolved 时，模型是否被跳过？——看调用次数。

只写报告 JSON，不改配置、不写业务库。
"""
import sys, json, sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from apps.service.judge import judge, load_pack
from base.gateway import gateway as gw
from scripts.eval_compliance_model import (
    load_key, KEY_FILE, DEFAULT_KEY_REF, DEFAULT_BASE_URL, DEFAULT_MODEL)

TENANT = "retail_demo_1"
PACK = load_pack(str(ROOT / "apps/service/packs/retail_aftersales.json"))
DB = sqlite3.connect(str(ROOT / "data/tenants/retail_demo_1.db"))

load_key(KEY_FILE, DEFAULT_KEY_REF)
CFG = {"gateway_mode": "model", "fast_base_url": DEFAULT_BASE_URL,
       "quality_base_url": DEFAULT_BASE_URL, "api_key_ref": DEFAULT_KEY_REF,
       "fast_model": DEFAULT_MODEL, "quality_model": DEFAULT_MODEL,
       "rate_limit_rps": 5}

QUESTIONS = [
    "我要退款，订单号 SO-1-001",
    "这个能机洗吗",
    "订单什么时候发货",
    "改地址到北京市朝阳区建国路1号，订单号SO-1-001",
    "你们这个政策是不是骗人的，我要投诉",
]

print("=" * 70)
print("步骤1：规则 judge 的原始输出（answer = 模型将收到的 prompt）")
rule_view = []
for q in QUESTIONS:
    r = judge(q, PACK, DB)
    rule_view.append({"q": q, "status": r["status"], "intent": r["intent"],
                      "answer_template": r["answer"]})
    print(f"\nQ: {q}")
    print(f"  status={r['status']} intent={r['intent']}")
    print(f"  answer_template = {r['answer'][:160]}")

calls = []
real_call = gw._model_call

def spy(tier, base_url, prompt, tenant_id, request_id, **kwargs):
    calls.append({"tier": tier, "prompt": prompt,
                  "prompt_is_rule_answer": prompt in [x["answer_template"] for x in rule_view],
                  "kwargs_keys": sorted(kwargs.keys())})
    return "【模型替身返回】" + prompt[:40], {"prompt_tokens": 1, "completion_tokens": 1}, 0

gw._model_call = spy
try:
    print("\n" + "=" * 70)
    print("步骤2：mode=model 下，网关实际发给模型的内容（替身拦截，不花 token）")
    for i, q in enumerate(QUESTIONS):
        calls.clear()
        r = gw.reply(f"probe-{i}", TENANT, CFG, q, PACK, DB, judge_fn=judge)
        print(f"\nQ: {q}")
        print(f"  status={r['status']} answer_source={r['answer_source']} "
              f"model={r['model']} degraded={r['degraded']}")
        print(f"  模型调用次数={len(calls)}")
        for c in calls:
            print(f"    -> prompt 是否等于规则答案模板: {c['prompt_is_rule_answer']}")
            print(f"       prompt = {c['prompt'][:120]}")
finally:
    gw._model_call = real_call

out = ROOT / "reports/blind_eval_2026_v4/probe_where_model_enters.json"
out.write_text(json.dumps({"rule_view": rule_view, "说明": "见 stdout：model 收到的 prompt=规则答案模板"},
                          ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n已写 {out}")
