"""验证：多候选片段 + 模型判断相关性。不改生产代码，只做方案探针。"""
import sys, sqlite3, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from base.knowledge.search import search
from base.gateway.gateway import model_generate
from scripts.eval_compliance_model import load_key,KEY_FILE,DEFAULT_KEY_REF,DEFAULT_BASE_URL,DEFAULT_MODEL
load_key(KEY_FILE,DEFAULT_KEY_REF)
CFG={'gateway_mode':'model','fast_base_url':DEFAULT_BASE_URL,'quality_base_url':DEFAULT_BASE_URL,
     'api_key_ref':DEFAULT_KEY_REF,'fast_model':DEFAULT_MODEL,'quality_model':DEFAULT_MODEL,'rate_limit_rps':5}
SYS=("你是电商客服知识问答助手。用户会问一个问题，附带若干条知识片段。严格按规则输出：\n"
 "1. 逐条检查片段，判断是否有片段包含足以回答用户问题的事实。\n"
 "2. 若有，选最相关的一条，只基于它作答；不得新增片段里没有的数字、商品名、订单号或事实。\n"
 "3. 若没有任何片段能回答（包括只是词面碰巧相似但内容无关），只输出 NO_RELEVANT_KNOWLEDGE，不要输出其他任何文字。\n"
 "4. 只输出答案本身或 NO_RELEVANT_KNOWLEDGE；不要解释、不要复述问题、不要标来源。")
db=sqlite3.connect('data/tenants/retail_demo_1.db')
QS=[
 '袜子拆开试了一只这个算使用过吗',
 '鞋子偏大还是偏小这个参数是多少',
 '敏感肌适合什么洗面奶帮我挑一个',
 '露营新手需要哪些装备帮我挑一个',
 '拆封的商品可以退吗',
 '退款多久到账',
 '订单状态停在已付款不知道有没有成功现在是什么状态',
]
rows=[]
for i,q in enumerate(QS):
    try:
        cands=search(db,q,k=8,allow_or_fallback=True)
    except Exception as e:
        cands=[]
    frags='\n'.join(f"[{h['doc_id']}] {h['text'][:160]}" for h in cands)
    user=f"知识片段：\n{frags}\n问题：{q}"
    out=model_generate(f'ragrel-{i}','retail_demo_1',CFG,SYS,user,'rag_relevance_probe')
    ans=(out.get('answer') or '').strip()
    print(f"\nQ: {q}")
    print(f"  候选: {[h['doc_id'] for h in cands]}")
    print(f"  ok={out['ok']} A: {ans[:150]}")
    rows.append({'q':q,'candidates':[h['doc_id'] for h in cands],'answer':ans,'ok':out['ok']})
p=ROOT/'reports/blind_eval_2026_v4/probe_rag_relevance.json'
p.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'\n已写 {p}')
