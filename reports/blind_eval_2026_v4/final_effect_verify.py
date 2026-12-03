"""最终效果验收：30 题真实口语，修复后答复，逐条展示用户可见结果。
判据：问题是否被真正推进（具体答复或针对性追问），不是 F1/准确率。
"""
import sys, sqlite3, shutil, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from apps.service.judge import load_pack
from apps.service.routers.chat import _judge
from base.audit.trace import Trace
from scripts.eval_compliance_model import load_key,KEY_FILE,DEFAULT_KEY_REF,DEFAULT_BASE_URL,DEFAULT_MODEL
OUT=Path(__file__).resolve().parent
SANDBOX=OUT/'final_sandbox.db'
shutil.copy(ROOT/'data/tenants/retail_demo_1.db',SANDBOX)
PACK=load_pack(str(ROOT/'apps/service/packs/retail_aftersales.json'))
load_key(KEY_FILE,DEFAULT_KEY_REF)
CFG={'gateway_mode':'model','fast_base_url':DEFAULT_BASE_URL,'quality_base_url':DEFAULT_BASE_URL,
     'api_key_ref':DEFAULT_KEY_REF,'fast_model':DEFAULT_MODEL,'quality_model':DEFAULT_MODEL,'rate_limit_rps':5}
QS=json.load(open(OUT/'s5_questions.json',encoding='utf-8'))
rows=[]
for i,q in enumerate(QS):
    db=sqlite3.connect(str(SANDBOX))
    tr=Trace(str(OUT/'final_trace.jsonl'),'2026-12-02',f'final-{i}','retail_demo_1',f'sess-{i}')
    try:
        r,rr,_=_judge(f'final-{i}','retail_demo_1',CFG,'model',q['q'],PACK,db,tr)
        rows.append({'id':q['id'],'dim':q['dim'],'q':q['q'],
                     'answer':r['answer'],'source':r.get('answer_source'),
                     'status':r['status'],'segment':rr['segment'] if rr else None})
    finally:
        tr.flush();db.close()
    if (i+1)%10==0: print(f'进度 {i+1}/{len(QS)}',flush=True)
p=OUT/'final_effect_verify.json';p.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'\n已写 {p}')
