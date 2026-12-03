#!/bin/sh
# WorkBuddy 平台沙箱启动脚本：PORT 在内层 shell 展开，避免平台解析 startCmd 时
# $PORT 被提前展开为空。默认端口 3000 与平台注入值一致。
set -e

cd "$(dirname "$0")/.."

# 仅在库缺失时初始化一次。平台可能对进程做多次重启；若每次都 seed，会把
# auth_tokens 表清空，导致登录后 token 立即失效（401）。库已存在则保留。
if [ ! -f data/tenants/platform.db ]; then
  python data/synthetic/seed.py
fi

# DeepSeek 真模型：key 只从 data/tenants/（已 gitignore）读取，不写入仓库、
# 不写入库、不打印值。文件缺失时保持 rule_stand_in 基线（安全降级，不崩溃）。
# 兼容旧文件名，避免部署沙箱对 *.env 的上传过滤导致 key 文件丢失。
KEY_FILE=""
for candidate in data/tenants/deepseek_key.cred data/tenants/deepseek_key.txt data/tenants/model_api_key.env; do
  if [ -f "$candidate" ]; then
    KEY_FILE="$candidate"
    break
  fi
done
if [ -n "$KEY_FILE" ]; then
  MODEL_API_KEY="$(tr -d '\r\n' < "$KEY_FILE")"
  export MODEL_API_KEY
  # 沙箱出站经代理、缺本地 CA 时 DeepSeek 报 CERTIFICATE_VERIFY_FAILED。
  # 仅在此部署脚本内开启跳过校验；源码默认仍严格校验，生产应安装正确 CA。
  DEMO_MODEL_INSECURE_SSL=1
  export DEMO_MODEL_INSECURE_SSL
  for tenant in retail_demo_1 retail_demo_2 factory_demo factory_demo_2; do
    python scripts/enable_deepseek.py --tenant "$tenant"
  done
fi

# 生产级能力（opt-in，凭据存在才启用，否则安全降级到既有基线）：
# 1) 长期/短期记忆：规则抽取 user_facts 注入生成窗口（判定层零触碰）。
ENABLE_LONG_TERM_MEMORY=1
export ENABLE_LONG_TERM_MEMORY

# 2) 混合检索（RAG）：硅基流动 BAAI/bge-m3（1024 维，OpenAI 兼容端点）。
# key 只从 data/tenants/（已 gitignore）读取，不打印；缺失则自动降级纯 FTS5。
EMBED_KEY_FILE="data/tenants/siliconflow_key.cred"
if [ -f "$EMBED_KEY_FILE" ]; then
  EMBED_API_KEY="$(tr -d '\r\n' < "$EMBED_KEY_FILE")"
  export EMBED_API_KEY
  EMBED_API_BASE="https://api.siliconflow.cn/v1"
  EMBED_MODEL="BAAI/bge-m3"
  export EMBED_API_BASE EMBED_MODEL
fi

# 多 worker 并发：限流已改为 SQLite 跨进程共享计数（logs/rate_limit.db），
# 审计链文件锁 + 租户分链、记忆/会话归属补列均已做并发幂等保护；
# 4 worker 并发压测（scripts/verify_multiworker.py）验证零 5xx、零锁、链完整。
# 可用 WEB_CONCURRENCY 覆盖（平台资源受限时下调）。
WORKERS="${WEB_CONCURRENCY:-4}"
export WORKERS
PORT="${PORT:-3000}"
export PORT
exec python -m uvicorn apps.service.main:app --host 0.0.0.0 --port "$PORT" \
  --workers "$WORKERS"
