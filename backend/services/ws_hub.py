"""WebSocket 通知推送中心：登录用户长连接，服务端主动推送未读提醒。

- 连接挂在 /ws/notify（蓝图 notifications 里注册），按 session uid 归属用户
- notify_user 落库后调 push(user_id, payload)，前端收到即刷新铃铛
- 内存映射即可（单进程部署）；多 worker 部署需换 Redis 等外部总线
"""
from __future__ import annotations

import json
import threading

# user_id -> set[ws]
_clients: dict[int, set] = {}
_lock = threading.Lock()


def register(user_id: int, ws) -> None:
    with _lock:
        _clients.setdefault(user_id, set()).add(ws)


def unregister(user_id: int, ws) -> None:
    with _lock:
        conns = _clients.get(user_id)
        if not conns:
            return
        conns.discard(ws)
        if not conns:
            _clients.pop(user_id, None)


def push(user_id: int, payload: dict) -> None:
    """向该用户所有在线连接推送；发送失败的连接直接剔除。"""
    data = json.dumps(payload, ensure_ascii=False)
    with _lock:
        conns = list(_clients.get(user_id) or ())
    dead = []
    for ws in conns:
        try:
            ws.send(data)
        except Exception:  # noqa: BLE001
            dead.append(ws)
    for ws in dead:
        unregister(user_id, ws)


def push_all(payload: dict) -> None:
    with _lock:
        snapshot = list(_clients.items())
    for uid, _ in snapshot:
        push(uid, payload)


# ---------------- 公开实况频道（/ws/live，无需登录） ----------------
_live_clients: set = set()


def register_live(ws) -> None:
    with _lock:
        _live_clients.add(ws)


def unregister_live(ws) -> None:
    with _lock:
        _live_clients.discard(ws)


def push_live() -> None:
    """作品/投票/审核等影响首页实况的数据变更后调用，通知所有在线访客刷新。"""
    data = json.dumps({"type": "live"}, ensure_ascii=False)
    with _lock:
        conns = list(_live_clients)
    dead = []
    for ws in conns:
        try:
            ws.send(data)
        except Exception:  # noqa: BLE001
            dead.append(ws)
    for ws in dead:
        unregister_live(ws)
