"""S2 验证：直接调 _judge（chat 核心判定段），对比 rule vs model 模式实际输出。
沙库隔离、不写源业务库；model 模式加载真 key。
"""
import sys, json, sqlite3, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from apps.service.judge import load_pack
from apps.service.routers.chat import _judge
from base.dialogue.reference import resolve_reference
from base.dialogue.router import route
from base.audit.trace import Trace
from scripts.eval_compliance_model import load_key,KEY_FILE,DEFAULT_KEY_REF,DEFAULT_BASE_URL,DEFAULT_MODEL

OUT=Path(__file__).resolve().parent
SANDBOX=OUT/'s2_sandbox.db'
shutil.copy(ROOT/'data/tenants/retail_demo_1.db', SANDBOX)
PACK=load_pack(str(ROOT/'apps/service/packs/retail_aftersales.json'))
load_key(KEY_FILE,DEFAULT_KEY_REF)
CFG_MODEL={'gateway_mode':'model','fast_base_url':DEFAULT_BASE_URL,'quality_base_url':DEFAULT_BASE_URL,
     'api_key_ref':DEFAULT_KEY_REF,'fast_model':DEFAULT_MODEL,'quality_model':DEFAULT_MODEL,'rate_limit_rps':5}
CFG_RULE={'gateway_mode':'rule_stand_in'}

QS=['这个能机洗吗',
    '改地址到北京市朝阳区建国路1号，订单号SO-1-001',
    '我买的鞋开胶了，订单号SO-1-001，想换一双',
    '我要退款，订单号SO-1-001',
    '你们这个政策是不是骗人的，我要投诉']

rows=[]
for i,q in enumerate(QS):
    db=sqlite3.connect(str(SANDBOX))
    trace=Trace(str(OUT/'s2_trace.jsonl'),'2026-12-02',f's2-{i}','retail_demo_1',f'sess-s2-{i}')
    # rule 模式
    rr,_,_=_judge(f's2-rule-{i}','retail_demo_1',CFG_RULE,'rule_stand_in',q,PACK,db,trace)
    # model 模式（新链）
    rm,route_r,_=_judge(f's2-model-{i}','retail_demo_1',CFG_MODEL,'model',q,PACK,db,trace)
    row={'q':q,
         'rule':{'status':rr['status'],'answer':rr['answer'],'source':rr.get('answer_source')},
         'model':{'status':rm['status'],'answer':rm['answer'],'source':rm.get('answer_source'),
                  'decision':rm.get('decision'),'degraded':rm.get('degraded')}}
    rows.append(row)
    print(f'\nQ: {q}')
    print(f"  [rule ] {rr['status']}: {rr['answer'][:100]}")
    print(f"  [model] {rm['status']}: {rm['answer'][:100]}")
    print(f"          source={rm.get('answer_source')} decision={rm.get('decision')}")
    trace.flush();db.close()

p=OUT/'s2_judge_compare.json'
p.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'\n已写 {p}')
