"""warfr OAuth2 客户端 + 资源 API 封装（IPOA 作为接入方）。"""
from __future__ import annotations

import secrets
import time
import urllib.parse

import requests
from flask import request, session

import db
from config import Config


class WarfrError(Exception):
    pass


def _cfg(key: str, fallback: str = "") -> str:
    """优先读后台「站点设置」，为空回落到环境变量（config）。"""
    try:
        v = (db.get_setting(key) or "").strip()
    except Exception:  # noqa: BLE001 - 启动早期 db 未就绪时用环境变量
        v = ""
    return v or (fallback or "").strip()


_OAUTH_STATE_TTL = 600  # 10 分钟

# 服务端内存 state 存储：state -> 签发时间戳。
# 部分授权方式（如复制链接/跨站回调）浏览器不携带 session cookie，
# 仅靠 session 存 state 会校验失败且空 session 回写把用户顶下线；
# 因此采用「session 优先 + 内存兜底」双通道校验。
_OAUTH_STATES: dict[str, float] = {}


def _prune_states() -> None:
    now = time.time()
    for k in [k for k, ts in _OAUTH_STATES.items() if now - ts > _OAUTH_STATE_TTL]:
        _OAUTH_STATES.pop(k, None)


def _warfr_base() -> str:
    """warfr 基地址跟随当前请求主机名族（localhost ↔ 127.0.0.1）。

    用户从哪个主机名访问 IPOA，就跳转到同族主机名的 warfr 授权页，
    使 warfr 的登录态 cookie 在授权页直接可用，避免「跳过去要重登、
    回调后又因主机名切换丢失 IPOA 会话」的连锁问题。非请求上下文或
    非本地主机名时回落到配置的 WARFR_BASE_URL。
    """
    try:
        host = (request.host or "").split(":")[0].strip().lower()
    except RuntimeError:
        return _cfg("warfr_base_url", Config.WARFR_BASE_URL)
    if host in ("localhost", "127.0.0.1"):
        base = _cfg("warfr_base_url", Config.WARFR_BASE_URL)
        port = urllib.parse.urlparse(base).port or 5001
        return f"http://{host}:{port}"
    return _cfg("warfr_base_url", Config.WARFR_BASE_URL)


def build_authorize_url(state: str) -> str:
    redirect_uri = _callback_url()
    q = urllib.parse.urlencode({
        "client_id": _cfg("warfr_client_id", Config.WARFR_CLIENT_ID),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": Config.WARFR_SCOPES,
        "state": state,
    })
    return f"{_warfr_base()}/oauth/authorize?{q}"


def _callback_url() -> str:
    """回调地址跟随用户当前访问的主机名（localhost / 127.0.0.1 均可）。

    若强制使用固定 BASE_URL，从「另一个」主机名进入的用户其 session cookie
    不会随回调带回（跨主机名），state 校验失败且空 session 回写会把用户顶下线。
    授权与换 token 两步都在请求上下文内，host_url 一致，满足 warfr 对
    redirect_uri 一致性的要求（两个回调地址均已在 warfr 登记）。
    """
    try:
        base = request.host_url.rstrip("/")
    except RuntimeError:
        base = _cfg("site_base_url", Config.BASE_URL)
    return f"{base}/api/auth/callback"


def exchange_code(code: str) -> dict:
    """授权码 → 令牌 + userinfo。"""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _callback_url(),
        "client_id": _cfg("warfr_client_id", Config.WARFR_CLIENT_ID),
        "client_secret": _cfg("warfr_client_secret", Config.WARFR_CLIENT_SECRET),
    }
    try:
        resp = requests.post(f"{_warfr_base()}/oauth/token", json=data, timeout=15)
    except requests.RequestException as e:
        raise WarfrError(f"连接 warfr 失败：{e}") from e
    if resp.status_code != 200:
        try:
            desc = resp.json().get("error_description") or resp.json().get("error")
        except ValueError:
            desc = resp.text[:200]
        raise WarfrError(f"换取令牌失败：{desc}")
    tok = resp.json()
    userinfo = tok.get("userinfo")
    if userinfo is None:
        userinfo = fetch_userinfo(tok.get("access_token", ""))
    return {"token": tok, "userinfo": userinfo}


def fetch_userinfo(access_token: str) -> dict:
    try:
        resp = requests.get(
            f"{_warfr_base()}/oauth/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
    except requests.RequestException as e:
        raise WarfrError(f"获取用户信息失败：{e}") from e
    if resp.status_code != 200:
        raise WarfrError("获取用户信息失败：令牌无效")
    return resp.json()


def fetch_my_works(access_token: str) -> list[dict]:
    """拉取用户在 warfr 的作品列表（快捷提交用）。"""
    try:
        resp = requests.get(
            f"{_warfr_base()}/api/oauth/me/works",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=30,
        )
    except requests.RequestException as e:
        raise WarfrError(f"连接 warfr 失败：{e}") from e
    if resp.status_code != 200:
        raise WarfrError("读取 warfr 作品失败，请重新登录 warfr 授权")
    body = resp.json()
    return body.get("data") or []


def make_state() -> str:
    """生成 state：同时写入 session（带时间戳）与服务端内存表。"""
    _prune_states()
    state = secrets.token_urlsafe(16)
    _OAUTH_STATES[state] = time.time()
    session["oauth_state"] = state
    return state


def check_state(state: str) -> bool:
    """校验 state：session 匹配优先；cookie 丢失时回退到内存表一次性消费。"""
    if not state:
        return False
    # 通道 1：session（同浏览器常规流程；命中即销毁）
    expected = session.get("oauth_state")
    if expected and secrets.compare_digest(state, expected):
        session.pop("oauth_state", None)
        _OAUTH_STATES.pop(state, None)
        return True
    # 通道 2：内存表（cookie 丢失/跨站回调场景；一次性消费 + 过期清理）
    ts = _OAUTH_STATES.pop(state, None)
    if ts is not None:
        return (time.time() - ts) <= _OAUTH_STATE_TTL
    return False


def absolutize_warfr_url(url: str | None) -> str | None:
    """warfr 返回的 /avatars/xx、/assets/covers/xx 补全为可访问的完整 URL。"""
    if not url:
        return None
    if url.startswith(("http://", "https://")):
        return url
    return f"{Config.WARFR_PUBLIC_URL}{url}"
