"""反向验证：让真模型直接看用户原始问题（决策位），对比规则 unresolved 的题。
不接任何业务库、不改配置。只回答：模型看到原始问题能否理解并处理。
"""
import sys, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from base.gateway.gateway import model_generate
from scripts.eval_compliance_model import (
    load_key, KEY_FILE, DEFAULT_KEY_REF, DEFAULT_BASE_URL, DEFAULT_MODEL)

load_key(KEY_FILE, DEFAULT_KEY_REF)
CFG={"gateway_mode":"model","fast_base_url":DEFAULT_BASE_URL,
     "quality_base_url":DEFAULT_BASE_URL,"api_key_ref":DEFAULT_KEY_REF,
     "fast_model":DEFAULT_MODEL,"quality_model":DEFAULT_MODEL,"rate_limit_rps":5}

SYSTEM=("你是电商售后客服。按用户问题给出：意图、是否需要订单号、答复或动作建议。"
        "只用用户给的信息，不编造订单状态；信息不足就追问。简短作答。")
QS=["这个能机洗吗",
    "改地址到北京市朝阳区建国路1号，订单号SO-1-001",
    "你们这个政策是不是骗人的，我要投诉",
    "我买的鞋开胶了，订单号SO-1-001，想换一双"]

rows=[]
for i,q in enumerate(QS):
    out=model_generate(f"decision-seat-{i}","retail_demo_1",CFG,SYSTEM,q,"decision_probe")
    print(f"\nQ: {q}")
    print(f"  ok={out['ok']} tier={out['tier']} degraded={out['degraded']}")
    print(f"  A: {(out['answer'] or '')[:220]}")
    rows.append({"q":q,"ok":out['ok'],"answer":out['answer'],"tier":out['tier']})

p=ROOT/"reports/blind_eval_2026_v4/probe_model_at_decision_seat.json"
p.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
print(f"\n已写 {p}")
