"""IPOA 赛事系统配置：环境变量 + 合理默认值。"""
from __future__ import annotations

import os

_BASE = os.path.dirname(os.path.abspath(__file__))


def _load_dotenv() -> None:
    """读取 backend/.env（若存在）补全环境变量，不覆盖已有值。"""
    path = os.path.join(_BASE, ".env")
    if not os.path.isfile(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


_load_dotenv()


class Config:
    # ---- SQLite ----
    SQLITE_PATH = os.environ.get("IPOA_SQLITE_PATH", os.path.join(_BASE, "data", "ipoa.db"))
    BASE_DIR = _BASE
    UPLOAD_DIR = os.environ.get("IPOA_UPLOAD_DIR", os.path.join(_BASE, "data", "uploads"))

    # ---- 服务 ----
    PORT = int(os.environ.get("IPOA_PORT", "5002"))
    # 对外基础地址（OAuth 回调用；空则用 request.host_url）
    BASE_URL = os.environ.get("IPOA_BASE_URL", "").rstrip("/")

    # ---- warfr 对接 ----
    WARFR_BASE_URL = os.environ.get("WARFR_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    WARFR_OAUTH_AUTHORIZE = f"{WARFR_BASE_URL}/oauth/authorize"
    WARFR_OAUTH_TOKEN = f"{WARFR_BASE_URL}/oauth/token"
    WARFR_OAUTH_USERINFO = f"{WARFR_BASE_URL}/oauth/userinfo"
    WARFR_API_MY_WORKS = f"{WARFR_BASE_URL}/api/oauth/me/works"
    # OAuth 应用凭证：需先在 warfr 管理后台创建 OAuth 应用后填入
    WARFR_CLIENT_ID = os.environ.get("WARFR_CLIENT_ID", "")
    WARFR_CLIENT_SECRET = os.environ.get("WARFR_CLIENT_SECRET", "")
    WARFR_SCOPES = "basic email works"
    # warfr 站点可访问的静态资源（封面/图片）相对路径的补全前缀
    WARFR_PUBLIC_URL = os.environ.get("WARFR_PUBLIC_URL", WARFR_BASE_URL)

    # ---- DeepSeek 开放平台 ----
    DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    DEEPSEEK_VISION_MODEL = os.environ.get("DEEPSEEK_VISION_MODEL", DEEPSEEK_MODEL)

    # ---- 业务 ----
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024          # 作品文件上限 200MB（作品提交协议）
    MAX_FILE_SIZE = 200 * 1024 * 1024
    ALLOWED_WORK_EXT = {".pptx", ".pptm", ".ppsm", ".potx", ".key", ".zip", ".7z"}
    ALLOWED_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    MAX_SCREENSHOTS = 9
    VOTES_PER_USER = 3                              # 每人共计最多可投 3 票
    SECRET_KEY_FILE = os.path.join(_BASE, "data", "ipoa_secret.key")
