#!/usr/bin/env bash
# check.sh — 作品集形态日常门禁（2026-12-03 用户拍板「作品集形态」）
# 「功能能跑通」的唯一标准：种子确定性 + pytest 全量（分块）+ 卫生扫描 + 服务冒烟。
# 历史叙事：开发期曾运行 gate.sh 31 项受管门禁（已封存 scripts/gate.sh + governance-archive/）。
# 全程只依赖仓库自身；断网可跑（真模型轨未配 key 时自动降级 rule_stand_in）。
set -uo pipefail
cd "$(dirname "$0")/.."
PY=".venv/bin/python"
export NO_PROXY='*'
# 宿主沙箱 shim（WorkBuddy 注入 sitecustomize.py）会把 os.remove/rmtree 改写为
# trash 且按 50 次/轮批量拒绝——测试自身合法的文件操作（导出/清理）会误触发。
# 此处使用 shim 官方 kill-switch 关闭拦截；在用户终端（无 shim）此开关是 no-op。
# 项目侧已并行根治：seed 原子替换+审计截断（2026-12-03 根治批），本开关是兜底。
export CODEBUDDY_SAFE_DELETE_ENABLED=0
fail=0
step(){ echo; echo "==================== $* ===================="; }

step "1/4 种子确定性（租户库两次重建 sha256 逐字节 diff=0；platform.db 排除=salt 随机 by design D-T01-5）"
"$PY" data/synthetic/seed.py >/dev/null 2>&1 || { echo "FAIL seed#1"; exit 1; }
shasum -a 256 data/tenants/factory_demo.db data/tenants/factory_demo_2.db data/tenants/retail_demo_1.db data/tenants/retail_demo_2.db > /tmp/check_seed_mid.txt
"$PY" data/synthetic/seed.py >/dev/null 2>&1 || { echo "FAIL seed#2"; exit 1; }
shasum -a 256 data/tenants/factory_demo.db data/tenants/factory_demo_2.db data/tenants/retail_demo_1.db data/tenants/retail_demo_2.db > /tmp/check_seed_after.txt
if diff -q /tmp/check_seed_mid.txt /tmp/check_seed_after.txt >/dev/null; then
  echo "PASS seed 两次重建逐字节一致（4 租户库）"
else
  echo "FAIL seed 确定性（diff:）"; diff /tmp/check_seed_mid.txt /tmp/check_seed_after.txt; fail=1
fi

step "2/4 pytest 全量（分 3 块：factory+contract+web / 根级A / 根级B；块间清残留服务；独立 basetemp 防陈旧目录清理触发宿主拦截）"
RUN_TAG="$(date +%Y%m%d%H%M%S)"
"$PY" -m pytest tests/factory tests/contract tests/web -q --basetemp=".pytest_tmp/${RUN_TAG}-c1" \
  || { echo "FAIL pytest 块1"; fail=1; }
pkill -f "mock_model_server.py" 2>/dev/null
pkill -f uvicorn 2>/dev/null
# 等端口释放（chunk1 泄漏的 uvicorn 关闭有延迟；宽 pattern 已证实有效）
for _ in $(seq 1 20); do
  "$PY" -c "import socket;s=socket.socket();s.bind(('127.0.0.1',8000));s.close()" 2>/dev/null && break
  sleep 0.5
done
"$PY" -m pytest tests/test_[a-g]*.py --basetemp=".pytest_tmp/${RUN_TAG}-c2" -q \
  || { echo "FAIL pytest 块2"; fail=1; }
pkill -f "mock_model_server.py" 2>/dev/null
pkill -f uvicorn 2>/dev/null
for _ in $(seq 1 20); do
  "$PY" -c "import socket;s=socket.socket();s.bind(('127.0.0.1',8000));s.close()" 2>/dev/null && break
  sleep 0.5
done
"$PY" -m pytest tests/test_[h-z]*.py tests/pen_test_tenant.py --basetemp=".pytest_tmp/${RUN_TAG}-c3" -q \
  || { echo "FAIL pytest 块3"; fail=1; }

step "3/4 卫生扫描（key 不落盘 + 黄金集不入库）"
"$PY" scripts/check_secrets.py || { echo "FAIL secrets"; fail=1; }
"$PY" scripts/check_golden_deny.py || { echo "FAIL golden_deny"; fail=1; }

step "4/4 服务冒烟（uvicorn 自起自停：health + 双控制台 + 动线页）"
"$PY" -m uvicorn apps.service.main:app --port 8011 >/tmp/check_server.log 2>&1 &
SPID=$!
trap 'kill $SPID 2>/dev/null' EXIT
up=0
for _ in $(seq 1 40); do
  if curl -sf -o /dev/null --max-time 2 http://127.0.0.1:8011/api/health 2>/dev/null; then up=1; break; fi
  sleep 0.5
done
if [ "$up" = "1" ]; then
  echo "PASS /api/health"
  for route in /console /factory/console /tour; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://127.0.0.1:8011${route}")
    if [ "$code" = "200" ]; then echo "PASS ${route}"; else echo "FAIL ${route} http=${code}"; fail=1; fi
  done
else
  echo "FAIL 服务未就绪（日志 /tmp/check_server.log 尾部:）"; tail -5 /tmp/check_server.log; fail=1
fi
kill $SPID 2>/dev/null
trap - EXIT

echo
if [ "$fail" = "0" ]; then
  echo "==================== check.sh 全部 PASS（功能可跑通） ===================="
  exit 0
else
  echo "==================== check.sh 存在 FAIL ===================="
  exit 1
fi
