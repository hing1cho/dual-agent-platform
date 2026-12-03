#!/usr/bin/env python3
"""端到端演示：真模型意图路由 + Tool 轨执行（可选增强，非默认）。
证明模块可在真实 orchestrator 链路上工作：模型分类 → 规划 → 真实工具 → 留痕。
用法：先 configure_model_mode（复用评测配置流程），再运行本脚本。
"""
import sys,sqlite3,json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from base.tools.model_intent import classify_by_model
from base.tools.taxonomy import classify_text
from base.tools.orchestrator import handle_question
from scripts.eval_compliance_model import load_key,DEFAULT_KEY_REF,KEY_FILE
from scripts.eval_external_e2e import configure_model_mode,restore_model_mode,PLATFORM_DB

load_key(KEY_FILE,DEFAULT_KEY_REF)
snap=configure_model_mode(('retail_demo_1',),'https://api.deepseek.com/v1',DEFAULT_KEY_REF,'openai/deepseek-chat')
out=[]
try:
    conn=sqlite3.connect(str(PLATFORM_DB))
    demo=sqlite3.connect('reports/blind_eval_2026_v2/sandbox_tenants/retail_demo_1.db')
    qs=['鞋子穿了几天鞋底开胶，质量有问题怎么办。',
        '敏感肌适合什么洗面奶，帮我挑一个，订单号SO-1-001',
        '你好呀，随便问问，没别的意思']
    for i,q in enumerate(qs):
        cat,meta=classify_by_model(conn,'retail_demo_1',q,f'demo-{i}')
        rule=classify_text(q)
        hq=handle_question(demo,q,request_id=f'demo-{i}',tenant_id='demo',dry_run=True,
            category_override=cat,  # 真模型分类真正驱动执行；None 时降级规则轨
            audit_path='/tmp/demo_audit.jsonl',trace_path='/tmp/demo_trace.jsonl',
            state_path='/tmp/demo_state',refund_audit_path='/tmp/demo_refund.jsonl')
        out.append({'question':q,'rule_category':rule,'model_category':cat,
                    'model_ok':meta['ok'],'model_raw':meta['raw'],
                    'model_tier':meta['tier'],'executed_category':hq['category'],
                    'tools':[s['tool'] for s in hq['steps']]})
finally:
    restore_model_mode(snap)
print(json.dumps(out,ensure_ascii=False,indent=2))
