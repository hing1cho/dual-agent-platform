#!/usr/bin/env python3
"""T2：C 维口径重写。废除 53.85%（39 条分母）作为主指标，
改报全量三态分布 + 可裁决子集命中率与 95% Wilson CI。
不重跑模型——仅对 v2 已产出的判定记录做统计口径修正。
"""
import json, math
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'reports/blind_eval_2026_v2/blind_eval_result_v2.json'
OUT = ROOT / 'reports/blind_eval_2026_v4/c_metric_rewrite.json'

def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0, c - h), min(1, c + h))

def main():
    data = json.loads(SRC.read_text(encoding='utf-8'))
    c = [x for x in data['records'] if x['dimension'] == 'C']
    vc = Counter(x['verdict'] for x in c)
    n = len(c)
    correct, wrong, abstain = vc['correct'], vc['wrong'], vc['abstain']
    assert correct + wrong + abstain == n

    gold_all = Counter(x['gold'] for x in c)
    abstain_mr = sum(1 for x in c if x['verdict'] == 'abstain'
                     and x['gold'] == 'manual_review')
    decided = [x for x in c if x['verdict'] in ('correct', 'wrong')]
    lo, hi = wilson(correct, len(decided))

    by_gold = {}
    for g in ('auto_approve', 'manual_review', 'reject'):
        sub = [x for x in decided if x['gold'] == g]
        hit = sum(1 for x in sub if x['verdict'] == 'correct')
        glo, ghi = wilson(hit, len(sub))
        by_gold[g] = {
            '全量条数': gold_all[g],
            '可裁决条数': len(sub),
            '命中': hit,
            '可裁决命中率': round(hit / len(sub), 4) if sub else None,
            '95%CI': [round(glo, 4), round(ghi, 4)] if sub else None,
        }

    out = {
        '口径版本': 'v2-corrected',
        '废除的指标': {
            '名称': '主准确率 correct/(correct+wrong)',
            '旧值': round(correct / (correct + wrong), 4),
            '问题': '分母仅 39 条，95%CI 38.6%–68.4%，无法支撑上线判断',
        },
        '全量三态': {
            '总数': n,
            'correct': correct,
            'wrong': wrong,
            'abstain': abstain,
            'abstain占比': round(abstain / n, 4),
            'abstain中金标manual_review': abstain_mr,
            'abstain中金标manual_review占比': round(abstain_mr / abstain, 4),
        },
        '可裁决子集': {
            '条数': len(decided),
            '命中': correct,
            '命中率': round(correct / len(decided), 4),
            '95%CI': [round(lo, 4), round(hi, 4)],
            '注意': '此指标仅描述 39 条可裁决题，不得外推到全量 600 条',
        },
        '按金标类三态': by_gold,
        '判定': 'abstain 93.5% 说明合规模块在绝大多数题上未做裁决；'
                '不得声称裁决准确率高，该维度不具备自动放量条件。',
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('全量三态', out['全量三态'])
    print('可裁决子集', out['可裁决子集'])
    print('按类', by_gold)
    print('产物', OUT)

if __name__ == '__main__':
    main()
