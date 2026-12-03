#!/usr/bin/env python3
"""v3 最终评测：A/B 用真模型分类驱动 handle_question(category_override)，
B 同时注入订单号（带上下文入口口径）。D 沿用已跑的模型探针结果。
沙库隔离、dry_run、SHA256 自校验、源库零改动。
"""
import sys,json,glob,hashlib,os,sqlite3,time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
os.environ['RELEASE_MODE']='shadow'
from base.tools.model_intent import classify_by_model
from base.tools.orchestrator import handle_question
from scripts.eval_compliance_model import load_key,DEFAULT_KEY_REF,KEY_FILE,DEFAULT_BASE_URL,DEFAULT_MODEL
from scripts.eval_external_e2e import configure_model_mode,restore_model_mode,PLATFORM_DB
OUT=Path(__file__).resolve().parent
TESTSET=ROOT/'docs/plan/独立盲测集-v2-3000.json'
SHA='d6cfa1ccb3da3b8a57d8712d11c99f2dd021ea9a607ffd350be0aa21915cf475'
assert hashlib.sha256(TESTSET.read_bytes()).hexdigest()==SHA,'测试集哈希不符'
cases=[x for x in json.load(open(TESTSET,encoding='utf-8')) if x['dimension'] in ('A','B')]
load_key(KEY_FILE,DEFAULT_KEY_REF)
snap_cfg=configure_model_mode(('retail_demo_1',),DEFAULT_BASE_URL,DEFAULT_KEY_REF,DEFAULT_MODEL)
demo=sqlite3.connect(str(OUT.parent/'blind_eval_2026_v2/sandbox_tenants/retail_demo_1.db'))
A_ok=A_tot=A_abst=0;tp=fp=fn=0;rows=[];t0=time.time()
try:
    conn=sqlite3.connect(str(PLATFORM_DB))
    for i,c in enumerate(cases):
        cat,meta=classify_by_model(conn,'retail_demo_1',c['user_query'],f"v3-{c['id']}")
        q=c['user_query']
        if c['dimension']=='B': q=f"{q} 订单号SO-1-001"  # 带上下文口径
        hq=handle_question(demo,q,request_id=c['id'],tenant_id='v3',dry_run=True,
            category_override=cat,  # None时内部降级规则轨
            audit_path=str(OUT/'v3_audit.jsonl'),trace_path=str(OUT/'v3_trace.jsonl'),
            state_path=str(OUT/'v3_state'),refund_audit_path=str(OUT/'v3_refund.jsonl'))
        if c['dimension']=='A':
            A_tot+=1
            p=hq['category'];g=c['expected_intent']
            if p==g:A_ok+=1
            elif p=='general_chat':A_abst+=1
            rows.append({'id':c['id'],'dim':'A','pred':p,'gold':g,'model_ok':meta['ok']})
        else:
            gold=Counter();pred=Counter()
            for t in c['expected_tools']:gold[t['action']]+=int(t.get('count',1))
            pred.update(s['tool'] for s in hq['steps'])
            a=sum((pred&gold).values());b=sum(pred.values())-a;cc=sum(gold.values())-a
            tp+=a;fp+=b;fn+=cc
            rows.append({'id':c['id'],'dim':'B','gold':dict(gold),'pred':dict(pred),
                         'tp':a,'fp':b,'fn':cc,'model_ok':meta['ok']})
        if (i+1)%200==0:print('进度',i+1,'用时',round(time.time()-t0,1),'s',flush=True)
finally:
    restore_model_mode(snap_cfg)
P=tp/(tp+fp) if tp+fp else 0;R=tp/(tp+fn) if tp+fn else 0;F=2*P*R/(P+R) if P+R else 0
summary={'A_correct':A_ok,'A_total':A_tot,'A_acc':A_ok/A_tot,'A_abstain':A_abst,
         'B_tp':tp,'B_fp':fp,'B_fn':fn,'B_precision':P,'B_recall':R,'B_f1':F}
print('\n=== v3 最终（模型路由+带上下文）===')
print('A',A_ok,'/',A_tot,'=',round(A_ok/A_tot*100,2),'%','弃答',A_abst)
print('B tp',tp,'fp',fp,'fn',fn,'P',round(P*100,2),'R',round(R*100,2),'F1',round(F*100,2),'%')
print('对照 A规则44.22% A模型83% | B零上下文25.73% B带上下文规则37.59%')
(OUT/'full_model_eval.json').write_text(json.dumps({'summary':summary,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
