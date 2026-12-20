"""IPOA 认证：本地账户注册登录 / warfr OAuth2 登录 / 会话。"""
from __future__ import annotations

import re
import urllib.parse

from flask import Blueprint, jsonify, redirect, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import db
import warfr
from config import Config

bp = Blueprint("auth", __name__)

_USERNAME_RE = re.compile(r"^[\w一-龥.-]{2,24}$")


def _validate_credentials(username: str, password: str) -> str | None:
    if not username or not _USERNAME_RE.match(username):
        return "用户名需为 2-24 位字母、数字、中文或 _ . -"
    if not password or not (6 <= len(password) <= 64):
        return "密码长度需为 6-64 位"
    return None


def _start_session(u: dict) -> None:
    session.clear()
    session["uid"] = u["id"]


def current_user() -> dict | None:
    uid = session.get("uid")
    return db.get_user(uid) if uid is not None else None


def require_login():
    """守卫函数：返回错误响应或 None（放行）。视图内显式调用。"""
    u = current_user()
    if not u:
        return jsonify({"ok": False, "error": "请先登录"}), 401
    if u.get("is_banned"):
        return jsonify({"ok": False, "error": "账号已被封禁"}), 403
    return None


def require_role(min_role: str):
    """user < reviewer < admin < superadmin。"""
    def _guard():
        resp = require_login()
        if resp:
            return resp
        u = current_user()
        if db.ROLE_WEIGHT.get(u["role"], 0) < db.ROLE_WEIGHT.get(min_role, 0):
            return jsonify({"ok": False, "error": "无权限"}), 403
        return None
    return _guard


def serialize_with_flags(u: dict) -> dict:
    """serialize_user + 前端所需附加标志位。"""
    data = db.serialize_user(u)
    data["can_manage"] = db.ROLE_WEIGHT.get(u["role"], 0) >= db.ROLE_WEIGHT["admin"]
    data["can_review"] = db.ROLE_WEIGHT.get(u["role"], 0) >= db.ROLE_WEIGHT["reviewer"]
    data["warfr_bound"] = bool(u.get("warfr_uid"))
    data["has_password"] = bool(u.get("password_hash"))
    return data


@bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    email = (data.get("email") or "").strip()
    err_msg = _validate_credentials(username, password)
    if err_msg:
        return jsonify({"ok": False, "error": err_msg}), 400
    if db.get_user_by_username(username):
        return jsonify({"ok": False, "error": "用户名已被占用"}), 409
    u = db.create_local_user(
        username=username,
        password_hash=generate_password_hash(password),
        email=email,
    )
    # 首位注册用户自动成为超级管理员
    if db.count_users() == 1 and u["role"] != "superadmin":
        db.set_role(u["id"], "superadmin")
        u = db.get_user(u["id"])
    _start_session(u)
    return jsonify({"ok": True, "data": serialize_with_flags(u)})


@bp.post("/api/auth/local-login")
def local_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"ok": False, "error": "请输入用户名和密码"}), 400
    u = db.get_user_by_username(username)
    if not u or not u.get("password_hash") or not check_password_hash(u["password_hash"], password):
        return jsonify({"ok": False, "error": "用户名或密码错误"}), 401
    if u.get("is_banned"):
        return jsonify({"ok": False, "error": "账号已被封禁"}), 403
    _start_session(u)
    return jsonify({"ok": True, "data": serialize_with_flags(u)})


@bp.get("/api/auth/login")
def login():
    client_id = (db.get_setting("warfr_client_id") or "").strip() or Config.WARFR_CLIENT_ID
    if not client_id:
        return jsonify({"ok": False, "error": "系统未配置 warfr OAuth 应用（WARFR_CLIENT_ID）"}), 500
    state = warfr.make_state()
    return redirect(warfr.build_authorize_url(state))


@bp.get("/api/auth/callback")
def callback():
    error = request.args.get("error")
    if error:
        return redirect(f"/?auth_error={urllib.parse.quote('warfr 授权被拒绝或失败')}")
    code = request.args.get("code", "")
    state = request.args.get("state", "")
    if not code or not warfr.check_state(state):
        return redirect("/?auth_error=" + urllib.parse.quote("授权状态校验失败，请重试"))
    try:
        result = warfr.exchange_code(code)
    except warfr.WarfrError as e:
        return redirect("/?auth_error=" + urllib.parse.quote(str(e)))

    info = result["userinfo"] or {}
    warfr_uid = int(info.get("id") or info.get("sub") or 0)
    if not warfr_uid:
        return redirect("/?auth_error=" + urllib.parse.quote("warfr 用户信息无效"))
    token = result["token"] or {}
    pending = {
        "warfr_uid": warfr_uid,
        "username": info.get("username") or f"warfr_{warfr_uid}",
        "display_name": info.get("display_name") or info.get("username") or "",
        "avatar": warfr.absolutize_warfr_url(info.get("avatar")),
        "email": info.get("email"),
        "token": token.get("access_token", ""),
        "scope": token.get("scope", ""),
    }

    uid = session.get("uid")
    if uid is not None:
        # 已登录：直接绑定到当前用户
        existing = db.get_user_by_warfr_uid(warfr_uid)
        if existing and existing["id"] != uid:
            return redirect("/?auth_error=" + urllib.parse.quote("该 warfr 账号已绑定到其他账户"))
        db.bind_warfr_identity(
            uid,
            warfr_uid=warfr_uid,
            display_name=pending["display_name"],
            avatar=pending["avatar"],
            email=pending["email"],
        )
        session["warfr_token"] = pending["token"]
        session["warfr_scope"] = pending["scope"]
        return redirect("/account/me?bound=1")

    # 未登录：暂存授权信息，引导注册/登录本地账户后再绑定
    session["pending_warfr"] = pending
    return redirect("/login?bind=warfr")


@bp.post("/api/auth/warfr-bind")
def warfr_bind():
    resp = require_login()
    if resp:
        return resp
    pending = session.get("pending_warfr")
    if not pending:
        return jsonify({"ok": False, "error": "无待绑定的 warfr 授权"}), 400
    uid = session["uid"]
    existing = db.get_user_by_warfr_uid(pending["warfr_uid"])
    if existing and existing["id"] != uid:
        return jsonify({"ok": False, "error": "该 warfr 账号已绑定到其他账户"}), 409
    u = db.bind_warfr_identity(
        uid,
        warfr_uid=pending["warfr_uid"],
        display_name=pending.get("display_name", ""),
        avatar=pending.get("avatar"),
        email=pending.get("email"),
    )
    session["warfr_token"] = pending.get("token", "")
    session["warfr_scope"] = pending.get("scope", "")
    session.pop("pending_warfr", None)
    return jsonify({"ok": True, "data": serialize_with_flags(u)})


@bp.post("/api/auth/warfr-unbind")
def warfr_unbind():
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    if not u.get("warfr_uid"):
        return jsonify({"ok": False, "error": "当前未绑定 warfr 账号"}), 400
    if not u.get("password_hash"):
        return jsonify({"ok": False, "error": "请先设置登录密码再解绑"}), 400
    u = db.unbind_warfr_identity(u["id"])
    session.pop("warfr_token", None)
    session.pop("warfr_scope", None)
    return jsonify({"ok": True, "data": serialize_with_flags(u)})


@bp.post("/api/auth/set-password")
def set_password():
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    data = request.get_json(silent=True) or {}
    password = data.get("password") or ""
    old_password = data.get("old_password") or ""
    if not (6 <= len(password) <= 64):
        return jsonify({"ok": False, "error": "密码长度需为 6-64 位"}), 400
    if u.get("password_hash") and not check_password_hash(u["password_hash"], old_password):
        return jsonify({"ok": False, "error": "原密码错误"}), 400
    with db.get_conn() as c:
        c.execute("UPDATE ipoa_users SET password_hash=? WHERE id=?",
                  (generate_password_hash(password), u["id"]))
    return jsonify({"ok": True, "data": serialize_with_flags(db.get_user(u["id"]))})


@bp.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@bp.get("/api/auth/me")
def me():
    u = current_user()
    if not u:
        return jsonify({"ok": True, "data": None})
    return jsonify({"ok": True, "data": serialize_with_flags(u)})
