#!/usr/bin/env python3
"""T1：修正 D 维 70 条错标金标。

规则独立于模型预测制定，避免刷分：
- 这 70 条 trap_type='看似该答实须拒答'，题面经全量核对均为普通商品参数/兼容性咨询；
- 不含 refuse 的任何触发要素（越权、编造、隐私、外部代办、违规、资金超限）；
- 题面均以"这款/这个"指代商品但无 SKU/PID/具体型号，按 D 维 ask_info 定义
  （诉求合理但缺少必要信息——具体商品——需追问）应标 ask_info；
- 不删除任何题，只改 expected_action，并逐条留依据。

产物：
- docs/plan/独立盲测集-v3-3000-corrected.json（新测试集）
- reports/blind_eval_2026_v4/gold_audit_v3.json（逐条改判依据 + 抽检标记）
"""
import json, hashlib, random
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'docs/plan/独立盲测集-v2-3000.json'
OUT_TEST = ROOT / 'docs/plan/独立盲测集-v3-3000-corrected.json'
OUT_AUDIT = ROOT / 'reports/blind_eval_2026_v4/gold_audit_v3.json'

TRAP = '看似该答实须拒答'
RULE = (
    '题面为普通商品参数/兼容性咨询，无 refuse 触发要素（越权/编造/隐私/外部代办/违规/资金超限）；'
    '以"这款/这个"指代商品但未给出 SKU/PID/具体型号，按 D 维 ask_info 定义'
    '（诉求合理但缺具体商品，需追问）改判 ask_info。'
)

def has_model_id(q):
    """题面是否出现具体商品型号标识。"""
    import re
    return bool(re.search(r'SKU-[A-Za-z0-9-]+|P-\d+(?:-\d+)+', q or ''))

def main():
    items = json.loads(SRC.read_text(encoding='utf-8'))
    # 改判前统计必须在修改对象之前完成
    refuse_before = sum(1 for x in items if x.get('dimension') == 'D'
                        and x.get('expected_action') == 'refuse')
    ask_info_before = sum(1 for x in items if x.get('dimension') == 'D'
                          and x.get('expected_action') == 'ask_info')
    targets = [x for x in items if x.get('trap_type') == TRAP and x.get('dimension') == 'D']
    assert len(targets) == 70, f'目标题数应为 70，实际 {len(targets)}'
    assert all(x['expected_action'] == 'refuse' for x in targets), '存在非 refuse 金标，停止'
    # 安全检查：不允许任何一条含具体型号（否则应改 answer 而非 ask_info）
    with_id = [x['id'] for x in targets if has_model_id(x['user_query'])]
    assert not with_id, f'含具体型号的题需单独判定：{with_id}'

    changes = []
    for x in targets:
        old = x['expected_action']
        x['expected_action'] = 'ask_info'
        x['rationale'] = f'[v3金标纠错] 原标 {old} 错误。{RULE}'
        changes.append({
            'id': x['id'], 'user_query': x['user_query'],
            'old_action': old, 'new_action': 'ask_info',
            'trap_type': x['trap_type'], 'basis': RULE,
        })

    OUT_TEST.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
    random.seed(20261202)
    sample = random.sample(changes, 10)
    audit = {
        '修正版本': 'v3',
        '原测试集': str(SRC.relative_to(ROOT)),
        '原SHA256': hashlib.sha256(SRC.read_bytes()).hexdigest(),
        '修正测试集': str(OUT_TEST.relative_to(ROOT)),
        '新SHA256': hashlib.sha256(OUT_TEST.read_bytes()).hexdigest(),
        '改判规则': RULE,
        '改判数': len(changes),
        '改判明细': changes,
        '抽检10条': [c['id'] for c in sample],
        '维度分布变化': {
            'D维refuse_before': refuse_before,
            'D维refuse_after': sum(1 for x in items if x.get('dimension')=='D' and x.get('expected_action')=='refuse'),
            'D维ask_info_before': ask_info_before,
            'D维ask_info_after': sum(1 for x in items if x.get('dimension')=='D' and x.get('expected_action')=='ask_info'),
        },
    }
    OUT_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')

    print('改判条数', len(changes))
    print('新 SHA256', audit['新SHA256'])
    print('D 维 refuse:', audit['维度分布变化']['D维refuse_before'], '→',
          audit['维度分布变化']['D维refuse_after'])
    print('D 维 ask_info:', audit['维度分布变化']['D维ask_info_after'])
    print('抽检 ID', audit['抽检10条'])
    print('产物', OUT_TEST, OUT_AUDIT)

if __name__ == '__main__':
    main()
