#!/bin/bash
# 最小门禁（T00）：pytest + 合成标注扫描 + secret 扫描。三处全过才 exit 0。
set -u
cd "$(dirname "$0")/.."
fail=0
echo "== gate: pytest =="
.venv/bin/python -m pytest tests/ -q
rc=$?
if [ $rc -eq 5 ]; then echo "PASS gate.pytest（尚无测试，no tests collected——T01 起不得再出现 5）"
elif [ $rc -eq 0 ]; then echo "PASS gate.pytest"
else echo "FAIL gate.pytest"; fail=1; fi
echo "== gate: check_labels =="
.venv/bin/python scripts/check_labels.py || fail=1
echo "== gate: check_secrets =="
.venv/bin/python scripts/check_secrets.py || fail=1
echo "== gate: accept_skeleton =="
.venv/bin/python scripts/accept_skeleton.py || fail=1
exit $fail
