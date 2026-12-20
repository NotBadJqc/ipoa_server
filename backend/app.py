"""IPOA 赛事系统 Flask 入口。

- Python + Flask 后端，Vue 3 前端（frontend/dist）
- 通过 OAuth2 接入 warfr 账号体系（见 warfr.py / blueprints/auth.py）
- 提交作品后自动调用 DeepSeek 评分（deepseek_ai.py）
"""
from __future__ import annotations

import os
import secrets

from flask import Flask, jsonify, send_from_directory

import db
from config import Config


def _ensure_secret_key() -> str:
    os.makedirs(os.path.dirname(Config.SECRET_KEY_FILE), exist_ok=True)
    if os.path.exists(Config.SECRET_KEY_FILE):
        with open(Config.SECRET_KEY_FILE, "r") as f:
            s = f.read().strip()
            if s:
                return s
    s = secrets.token_hex(32)
    with open(Config.SECRET_KEY_FILE, "w") as f:
        f.write(s)
    return s


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.secret_key = _ensure_secret_key()
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH
    app.config["JSON_AS_ASCII"] = False
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    db.init_db()

    from blueprints.admin import bp as admin_bp
    from blueprints.auth import bp as auth_bp
    from blueprints.notifications import bp as notifications_bp, register_ws
    from blueprints.public import bp as public_bp
    from blueprints.review import bp as review_bp
    from blueprints.works import bp as works_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(works_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(notifications_bp)

    # WebSocket：站内通知实时推送（/ws/notify）
    try:
        from flask_sock import Sock
        register_ws(Sock(app))
    except ImportError:
        print("[app] flask_sock 未安装，WebSocket 通知推送不可用（pip install flask-sock）")

    FRONTEND_DIST = os.environ.get(
        "IPOA_FRONTEND_DIST",
        os.path.join(os.path.dirname(Config.BASE_DIR), "frontend", "dist"),
    )

    # WACLOS 隐私保护引擎：为每次响应注入统一隐私安全响应头
    from services import waclos

    @app.after_request
    def _waclos_headers(resp):
        for k, v in waclos.security_headers().items():
            resp.headers[k] = v
        return resp

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "service": "ipoa"})

    @app.get("/")
    @app.get("/<path:path>")
    def spa(path: str = ""):
        full = os.path.join(FRONTEND_DIST, path)
        if path and os.path.isfile(full):
            return send_from_directory(FRONTEND_DIST, path)
        index = os.path.join(FRONTEND_DIST, "index.html")
        if os.path.isfile(index):
            return send_from_directory(FRONTEND_DIST, "index.html")
        return jsonify({"ok": False, "error": "前端未构建，请先在 frontend 目录执行 npm run build"}), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=False)
