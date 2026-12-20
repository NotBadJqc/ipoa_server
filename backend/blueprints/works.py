"""作品提交：表单、文件上传、我的提交、warfr 快捷提交。"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import uuid
from datetime import datetime

import requests
from flask import Blueprint, Response, jsonify, request, send_from_directory, session

import db
import warfr
from blueprints.auth import current_user, require_login
from config import Config
from services import ws_hub
from submissions_store import (
    get_submission,
    get_submission_by_user,
    serialize_submission,
    update_submission,
)

bp = Blueprint("works", __name__)

TOOL_CHOICES = ("PowerPoint", "Keynote", "WPS")


def _parse_tool(raw) -> str:
    tool = (raw or "").strip()
    return tool if tool in TOOL_CHOICES else "PowerPoint"


def _parse_bool(raw) -> int:
    return 1 if str(raw).lower() in ("1", "true", "yes", "on") else 0


def ok(data=None):
    return jsonify({"ok": True, "data": data})


def err(message: str, code: int = 400):
    return jsonify({"ok": False, "error": message}), code


def _stage_allows_submission() -> str | None:
    if db.get_setting("stage") != "submission":
        return "当前不在作品提交阶段，无法提交或修改"
    start = db.get_setting("stage_submission_start")
    if start:
        try:
            start_dt = datetime.fromisoformat(start)
            if datetime.now() < start_dt:
                return f"报名/提交尚未开始，开始时间：{start_dt.strftime('%Y-%m-%d %H:%M')}"
        except ValueError:
            pass
    deadline = db.get_setting("stage_submission_end") or db.get_setting("submission_deadline")
    if deadline:
        try:
            if datetime.now() > datetime.fromisoformat(deadline):
                return "作品提交已截止"
        except ValueError:
            pass
    return None


def _save_upload(fileobj, ext_ok: set[str], sub_dir: str) -> tuple[str, int]:
    filename = fileobj.filename or ""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ext_ok:
        raise ValueError(f"不支持的文件格式：{ext or '未知'}（允许：{'、'.join(sorted(ext_ok))}）")
    os.makedirs(os.path.join(Config.UPLOAD_DIR, sub_dir), exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(Config.UPLOAD_DIR, sub_dir, name)
    fileobj.save(path)
    return name, os.path.getsize(path)


def _validate_payload(p: dict, require_all: bool = True) -> str | None:
    title = (p.get("title") or "").strip()
    if require_all and not title:
        return "请填写作品名"
    if title and len(title) > 80:
        return "作品名过长（80 字以内）"
    if p.get("work_type") not in ("original", "adapt"):
        return "请选择作品类型（原创 / 改编）"
    if p.get("work_type") == "adapt" and require_all and not (p.get("adapt_from") or "").strip():
        return "改编作品请填写原型作品信息"
    if require_all and not ((p.get("download_link") or "").strip() or p.get("file_path")):
        return "请填写作品下载链接或直接上传作品文件"
    if require_all and not _parse_shots(p):
        return "请至少上传 1 张作品截图"
    if require_all and not (p.get("intro") or "").strip():
        return "请填写作品介绍"
    qq = (p.get("qq") or "").strip()
    if require_all and not re.fullmatch(r"\d{5,12}", qq):
        return "请填写正确的 QQ 号"
    if p.get("download_link"):
        link = p["download_link"].strip()
        if not re.match(r"^https?://", link):
            return "下载链接需以 http(s):// 开头"
    return None


def _parse_shots(p) -> list[str]:
    raw = p.get("screenshots")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = []
    if not isinstance(raw, list):
        return []
    return [str(x).strip() for x in raw if isinstance(x, str) and x.strip()][: Config.MAX_SCREENSHOTS]


# ---------------- 提交 / 编辑 ----------------
@bp.post("/api/works")
def create_or_update():
    """提交作品（每人仅 1 件；截止前可无限次修改，保留最后一次为最终交稿）。"""
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    blocked = _stage_allows_submission()
    if blocked:
        return err(blocked, 403)

    p = request.form.to_dict() if request.form else (request.get_json(silent=True) or {})
    existing = get_submission_by_user(u["id"])
    is_new = existing is None

    file_path = file_name = None
    file_size = None
    f = request.files.get("file")
    if f is not None and f.filename:
        try:
            file_name, size = _save_upload(f, Config.ALLOWED_WORK_EXT, "works")
        except ValueError as e:
            return err(str(e))
        file_path = f"works/{file_name}"
        file_size = size
        if size > Config.MAX_FILE_SIZE:
            return err("作品文件超过 200MB 上限")

    err_msg = _validate_payload(p, require_all=True)
    if err_msg:
        return err(err_msg)

    fields = {
        "title": (p.get("title") or "").strip(),
        "work_type": p.get("work_type"),
        "adapt_from": (p.get("adapt_from") or "").strip() or None,
        "version": (p.get("version") or "v1.0").strip(),
        "finish_date": (p.get("finish_date") or "").strip() or None,
        "tool": _parse_tool(p.get("tool")),
        "has_vba": _parse_bool(p.get("has_vba")),
        "download_link": (p.get("download_link") or "").strip() or None,
        "screenshots": json.dumps(_parse_shots(p), ensure_ascii=False),
        "intro": (p.get("intro") or "").strip(),
        "qq": (p.get("qq") or "").strip(),
        "agree": 1 if str(p.get("agree")) in ("1", "true", "True") else 0,
        "status": "submitted",
        "submitted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        # 重新修改后进入重新评审：清除旧 AI 结果与评分状态
        "ai_status": "pending",
        "ai_score": None,
        "ai_comment": None,
        "ai_detail": None,
        "ai_error": None,
    }
    if file_path:
        fields.update({"file_path": file_path, "file_name": f.filename, "file_size": file_size})

    sub_id = existing["id"] if existing else None
    if is_new:
        from submissions_store import create_submission

        fields["source"] = (p.get("source") or "ipoa")
        warfr_wid = p.get("warfr_work_id")
        if warfr_wid:
            try:
                fields["warfr_work_id"] = int(warfr_wid)
            except (TypeError, ValueError):
                pass
        sub_id = create_submission(user_id=u["id"], **fields)
    else:
        # 仅允许修改部分内容：状态进入 submitted 重新排队（进入初审后由 stage 锁控制）
        update_submission(existing["id"], **fields)
        sub_id = existing["id"]

    # DeepSeek 自动评分（后台线程）
    ai_key = Config.DEEPSEEK_API_KEY or db.get_setting("deepseek_api_key")
    if db.get_setting("ai_enabled", "1") == "1" and ai_key:
        import deepseek_ai

        deepseek_ai.score_async(sub_id)

    ws_hub.push_live()
    return ok(serialize_submission(get_submission(sub_id), with_ai=True))


@bp.post("/api/works/upload-screenshot")
def upload_screenshot():
    resp = require_login()
    if resp:
        return resp
    if "file" not in request.files:
        return err("缺少文件")
    try:
        name, _size = _save_upload(request.files["file"], Config.ALLOWED_IMAGE_EXT, "shots")
    except ValueError as e:
        return err(str(e))
    return ok({"name": name, "url": f"/files/shots/{name}"})


@bp.get("/files/<path:subpath>")
def serve_file(subpath: str):
    return send_from_directory(Config.UPLOAD_DIR, subpath)


# ---------------- 我的提交 ----------------
@bp.get("/api/me/submission")
def my_submission():
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    s = get_submission_by_user(u["id"])
    if not s:
        return ok(None)
    data = serialize_submission(s, with_ai=True)
    data["file_path"] = s.get("file_path")
    return ok(data)


def _warfr_img_proxy(url: str | None) -> str | None:
    """warfr 作品图片改走本站代理：浏览器可能无法直连 warfr（内网地址/混合内容）。

    指向 warfr 的地址统一改写为 /api/warfr-file?p=<path>；第三方直链原样返回。
    """
    if not url:
        return None
    u = url
    if u.startswith(("http://", "https://")):
        base = warfr._warfr_base().rstrip("/")
        pub = (Config.WARFR_PUBLIC_URL or "").rstrip("/")
        for b in {base, pub} - {""}:
            if u.startswith(b + "/"):
                u = u[len(b):]
                break
        else:
            return u  # 非 warfr 的外链，浏览器可直接访问
    if not u.startswith("/"):
        u = "/" + u
    return "/api/warfr-file?p=" + urllib.parse.quote(u, safe="")


@bp.get("/api/warfr-file")
def warfr_file():
    """代理 warfr 的图片/文件资源（仅允许 warfr 站内路径，防开放代理）。"""
    p = request.args.get("p", "")
    if not p.startswith("/") or p.startswith("//"):
        return err("非法路径", 400)
    try:
        r = requests.get(f"{warfr._warfr_base().rstrip('/')}{p}", timeout=20)
    except requests.RequestException:
        return err("连接 warfr 失败", 502)
    if r.status_code != 200:
        return err("资源不存在", 404)
    ct = r.headers.get("Content-Type", "application/octet-stream")
    return Response(
        r.content,
        content_type=ct,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@bp.get("/api/me/warfr-works")
def warfr_works():
    """快捷提交：拉取用户在 warfr 的作品（OAuth Bearer）。"""
    resp = require_login()
    if resp:
        return resp
    token = session.get("warfr_token") or ""
    try:
        works = warfr.fetch_my_works(token)
    except warfr.WarfrError as e:
        return err(str(e), 502)
    out = []
    for w in works:
        ver = w.get("current_version") or {}
        shots = list(w.get("images") or [])
        if w.get("cover_url"):
            shots.insert(0, w["cover_url"])
        dl = ver.get("download_url") or None
        out.append({
            "id": w.get("id"),
            "reg_no": w.get("reg_no"),
            "title": w.get("title"),
            "description": w.get("description") or "",
            "work_type": "adapt" if w.get("work_type") == "adapt" else "original",
            "version": ver.get("version_label") or None,
            "screenshots": [_warfr_img_proxy(u) for u in shots if u],
            "download_url": warfr.absolutize_warfr_url(dl) if dl and dl.startswith("/") else dl,
            "cover_url": _warfr_img_proxy(w.get("cover_url")),
        })
    return ok(out)


@bp.post("/api/me/qq")
def save_qq():
    resp = require_login()
    if resp:
        return resp
    p = request.get_json(silent=True) or {}
    qq = (p.get("qq") or "").strip()
    if not re.fullmatch(r"\d{5,12}", qq):
        return err("请填写正确的 QQ 号")
    with db.get_conn() as c:
        c.execute("UPDATE ipoa_users SET qq=? WHERE id=?", (qq, current_user()["id"]))
    return ok(True)


@bp.post("/api/me/profile")
def save_profile():
    """更新基本信息（昵称 / QQ / 邮箱）。"""
    resp = require_login()
    if resp:
        return resp
    p = request.get_json(silent=True) or {}
    u = current_user()
    fields = {}
    if "display_name" in p:
        dn = (p.get("display_name") or "").strip()
        if not dn:
            return err("昵称不能为空")
        if len(dn) > 24:
            return err("昵称不能超过 24 个字符")
        fields["display_name"] = dn
    if "qq" in p:
        qq = (p.get("qq") or "").strip()
        if qq and not re.fullmatch(r"\d{5,12}", qq):
            return err("请填写正确的 QQ 号")
        fields["qq"] = qq or None
    if "email" in p:
        em = (p.get("email") or "").strip()
        if em and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", em):
            return err("请填写正确的邮箱地址")
        fields["email"] = em or None
    if not fields:
        return err("没有可更新的字段")
    sets = ", ".join(f"{k}=?" for k in fields)
    with db.get_conn() as c:
        c.execute(f"UPDATE ipoa_users SET {sets} WHERE id=?", (*fields.values(), u["id"]))
    return ok(True)
