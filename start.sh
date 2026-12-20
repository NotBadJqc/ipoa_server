#!/usr/bin/env bash
# 启动 IPOA 赛事系统（后端 Flask + 前端 Vite 构建产物）。
#
# 用法:
#   ./start.sh                     # 建 venv + 装依赖 + 构建前端 + 前台启动 (0.0.0.0:5002)
#   PORT=8080 ./start.sh           # 指定端口
#   HOST=127.0.0.1 ./start.sh      # 指定监听地址
#   DEBUG=1 ./start.sh             # Flask 调试模式
#   NO_VENV=1 ./start.sh           # 不建虚拟环境, 直接用系统 python3
#   SKIP_FRONTEND=1 ./start.sh     # 跳过前端构建 (已有 frontend/dist 时可用)
#   SKIP_INSTALL=1 ./start.sh      # 跳过 pip/npm 安装 (依赖已就绪时加速启动)
#
# 登录说明：本系统无本地登录表单，统一通过 WARFR OAuth 登录。
# 首次启动前请在 backend/.env 配置 WARFR_BASE_URL / WARFR_CLIENT_ID / WARFR_CLIENT_SECRET
# （凭证来自 warfr 管理后台 → OAuth 应用管理），否则登录入口不可用。

set -euo pipefail

# ---------- 路径 ----------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

# ---------- 配置 (环境变量可覆盖) ----------
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-${IPOA_PORT:-5002}}"
DEBUG="${DEBUG:-0}"
NO_VENV="${NO_VENV:-0}"
SKIP_FRONTEND="${SKIP_FRONTEND:-0}"
SKIP_INSTALL="${SKIP_INSTALL:-0}"

log()  { echo "[INFO] $*"; }
warn() { echo "[WARN] $*" >&2; }
die()  { echo "[ERROR] $*" >&2; exit 1; }

# ---------- 选择 Python ----------
command -v python3 >/dev/null 2>&1 || \
  die "未找到 python3，请先安装 (Debian/Ubuntu: sudo apt install python3 python3-venv python3-pip)"
log "系统 Python: $(python3 --version)"

# ---------- 虚拟环境 ----------
if [[ "$NO_VENV" == "1" ]]; then
  PYTHON="python3"; PIP="python3 -m pip"
else
  VENV_DIR="$BACKEND_DIR/venv"
  # 目录可能存在但创建中断，不能只检查目录是否存在。
  if [[ ! -x "$VENV_DIR/bin/python3" && ! -x "$VENV_DIR/bin/python" ]]; then
    if [[ -d "$VENV_DIR" ]]; then
      warn "发现不完整的虚拟环境，重新创建 -> $VENV_DIR"
      rm -rf "$VENV_DIR"
    else
      log "创建虚拟环境 -> $VENV_DIR"
    fi
    python3 -m venv "$VENV_DIR" || \
      die "创建虚拟环境失败。Debian/Ubuntu 请安装 python3-venv 和 python3-pip，或使用 NO_VENV=1 ./start.sh"
  fi
  # shellcheck disable=SC1091
  source "$VENV_DIR/bin/activate"
  # 部分发行版创建的 venv 只提供 python3，不保证存在 python 软链接。
  if [[ -x "$VENV_DIR/bin/python3" ]]; then
    PYTHON="$VENV_DIR/bin/python3"
  else
    PYTHON="$VENV_DIR/bin/python"
  fi
  [[ -x "$PYTHON" ]] || die "虚拟环境解释器不存在：$PYTHON，请删除 backend/venv 后重试"
  PIP="$PYTHON -m pip"
fi

# ---------- 安装后端依赖 ----------
if [[ "$SKIP_INSTALL" != "1" ]]; then
  log "升级 pip ..."
  $PIP install --upgrade pip >/dev/null 2>&1 || warn "pip 升级失败, 继续"
  log "安装后端依赖 ..."
  if ! $PIP install --only-binary=:all: -r "$BACKEND_DIR/requirements.txt"; then
    warn "二进制 wheel 安装失败, 回退到源码构建 ..."
    $PIP install -r "$BACKEND_DIR/requirements.txt"
  fi
else
  log "SKIP_INSTALL=1, 跳过 pip 安装"
fi

# ---------- 后端依赖预检 ----------
$PYTHON - <<'PY'
import importlib.util, sys
missing = [m for m in ("flask", "requests", "flask_sock", "simple_websocket")
           if not importlib.util.find_spec(m)]
if missing:
    print("[ERROR] 缺少依赖: " + ", ".join(missing), file=sys.stderr); sys.exit(1)
print("[INFO] 后端依赖预检通过")
PY

# ---------- 构建前端 ----------
if [[ "$SKIP_FRONTEND" == "1" ]]; then
  log "SKIP_FRONTEND=1, 跳过前端构建"
  [[ -f "$FRONTEND_DIR/dist/index.html" ]] || warn "未发现 frontend/dist/index.html, 页面可能无法显示"
else
  command -v npm >/dev/null 2>&1 || \
    die "未找到 npm，请安装 Node.js 18+ (https://nodejs.org) 或用 SKIP_FRONTEND=1 复用已构建的 dist"
  log "Node: $(node --version 2>/dev/null || echo '?')  npm: $(npm --version)"
  pushd "$FRONTEND_DIR" >/dev/null
  if [[ "$SKIP_INSTALL" != "1" ]]; then
    # npm 输出合并到 stdout，避免只采集 stdout 的面板/守护进程看不到报错。
    NPM_FLAGS="--no-audit --no-fund"
    MIRROR="https://registry.npmmirror.com"
    if [[ -f package-lock.json ]]; then
      log "安装前端依赖 (npm ci) ..."
      if ! npm ci $NPM_FLAGS 2>&1; then
        warn "npm ci 失败，使用 npmmirror 镜像重试 ..."
        if ! npm ci $NPM_FLAGS --registry="$MIRROR" 2>&1; then
          warn "npm ci 仍失败（可能 lock 与 package.json 不同步），回退 npm install ..."
          npm install $NPM_FLAGS --registry="$MIRROR" 2>&1
        fi
      fi
    else
      log "安装前端依赖 (npm install) ..."
      npm install $NPM_FLAGS 2>&1 || \
        npm install $NPM_FLAGS --registry="$MIRROR" 2>&1
    fi
  fi
  log "构建前端 (npm run build) ..."
  npm run build 2>&1
  popd >/dev/null
fi

# ---------- 确保运行时目录存在 ----------
mkdir -p "$BACKEND_DIR/data" "$BACKEND_DIR/data/uploads"

# ---------- WARFR OAuth 凭证预检 ----------
if [[ -f "$BACKEND_DIR/.env" ]]; then
  if ! grep -q "^WARFR_CLIENT_ID=." "$BACKEND_DIR/.env" 2>/dev/null; then
    warn "backend/.env 未配置 WARFR_CLIENT_ID / WARFR_CLIENT_SECRET，WARFR OAuth 登录将不可用"
  fi
else
  warn "未发现 backend/.env，请配置 WARFR_BASE_URL / WARFR_CLIENT_ID / WARFR_CLIENT_SECRET 后重启"
fi

# ---------- 启动 ----------
export IPOA_PORT="$PORT"
[[ "$DEBUG" == "1" ]] && export FLASK_DEBUG=1
cd "$BACKEND_DIR"
log "启动服务: http://${HOST}:${PORT}  (DEBUG=${DEBUG})"
log "WebSocket 通知：/ws/notify（需 flask-sock，Flask threaded 服务器原生支持）"
log "注意：不使用 waitress——它不支持 WebSocket，会导致 /ws/* 全部失效"

exec $PYTHON -c "
import os
from app import app
host = '${HOST}'
port = int(os.environ.get('IPOA_PORT', '${PORT}'))
debug = bool(os.environ.get('FLASK_DEBUG'))
if debug:
    print('[INFO] DEBUG 模式：使用 Flask 内置服务器（热重载、错误页）')
# 站内通知 / 赛事实况依赖 WebSocket（flask-sock + simple-websocket），
# 必须使用 Flask threaded 内置服务器；waitress/gunicorn 同步 worker 均不支持 WS。
app.run(host=host, port=port, debug=debug, threaded=True)
"
