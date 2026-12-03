#!/usr/bin/env python3
"""一次性真模型意图分类水位探针：只用 taxonomy 22 类标签构造 prompt，
不读盲测金标做 prompt 调整。结果仅用于判定"是否值得接入真模型轨"。
"""
import sys, json, glob, hashlib, sqlite3, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from base.tools.taxonomy import CATEGORIES
from base.tools.model_intent import classify_by_model
from scripts.eval_compliance_model import load_key, DEFAULT_KEY_REF, KEY_FILE, DEFAULT_BASE_URL, DEFAULT_MODEL
from scripts.eval_external_e2e import configure_model_mode, restore_model_mode, PLATFORM_DB
from base.gateway.gateway import load_tenant_config, model_generate

TENANT = 'retail_demo_1'
p = str(ROOT/'docs/plan/独立盲测集-v3-3000-corrected.json')
assert hashlib.sha256(Path(p).read_bytes()).hexdigest()=='e171564c3933d6b6dec907617718ef468c268bcf423e533f46c098de1889231e'
cases = [x for x in json.load(open(p, encoding='utf-8')) if x['dimension']=='A']
labels = [f"{k}（{v['zh']}）" for k,v in CATEGORIES.items()]
SYSTEM = ("你是电商客服意图分类器。只输出一个意图标签的英文键名，不要解释、不要标点。\n"
          "可选标签及中文含义：\n" + "\n".join(labels) + "\n"
          "规则：按用户当前最核心诉求归类；多诉求按主要诉求；无法归类输出 general_chat。")

load_key(KEY_FILE, DEFAULT_KEY_REF)
snap = configure_model_mode((TENANT,), DEFAULT_BASE_URL, DEFAULT_KEY_REF, DEFAULT_MODEL)
rows = []
t0 = time.time()
try:
    conn = sqlite3.connect(str(PLATFORM_DB))
    cfg = load_tenant_config(conn, TENANT)
    for i, c in enumerate(cases):
        pred, meta = classify_by_model(conn, TENANT, c['user_query'], f"v4-probe-{c['id']}")
        pred = pred or 'general_chat'
        rows.append({'id':c['id'],'gold':c['intent'],'pred':pred,
                     'ok':meta['ok'],'reason':meta.get('degrade_reason')})
        if (i+1)%100==0: print('进度',i+1,'用时',round(time.time()-t0,1),'s',flush=True)
finally:
    restore_model_mode(snap)

# 三态： abstain（general_chat 且 gold≠general_chat）不算错也不算对
correct = sum(1 for r in rows if r['pred']==r['gold'])
abstain = sum(1 for r in rows if r['pred']=='general_chat' and r['gold']!='general_chat')
wrong = sum(1 for r in rows if r['pred']!=r['gold'] and not (r['pred']=='general_chat' and r['gold']!='general_chat'))
err = sum(1 for r in rows if not r['ok'])
print('\n=== A维真模型水位（一次性探针，不调prompt）===')
print('总数',len(rows),'正确',correct,'弃答',abstain,'错',wrong,'上游错误',err)
print('主准确率 correct/total',round(correct/len(rows)*100,2),'%')
print('覆盖率 (total-abstain)/total',round((len(rows)-abstain)/len(rows)*100,2),'%')
print('准确口径 correct/(total-abstain)',round(correct/(len(rows)-abstain)*100,2),'%')
print('规则轨对照 correct 398/900 = 44.22%，三态主准确率 68.98%（398/577）')
outp = ROOT/'reports/blind_eval_2026_v4/intent_model_probe_v4.json'
outp.write_text(json.dumps({'rows':rows,'summary':{
 'total':len(rows),'correct':correct,'abstain':abstain,'wrong':wrong,'upstream_error':err,
 'accuracy_total':correct/len(rows),'coverage':(len(rows)-abstain)/len(rows),
 'accuracy_covered':correct/(len(rows)-abstain)}},ensure_ascii=False,indent=2),encoding='utf-8')
print('明细',outp)
