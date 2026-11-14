#!/bin/bash
# negative_checks.sh（T-G1-10，design §3；T-G2-4 增用例 14，T-G3-4 增用例 15）：
# 对用例逐条喂坏样本 → 捕获 FAIL → 还原。
# 只验证 pass 不验证 fail 的门禁不是门禁（E8）。坏样本绝不 commit；脚本结尾断言 git status --porcelain 为空。
# 用例 11 为结构性检查（CI 调用同一 gate.sh 的 grep 取证），无反向喂坏样本，标注 N/A。
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
PASS_COUNT=0
FAIL_COUNT=0

# expect_fail <用例号> <命令...>：断言命令非零退出（检查能红）
expect_fail() {
  local n=$1
  shift
  if "$@" > /dev/null 2>&1; then
    echo "NEG-$n BAD: 喂坏样本后检查仍 PASS（门禁失效！）"
    FAIL_COUNT=$((FAIL_COUNT + 1))
  else
    echo "NEG-$n OK: 坏样本被捕获（检查红）"
    PASS_COUNT=$((PASS_COUNT + 1))
  fi
}
restore() {
  git checkout -- "$1" 2>/dev/null || true
}

echo "===== negative_checks（14 条反向 + 1 条 N/A） ====="

# 清陈旧 pyc（写入+还原可能发生在同一秒，pyc 头的 mtime 秒级校验会复用陈旧字节码）
find tests -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true

# 用例 1：注入失败断言 → pytest 红
printf '\n\ndef test_zz_negative_fail():\n    assert False\n' >> tests/test_seed.py
expect_fail 1 $PY -m pytest tests/ -q
restore tests/test_seed.py

# 用例 2：注入 skip 测试 → no-skip 红
printf 'import pytest\n\n\n@pytest.mark.skip(reason="neg")\ndef test_zz_neg():\n    assert True\n' > tests/test_zz_neg.py
pytest_out=$($PY -m pytest tests/ -q 2>&1)
expect_fail 2 $PY scripts/check_no_skip.py <<< "$pytest_out"
rm tests/test_zz_neg.py

# 用例 3：删 README 标注行 → labels 红
grep -v "合成演示数据 · 规则替身" README.md > README.md.neg && mv README.md.neg README.md
expect_fail 3 $PY scripts/check_labels.py
restore README.md

# 用例 4：临时文件写 api_key（占位样本，非真实 key；本脚本命中已登记豁免） → secrets 红
printf 'api_key="test"\n' > zz_neg_key.py
expect_fail 4 $PY scripts/check_secrets.py
rm zz_neg_key.py

# 用例 5：假黄金集文件 force-add → golden_deny 红
mkdir -p data/eval_gold_private && echo x > data/eval_gold_private/seed.json
git add -f data/eval_gold_private/seed.json
expect_fail 5 $PY scripts/check_golden_deny.py
git rm -f --cached data/eval_gold_private/seed.json -q && rm -rf data/eval_gold_private

# 用例 6：B 包 platform 改他产品 → pack_platform 红
$PY - <<'PYEOF'
import json
p = "apps/service/packs/retail_aftersales.json"
d = json.load(open(p, encoding="utf-8"))
d["platform"] = "manufacturing"
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PYEOF
expect_fail 6 $PY scripts/check_pack_platform.py
restore apps/service/packs/retail_aftersales.json

# 用例 7：注入检查失败（accept_skeleton 文件头置败——append 会被 main() 的 sys.exit 短路） → 红
$PY - <<'PYEOF'
s = open("scripts/accept_skeleton.py", encoding="utf-8").read()
open("scripts/accept_skeleton.py", "w", encoding="utf-8").write("import sys\nsys.exit(1)\n" + s)
PYEOF
expect_fail 7 $PY scripts/accept_skeleton.py
restore scripts/accept_skeleton.py

# 用例 8：lock 文件加幽灵条目 → deps 红
echo "zz-ghost==0.0.0" >> requirements.lock.txt
expect_fail 8 $PY scripts/check_deps.py
restore requirements.lock.txt

# 用例 9：白名单外出站调用点 → network 红
printf 'import socket\ns = socket.socket()\n' > apps/zz_neg_out.py
expect_fail 9 $PY scripts/check_network.py
rm apps/zz_neg_out.py

# 用例 10：改控制面文件（judge.py 追加一行） → control_plane 红
printf '\n# negative-check tweak\n' >> apps/service/judge.py
expect_fail 10 $PY scripts/check_control_plane.py
restore apps/service/judge.py

# 用例 11：结构性检查（CI workflow 调用同一 gate.sh 的 grep 取证），无喂坏样本
echo "NEG-11 N/A: 结构性检查，反向=无（check_ci_same_gate 取证见 gate.sh 用例 11）"

# 用例 12：改受保护检查文件 → protected 红
printf '\n# negative-check tweak\n' >> tests/test_judge.py
expect_fail 12 $PY scripts/check_protected.py
restore tests/test_judge.py

# 用例 13：契约形状改错（JUDGE_ORDER 重排） → 消费者契约红
$PY - <<'PYEOF'
p = "tests/contract/base_schema.py"
s = open(p, encoding="utf-8").read()
s2 = s.replace('JUDGE_ORDER = ["escalation", "block", "intent", "fallback"]',
               'JUDGE_ORDER = ["escalation", "intent", "block", "fallback"]')
assert s2 != s
open(p, "w", encoding="utf-8").write(s2)
PYEOF
expect_fail 13 $PY -m pytest tests/contract/test_consumer_b.py -q
restore tests/contract/base_schema.py

# 用例 14：改坏期望快照一条 → eval 回归红（T-G2-4；run_eval 步骤 0 自重建种子，无残留）
$PY - <<'PYEOF'
import json
p = "data/eval/expected.json"
d = json.load(open(p, encoding="utf-8"))
d["cases"]["c-ref-001"]["expected_answer"] = "故意改坏的期望答案"
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PYEOF
expect_fail 14 $PY scripts/run_eval.py
restore data/eval/expected.json

# 用例 15：注入失败断言到越权套件 → 渗透闸红（T-G3-4）
printf '\n\ndef test_zz_neg_pen_fail():\n    assert False\n' >> tests/pen_test_tenant.py
expect_fail 15 $PY -m pytest tests/pen_test_tenant.py -q
restore tests/pen_test_tenant.py

echo "===== negative_checks 汇总 ====="
find tests -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
leftover=$(git status --porcelain)
if [ -n "$leftover" ]; then
  echo "FAIL 还原不完整，git status 残留："
  echo "$leftover"
  exit 1
fi
if [ $FAIL_COUNT -ne 0 ] || [ $PASS_COUNT -ne 14 ]; then
  echo "FAIL 反向验证未全捕获: OK=$PASS_COUNT/14 BAD=$FAIL_COUNT"
  exit 1
fi
echo "ALL NEG OK：14/14 坏样本全部变红并还原，git status 干净"
