#!/usr/bin/env python3
"""带上下文回放：唯一变量=题面注入真实订单号（模拟订单详情页入口）。
判分逻辑与 v2 完全一致，沙库隔离、dry_run、SHA256 自校验。
目的：证明 B 维 25.73% 主要是零上下文口径造成，不是工具链失效。
"""
import sys,json,glob,hashlib,os,re
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
os.environ['RELEASE_MODE']='shadow'
from base.tools.orchestrator import handle_question
OUT=Path(__file__).resolve().parent
TESTSET=ROOT/'docs/plan/独立盲测集-v2-3000.json'
SHA='d6cfa1ccb3da3b8a57d8712d11c99f2dd021ea9a607ffd350be0aa21915cf475'
DB=OUT.parent/'blind_eval_2026_v2/sandbox_tenants/retail_demo_1.db'
OID='SO-1-001'  # 沙库真实订单号
assert hashlib.sha256(TESTSET.read_bytes()).hexdigest()==SHA,'测试集哈希不符'
import sqlite3
db=sqlite3.connect(str(DB))
cases=[x for x in json.load(open(TESTSET,encoding='utf-8')) if x['dimension']=='B']
rows=[];tp=fp=fn=0
for c in cases:
    q=f"{c['user_query']} 订单号{OID}"  # 唯一变量：注入订单号
    hq=handle_question(db,q,request_id=c['id'],tenant_id='ctx_eval',dry_run=True,
        audit_path=str(OUT/'ctx_tool_audit.jsonl'),trace_path=str(OUT/'ctx_tool_trace.jsonl'),
        state_path=str(OUT/'ctx_tool_audit.state'),refund_audit_path=str(OUT/'ctx_refund_audit.jsonl'))
    g=Counter();p=Counter()
    for t in c['expected_tools']:g[t['action']]+=int(t.get('count',1))
    p.update(s['tool'] for s in hq.get('steps',[]))
    a=sum((p&g).values());b=sum(p.values())-a;cc=sum(g.values())-a
    tp+=a;fp+=b;fn+=cc
    rows.append({'id':c['id'],'gold':dict(g),'pred':dict(p),'tp':a,'fp':b,'fn':cc,
                 'pred_empty':not p,'answer':hq.get('answer','')[:120]})
P=tp/(tp+fp) if tp+fp else 0;R=tp/(tp+fn) if tp+fn else 0
F=2*P*R/(P+R) if P+R else 0
print('=== 带上下文B维（注入SO-1-001）===')
print('tp',tp,'fp',fp,'fn',fn,'P',round(P*100,2),'R',round(R*100,2),'F1',round(F*100,2),'%')
print('零预测题',sum(1 for r in rows if r['pred_empty']),'/',len(rows))
print('对照：零上下文F1=25.73%')
(OUT/'context_eval.json').write_text(json.dumps({
 'summary':{'tp':tp,'fp':fp,'fn':fn,'precision':P,'recall':R,'f1':F,
            'zero_pred':sum(1 for r in rows if r['pred_empty']),'total':len(rows)},
 'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
