"""验证 RAG 相关性闸门修复：重跑答非所问题，看用户实际答复。"""
import sys, sqlite3, shutil, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from apps.service.judge import load_pack
from apps.service.routers.chat import _judge
from base.audit.trace import Trace
from scripts.eval_compliance_model import load_key,KEY_FILE,DEFAULT_KEY_REF,DEFAULT_BASE_URL,DEFAULT_MODEL
OUT=Path(__file__).resolve().parent
SANDBOX=OUT/'ragfix_sandbox.db'
shutil.copy(ROOT/'data/tenants/retail_demo_1.db',SANDBOX)
PACK=load_pack(str(ROOT/'apps/service/packs/retail_aftersales.json'))
load_key(KEY_FILE,DEFAULT_KEY_REF)
CFG={'gateway_mode':'model','fast_base_url':DEFAULT_BASE_URL,'quality_base_url':DEFAULT_BASE_URL,
     'api_key_ref':DEFAULT_KEY_REF,'fast_model':DEFAULT_MODEL,'quality_model':DEFAULT_MODEL,'rate_limit_rps':5}
QS=[
 '这个问题我地址写得没问题，但包裹被送到别处了，怎么处理，咋整？',
 '鞋子偏大还是偏小，这个参数是多少',
 '袜子拆开试了一只，这个算使用过吗，晓得不？',
 '露营新手需要哪些装备，帮我挑一个',
 '敏感肌适合什么洗面奶，帮我挑一个，咋整？',
 '拆封的商品可以退吗',
 '退款多久到账',
 '鞋子穿出去走了一圈，鞋底有灰，这个情况怎么算',
]
rows=[]
for i,q in enumerate(QS):
    db=sqlite3.connect(str(SANDBOX))
    tr=Trace(str(OUT/'ragfix_trace.jsonl'),'2026-12-02',f'ragfix-{i}','retail_demo_1',f'sess-{i}')
    try:
        r,rr,_=_judge(f'ragfix-{i}','retail_demo_1',CFG,'model',q,PACK,db,tr)
        print(f"\nQ: {q}")
        print(f"  segment={rr['segment'] if rr else None} status={r['status']} source={r.get('answer_source')}")
        print(f"  A: {r['answer'][:160]}")
        rows.append({'q':q,'segment':rr['segment'] if rr else None,'status':r['status'],
                     'source':r.get('answer_source'),'answer':r['answer']})
    finally:
        tr.flush();db.close()
p=OUT/'ragfix_verify.json';p.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'\n已写 {p}')
