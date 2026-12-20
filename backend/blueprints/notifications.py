"""站内通知中心：我的通知列表、未读数、已读管理、WebSocket 实时推送。"""
from __future__ import annotations

from flask import Blueprint, jsonify

import db
from blueprints.auth import current_user, require_login
from services import ws_hub

bp = Blueprint("notifications", __name__)


def ok(data=None):
    return jsonify({"ok": True, "data": data})


def err(message: str, code: int = 400):
    return jsonify({"ok": False, "error": message}), code


@bp.get("/api/me/notifications")
def my_notifications():
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    return ok({
        "list": db.list_notifications(u["id"]),
        "unread": db.unread_count(u["id"]),
    })


@bp.post("/api/me/notifications/read-all")
def read_all():
    resp = require_login()
    if resp:
        return resp
    db.mark_all_read(current_user()["id"])
    return ok(True)


@bp.post("/api/me/notifications/<int:nid>/read")
def read_one(nid: int):
    resp = require_login()
    if resp:
        return resp
    if not db.mark_read(nid, current_user()["id"]):
        return err("通知不存在", 404)
    return ok(True)


def register_ws(sock) -> None:
    """注册 WebSocket 路由（由 app.py 传入 flask_sock.Sock 实例）。

    连接即按 session uid 归属用户，阻塞等待直至断开；服务端推送走 ws_hub。
    """
    @sock.route("/ws/notify")
    def notify_ws(ws):
        u = current_user()
        if not u:
            ws.close()
            return
        ws_hub.register(u["id"], ws)
        try:
            while True:
                # 只用于保活/检测断开，客户端消息内容忽略
                if ws.receive() is None:
                    break
        except Exception:  # noqa: BLE001
            pass
        finally:
            ws_hub.unregister(u["id"], ws)

    @sock.route("/ws/live")
    def live_ws(ws):
        """公开实况频道：无需登录，首页赛事实况面板实时刷新用。"""
        ws_hub.register_live(ws)
        try:
            while True:
                if ws.receive() is None:
                    break
        except Exception:  # noqa: BLE001
            pass
        finally:
            ws_hub.unregister_live(ws)
