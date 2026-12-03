"""S5 效果对照：30 题 rule vs model 决策位，model 跑 3 次标注非确定性。
沙库副本隔离，不改源业务库；输出逐条对照 JSON + Markdown 表。
"""
import sys, json, sqlite3, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from apps.service.judge import load_pack
from apps.service.routers.chat import _judge
from base.audit.trace import Trace
from scripts.eval_compliance_model import (
    load_key, KEY_FILE, DEFAULT_KEY_REF, DEFAULT_BASE_URL, DEFAULT_MODEL)

OUT = Path(__file__).resolve().parent
SANDBOX = OUT / 's5_sandbox.db'
shutil.copy(ROOT / 'data/tenants/retail_demo_1.db', SANDBOX)
PACK = load_pack(str(ROOT / 'apps/service/packs/retail_aftersales.json'))
load_key(KEY_FILE, DEFAULT_KEY_REF)
CFG_RULE = {'gateway_mode': 'rule_stand_in'}
CFG_MODEL = {'gateway_mode': 'model', 'fast_base_url': DEFAULT_BASE_URL,
             'quality_base_url': DEFAULT_BASE_URL, 'api_key_ref': DEFAULT_KEY_REF,
             'fast_model': DEFAULT_MODEL, 'quality_model': DEFAULT_MODEL,
             'rate_limit_rps': 5}
QS = json.load(open(OUT / 's5_questions.json', encoding='utf-8'))


def run(cfg, mode, q, i, run_no):
    db = sqlite3.connect(str(SANDBOX))
    trace = Trace(str(OUT / 's5_trace.jsonl'), '2026-12-02',
                  f's5-{run_no}-{i}', 'retail_demo_1', f'sess-s5-{i}')
    try:
        r, _, _ = _judge(f's5-{run_no}-{i}', 'retail_demo_1', cfg, mode,
                         q['q'], PACK, db, trace)
        return {'status': r['status'], 'answer': r['answer'],
                'source': r.get('answer_source'),
                'decision': r.get('decision'), 'degraded': r.get('degraded')}
    finally:
        trace.flush()
        db.close()


rows = []
for i, q in enumerate(QS):
    rule = run(CFG_RULE, 'rule_stand_in', q, i, 'rule')
    models = [run(CFG_MODEL, 'model', q, i, f'm{n}') for n in range(3)]
    answers = [m['answer'] for m in models]
    rows.append({'id': q['id'], 'dim': q['dim'], 'q': q['q'],
                 'rule': rule, 'model_runs': models,
                 'stable': len(set(answers)) == 1,
                 'changed': any(a != rule['answer'] for a in answers)})
    if (i + 1) % 5 == 0:
        print(f'进度 {i+1}/{len(QS)}', flush=True)

out_json = OUT / 's5_compare.json'
out_json.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

md = ['# S5 效果对照表（30 题：规则兜底 vs 决策位）', '',
      '判定标准：改造后是否给出**具体追问 / 明确动作 / 可跟进答复**，而非统一「答不上来」。',
      'model 跑 3 次；stable=三次答复完全一致。', '',
      '| # | 维度 | 用户问题 | 改造前（rule） | 改造后（model 第1次） | 变化 | 稳定 |',
      '|---|------|----------|----------------|------------------------|------|------|']
for i, r in enumerate(rows, 1):
    before = r['rule']['answer'].replace('\n', ' ')[:90]
    after = r['model_runs'][0]['answer'].replace('\n', ' ')[:90]
    md.append(f"| {i} | {r['dim']} | {r['q'][:45]} | {before} | {after} | "
              f"{'是' if r['changed'] else '否'} | {'是' if r['stable'] else '否'} |")
out_md = OUT / 's5_compare.md'
out_md.write_text('\n'.join(md), encoding='utf-8')

changed = sum(1 for r in rows if r['changed'])
stable = sum(1 for r in rows if r['stable'])
print(f'\n变化题数 {changed}/{len(rows)}  三次稳定 {stable}/{len(rows)}')
print(f'已写 {out_json} 和 {out_md}')
