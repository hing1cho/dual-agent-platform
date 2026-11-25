#!/bin/bash
# install.sh — FactoryAgent Demo 私有化安装脚本（A M5，specs/a-m5-privatization-poc
# specs.md S1/design §1；Docker 降级口径=变更单①：**零容器交付物**，本脚本为非容器
# 四步安装——venv → 离线 wheelhouse 安装 → seed → 服务说明；Docker Compose=生产参考
# （deploy/README.md 边界节），本脚本与 Compose 零关联）。
#
# 用法：
#   bash deploy/install.sh [--target <dir>] [--dry-run]
#     --target   安装目标目录（默认 ./factoryagent-demo；.venv 与服务说明落此处，
#                代码与数据留在仓库——单机单进程 Demo 口径）
#     --dry-run  零写仅打印步骤（验收判据①）
#
# 步骤（specs.md S1 逐字四步）：
#   1 python -m venv <target>/.venv
#   2 <venv>pip install --no-index --find-links <repo>/wheelhouse/ -r requirements.txt（离线安装）
#   3 python data/synthetic/seed.py（合成演示数据，幂等重建）
#   4 生成服务说明（launchd plist / systemd unit 模板文本渲染）
#
# 前置：wheelhouse/ 已由 scripts/build_wheelhouse.py 构建（一次性网络，见
# deploy/OFFLINE.md）；构建与部署同机同 Python 次版本（本批验证=3.15.2）。
# wheelhouse 为 cp315 专属，默认解释器优先探测 python3.15 以匹配 wheelhouse；
# 显式 PYTHON= 覆盖仍优先（部署机自定义次版本时须自行保证 wheelhouse 同版本）。
# 错误即退（set -euo pipefail）；REPO_ROOT 自推导不写死绝对路径（design §1）。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TARGET="$(pwd)/factoryagent-demo"
DRY_RUN=0
# 默认解释器优先匹配 wheelhouse 的 Python 次版本（cp315 → python3.15），
# 避免 PATH 中 python3 指向其他次版本时触发 litellm fastuuid marker 错配缺件。
if [ -n "${PYTHON:-}" ]; then
  PYTHON_BIN="$PYTHON"
elif command -v python3.15 >/dev/null 2>&1; then
  PYTHON_BIN=python3.15
else
  PYTHON_BIN=python3
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "未知参数: $1（用法见脚本头注释）"; exit 2 ;;
  esac
done

# 目标目录规约：--dry-run 零写（不创建目录）；正常模式才 mkdir -p
if [ "$DRY_RUN" -eq 1 ]; then
  [ -d "$TARGET" ] && TARGET="$(cd "$TARGET" && pwd)"
else
  mkdir -p "$TARGET"
  TARGET="$(cd "$TARGET" && pwd)"
fi
VENV_DIR="$TARGET/.venv"
VENV_PY="$VENV_DIR/bin/python"
PORT=8000

echo "== FactoryAgent Demo 私有化安装（合成演示数据；非容器四步，Docker=生产参考）"
echo "   仓库根（代码/数据所在）：$REPO_ROOT"
echo "   安装目标（venv/服务说明）：$TARGET"
echo "   Python：$PYTHON_BIN"

# 前置检查：wheelhouse 在位（离线安装依赖）；--dry-run 同样提示
if [ ! -d "$REPO_ROOT/wheelhouse" ] || [ -z "$(ls -A "$REPO_ROOT/wheelhouse" 2>/dev/null)" ]; then
  echo "ERROR wheelhouse/ 不存在或为空——先执行离线依赖构建：" >&2
  echo "     $PYTHON_BIN scripts/build_wheelhouse.py（需网络一次，指引=deploy/OFFLINE.md）" >&2
  exit 1
fi

step1_venv() {
  echo "-- 步骤 1/4：创建虚拟环境 python -m venv $VENV_DIR"
  [ "$DRY_RUN" -eq 1 ] && { echo "   （dry-run 跳过）"; return 0; }
  "$PYTHON_BIN" -m venv "$VENV_DIR"
}

step2_offline_install() {
  echo "-- 步骤 2/4：离线安装 pip install --no-index --find-links wheelhouse/ -r requirements.txt"
  [ "$DRY_RUN" -eq 1 ] && { echo "   （dry-run 跳过）"; return 0; }
  "$VENV_PY" -m pip install --no-index \
    --find-links "$REPO_ROOT/wheelhouse" \
    -r "$REPO_ROOT/requirements.txt"
}

step3_seed() {
  echo "-- 步骤 3/4：生成种子数据 python data/synthetic/seed.py（幂等；合成演示数据）"
  [ "$DRY_RUN" -eq 1 ] && { echo "   （dry-run 跳过）"; return 0; }
  (cd "$REPO_ROOT" && "$VENV_PY" data/synthetic/seed.py)
}

step4_service_docs() {
  echo "-- 步骤 4/4：生成服务说明（launchd plist + systemd unit 模板文本渲染）"
  [ "$DRY_RUN" -eq 1 ] && { echo "   （dry-run 跳过）"; return 0; }
  cat > "$TARGET/launchd.factoryagent.demo.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!-- launchd 服务说明模板（合成演示数据；非容器形态，load 命令见 deploy/README.md） -->
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.factoryagent.demo</string>
  <key>ProgramArguments</key>
  <array>
    <string>$VENV_PY</string>
    <string>-m</string><string>uvicorn</string>
    <string>apps.service.main:app</string>
    <string>--host</string><string>127.0.0.1</string>
    <string>--port</string><string>$PORT</string>
  </array>
  <key>WorkingDirectory</key><string>$REPO_ROOT</string>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
PLIST
  cat > "$TARGET/factoryagent-demo.service" <<UNIT
# systemd 服务说明模板（合成演示数据；非容器形态，enable 命令见 deploy/README.md）
[Unit]
Description=FactoryAgent Demo (synthetic demo data)
After=network.target

[Service]
Type=simple
WorkingDirectory=$REPO_ROOT
ExecStart=$VENV_PY -m uvicorn apps.service.main:app --host 127.0.0.1 --port $PORT
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
}

step1_venv
step2_offline_install
step3_seed
step4_service_docs

echo "== 部署摘要"
echo "   模式：非容器单机单进程（Demo 口径；Docker Compose=生产参考，未交付容器——deploy/README.md 边界节）"
echo "   仓库根：${REPO_ROOT}（代码+data/tenants 种子库所在）"
echo "   venv：$VENV_DIR"
echo "   启动：cd $REPO_ROOT && $VENV_PY -m uvicorn apps.service.main:app --host 127.0.0.1 --port $PORT"
echo "   服务说明：$TARGET/launchd.factoryagent.demo.plist + $TARGET/factoryagent-demo.service（模板，装载命令见 deploy/README.md）"
echo "   数据边界：合成演示数据（seed.py 幂等重建）；回滚=删 venv/服务文件/重建种子（deploy/README.md）"
[ "$DRY_RUN" -eq 1 ] && echo "   （--dry-run：以上为零写演练，未创建任何文件）"
# 显式 exit 0：末行 [ ] && echo 复合命令在完整安装分支返回 1=脚本 rc=1
# （0005 课"领域工具验证生效"——管道验收遮蔽 rc 的自纠，T05 抓出）
exit 0
