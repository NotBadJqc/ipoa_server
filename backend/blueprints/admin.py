"""管理后台：用户角色、赛程控制、统计、奖项核算、通知与邮件。"""
from __future__ import annotations

import json
import math

from flask import Blueprint, jsonify, request

import db
import review_assignment
import scoring
from config import Config
from blueprints.auth import current_user, require_login
from services import mailer, mail_queue
from services import ws_hub
from submissions_store import (
    avg_scores, count_submissions, delete_scores, get_submission,
    list_assignments, list_scores, list_submissions, remove_assignments,
    serialize_submission, update_submission, upsert_score, vote_count,
)

bp = Blueprint("admin", __name__)


def ok(data=None):
    return jsonify({"ok": True, "data": data})


def err(message: str, code: int = 400):
    return jsonify({"ok": False, "error": message}), code


def _admin_guard(min_role: str = "admin"):
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    if db.ROLE_WEIGHT.get(u["role"], 0) < db.ROLE_WEIGHT.get(min_role, 0):
        return err("无权限", 403)
    return None


# ---------------- 用户管理 ----------------
@bp.get("/api/admin/users")
def users():
    guard = _admin_guard()
    if guard:
        return guard
    return ok([db.serialize_user(u) for u in db.list_users()])


@bp.post("/api/admin/users/<int:uid>/role")
def set_role(uid: int):
    guard = _admin_guard()
    if guard:
        return guard
    me = current_user()
    target = db.get_user(uid)
    if not target:
        return err("用户不存在", 404)
    role = (request.get_json(silent=True) or {}).get("role")
    if role not in db.ROLE_WEIGHT:
        return err("无效角色")
    # 超管才能授予/收回超管与管理员；不能操作比自己权限高或同级的账号（超管除外）
    if db.ROLE_WEIGHT.get(me["role"], 0) < 3:
        if role in ("admin", "superadmin"):
            return err("仅超级管理员可设置管理员/超级管理员", 403)
        if db.ROLE_WEIGHT.get(target["role"], 0) >= 2:
            return err("无权限操作该用户", 403)
    db.set_role(uid, role)
    return ok(db.serialize_user(db.get_user(uid)))


@bp.post("/api/admin/users/<int:uid>/ban")
def ban(uid: int):
    guard = _admin_guard()
    if guard:
        return guard
    me = current_user()
    target = db.get_user(uid)
    if not target:
        return err("用户不存在", 404)
    if target["id"] == me["id"]:
        return err("不能封禁自己")
    if db.ROLE_WEIGHT.get(target["role"], 0) >= db.ROLE_WEIGHT.get(me["role"], 0) and me["role"] != "superadmin":
        return err("无权限操作该用户", 403)
    banned = bool((request.get_json(silent=True) or {}).get("banned"))
    db.set_banned(uid, banned)
    return ok(db.serialize_user(db.get_user(uid)))


@bp.post("/api/admin/users/<int:uid>/review-stages")
def set_review_stages(uid: int):
    """设置用户的审核阶段标记：初审/复审/终审审核员。"""
    guard = _admin_guard()
    if guard:
        return guard
    target = db.get_user(uid)
    if not target:
        return err("用户不存在", 404)
    stages = (request.get_json(silent=True) or {}).get("stages") or []
    if not isinstance(stages, list):
        return err("stages 必须是数组")
    clean = [s for s in stages if s in db.REVIEW_STAGES]
    # 去重保序
    seen, uniq = set(), []
    for s in clean:
        if s not in seen:
            seen.add(s)
            uniq.append(s)
    db.set_review_stages(uid, uniq)
    return ok(db.serialize_user(db.get_user(uid)))


# ---------------- 评委分配 ----------------
@bp.get("/api/admin/review-assignments")
def review_assignments_overview():
    guard = _admin_guard()
    if guard:
        return guard
    return ok(review_assignment.overview())


@bp.post("/api/admin/review-assignments/auto")
def review_assignments_auto():
    """按阶段标记随机自动分配；reset=true 时先清空该阶段重新分配。"""
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    stage = p.get("stage")
    if stage not in db.REVIEW_STAGES:
        return err("无效的评审阶段")
    reset = bool(p.get("reset"))
    result = review_assignment.auto_assign(stage, reset=reset)
    result["overview"] = review_assignment.stage_overview(stage)
    return ok(result)


@bp.post("/api/admin/review-assignments/auto-all")
def review_assignments_auto_all():
    """全流程全自动分配：初审→复审→终审依次随机分配。"""
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    reset = bool(p.get("reset"))
    return ok(review_assignment.auto_assign_all(reset=reset))


@bp.get("/api/admin/reviewers")
def admin_reviewers():
    """全部可评审用户（审核员及以上、未封禁）及其阶段标记。"""
    guard = _admin_guard()
    if guard:
        return guard
    out = [
        {
            "id": u["id"],
            "username": u["username"],
            "display_name": u["display_name"],
            "review_stages": db.parse_review_stages(u.get("review_stages")),
        }
        for u in db.list_users()
        if db.ROLE_WEIGHT.get(u["role"], 0) >= db.ROLE_WEIGHT["reviewer"]
        and not u["is_banned"]
    ]
    return ok(out)


@bp.post("/api/admin/review-assign")
def review_assign_manual():
    """手动指派：将某作品某阶段分配给指定评委（替换该阶段现有分配）。"""
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    try:
        sub_id = int(p.get("sub_id"))
        reviewer_id = int(p.get("reviewer_id"))
    except (TypeError, ValueError):
        return err("参数无效")
    stage = p.get("stage")
    done, msg = review_assignment.assign_manual(sub_id, stage, reviewer_id)
    if not done:
        return err(msg)
    return ok({"sub_id": sub_id, "stage": stage, "reviewer_id": reviewer_id})


# ---------------- 赛程 / 设置 ----------------
SETTING_KEYS = {
    "stage", "submission_deadline", "prelim_deadline", "vote_deadline",
    "stage_submission_start", "stage_submission_end",
    "stage_preliminary_start", "stage_preliminary_end",
    "stage_vote_start", "stage_vote_end",
    "stage_final_start", "stage_final_end",
    "stage_publicize_start", "stage_publicize_end",
    "announcement", "ai_enabled", "ai_standard", "site_name", "site_desc", "site_base_url",
    "rules_content", "theme_colors",
    "deepseek_api_key", "site_logo", "site_favicon", "oauth_icon",
    "warfr_base_url", "warfr_client_id", "warfr_client_secret",
    "smtp_enabled", "smtp_host", "smtp_port", "smtp_security",
    "smtp_user", "smtp_pass", "smtp_from_addr", "smtp_from_name",
}
# 阶段结束时间 → 旧截止键（提交/初审/投票的强制校验仍读旧键）
_STAGE_END_SYNC = {
    "stage_submission_end": "submission_deadline",
    "stage_preliminary_end": "prelim_deadline",
    "stage_vote_end": "vote_deadline",
}
# 密钥类设置：回传时掩码，留空/掩码值不覆盖
_SECRET_SETTING_KEYS = ("deepseek_api_key", "smtp_pass", "warfr_client_secret")
STAGES = ("submission", "preliminary", "vote", "final", "publicize", "ended")
_BRAND_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".svg"}
_BRAND_MAX = 2 * 1024 * 1024


@bp.post("/api/admin/brand-upload")
def brand_upload():
    """上传站点 logo / favicon，落盘到 uploads/assets 并写回 settings。"""
    guard = _admin_guard()
    if guard:
        return guard
    kind = (request.form.get("kind") or "").strip()
    if kind not in ("logo", "favicon", "oauth_icon"):
        return err("kind 必须是 logo、favicon 或 oauth_icon")
    f = request.files.get("file")
    if not f or not f.filename:
        return err("请选择文件")
    import os
    import secrets
    import time
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in _BRAND_EXT:
        return err("仅支持 png/jpg/jpeg/webp/gif/ico/svg 格式")
    f.seek(0, os.SEEK_END)
    if f.tell() > _BRAND_MAX:
        return err("图片不能超过 2MB")
    f.seek(0)
    name = f"{kind}-{int(time.time())}-{secrets.token_hex(4)}{ext}"
    asset_dir = os.path.join(Config.UPLOAD_DIR, "assets")
    os.makedirs(asset_dir, exist_ok=True)
    f.save(os.path.join(asset_dir, name))
    url = f"/files/assets/{name}"
    # oauth_icon 不落 site_ 前缀
    key = "oauth_icon" if kind == "oauth_icon" else f"site_{kind}"
    db.set_setting(key, url)
    return ok({"url": url})


@bp.get("/api/admin/settings")
def get_settings():
    guard = _admin_guard()
    if guard:
        return guard
    s = db.all_settings()
    if s.get("deepseek_api_key"):
        s["deepseek_api_key"] = s["deepseek_api_key"][:6] + "****"
    s["deepseek_key_set"] = bool(s.get("deepseek_api_key")) or bool(__import__("config").Config.DEEPSEEK_API_KEY)
    s.pop("deepseek_api_key", None)
    s["smtp_pass_set"] = bool(s.get("smtp_pass"))
    if s.get("smtp_pass"):
        s["smtp_pass"] = "****"
    s.pop("smtp_pass", None)
    s["warfr_secret_set"] = bool(s.get("warfr_client_secret")) or bool(
        __import__("config").Config.WARFR_CLIENT_SECRET)
    s.pop("warfr_client_secret", None)
    return ok(s)


@bp.post("/api/admin/settings")
def save_settings():
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    for k, v in p.items():
        if k not in SETTING_KEYS:
            continue
        if k == "stage" and v not in STAGES:
            return err("无效的赛事阶段")
        if k in _SECRET_SETTING_KEYS and "****" in str(v):
            continue  # 掩码值不覆盖
        if k in _SECRET_SETTING_KEYS and not str(v).strip():
            continue
        db.set_setting(k, str(v))
    # 阶段结束时间同步到旧截止键（works.py 提交校验、投票校验读旧键）
    for src, dst in _STAGE_END_SYNC.items():
        if src in p:
            db.set_setting(dst, str(p.get(src) or ""))
    return ok(db.all_settings())


# ---------------- 统计 / 提交管理 ----------------
@bp.get("/api/admin/stats")
def stats():
    guard = _admin_guard()
    if guard:
        return guard
    return ok({
        "users": db.count_users(),
        "total": count_submissions(),
        "submitted": count_submissions("submitted"),
        "prelim_passed": count_submissions("prelim_passed"),
        "prelim_failed": count_submissions("prelim_failed"),
        "disqualified": count_submissions("disqualified"),
        "original": count_submissions() and _count_type("original"),
        "adapt": _count_type("adapt"),
        "votes": _total_votes(),
        "stage": db.get_setting("stage"),
    })


def _count_type(wt: str) -> int:
    with db.get_conn() as c:
        return int(c.execute("SELECT COUNT(*) AS c FROM submissions WHERE work_type=?", (wt,)).fetchone()["c"])


def _total_votes() -> int:
    with db.get_conn() as c:
        return int(c.execute("SELECT COUNT(*) AS c FROM votes").fetchone()["c"])


@bp.get("/api/admin/submissions")
def admin_submissions():
    guard = _admin_guard()
    if guard:
        return guard
    status = request.args.get("status") or None
    rows = list_submissions(status)
    out = []
    for s in rows:
        d = serialize_submission(s, with_ai=True)
        d["votes"] = vote_count(s["id"])
        out.append(d)
    return ok(out)


@bp.post("/api/admin/submissions/<int:sub_id>")
def admin_edit_submission(sub_id: int):
    """管理员编辑作品基础信息（不包含状态/得分/奖项）。"""
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    p = request.get_json(silent=True) or {}
    allowed = {"title", "download_link", "intro", "qq", "version", "finish_date", "tool", "adapt_from"}
    fields = {k: (p[k] if p[k] is not None else None) for k in allowed if k in p}
    if "tool" in fields:
        fields["tool"] = fields["tool"] if fields["tool"] in ("PowerPoint", "Keynote", "WPS") else "PowerPoint"
    if "has_vba" in p:
        fields["has_vba"] = 1 if str(p["has_vba"]).lower() in ("1", "true", "yes", "on") else 0
    if fields:
        update_submission(sub_id, **fields)
    return ok(True)


@bp.post("/api/admin/submissions/<int:sub_id>/delete")
def admin_delete_submission(sub_id: int):
    """删除作品：连同全部评分、评审分配与投票记录一并清除。"""
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    delete_scores(sub_id, "prelim", "review", "final")
    remove_assignments(sub_id=sub_id)
    with db.get_conn() as c:
        c.execute("DELETE FROM votes WHERE submission_id=?", (sub_id,))
        c.execute("DELETE FROM submissions WHERE id=?", (sub_id,))
    ws_hub.push_live()
    return ok(True)


@bp.post("/api/admin/submissions/<int:sub_id>/award")
def set_award(sub_id: int):
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    award = (request.get_json(silent=True) or {}).get("award") or None
    update_submission(sub_id, award=award)
    return ok(True)


@bp.post("/api/admin/submissions/<int:sub_id>/comment")
def set_comment(sub_id: int):
    """管理员为获奖作品录入评委意见（展示在公示页）。"""
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    c = (request.get_json(silent=True) or {}).get("judge_comment") or None
    update_submission(sub_id, judge_comment=c)
    return ok(True)


# ---------------- 奖项核算（终审后 / 公示阶段） ----------------
@bp.post("/api/admin/compute-awards")
def compute_awards():
    guard = _admin_guard()
    if guard:
        return guard
    eligible = [s for s in list_submissions("prelim_passed") if s.get("final_total") is not None]
    if not eligible:
        return err("暂无完成终审评分的作品")
    eligible.sort(key=lambda s: s["final_total"], reverse=True)
    n = len(eligible)

    # 清空旧奖项
    with db.get_conn() as c:
        c.execute("UPDATE submissions SET award=NULL")

    # 综合奖项：按通过初审总数向上取整，各至少 1 名，累计不超过 n
    quotas = []
    used = 0
    for a in scoring.AWARD_RATIOS:
        q = max(1, math.ceil(n * a["ratio"]))
        quotas.append(min(q, max(0, n - used)))
        used += quotas[-1]
    idx = 0
    for a, q in zip(scoring.AWARD_RATIOS, quotas):
        for _ in range(q):
            if idx >= n:
                break
            update_submission(eligible[idx]["id"], award=a["name"])
            idx += 1

    # 人气之星：投票最高（得票相同结合最终评分）
    voted = sorted(eligible, key=lambda s: (vote_count(s["id"]), s["final_total"]), reverse=True)
    if voted and vote_count(voted[0]["id"]) > 0:
        cur = voted[0].get("award")
        update_submission(voted[0]["id"], award=(f"{cur}、人气之星" if cur else "人气之星"))

    # 黑马突围：新成员（首次参赛）中最终评分最高
    newcomer = None
    for s in eligible:
        u = db.get_user(s["user_id"])
        if u and u.get("is_newcomer"):
            newcomer = s
            break
    if newcomer:
        cur = newcomer.get("award")
        update_submission(newcomer["id"], award=(cur + "、黑马突围" if cur else "黑马突围"))

    rows = list_submissions("prelim_passed")
    return ok([serialize_submission(s) for s in rows])


# ---------------- 审核结果管理 ----------------
_RESULT_STAGE_LABELS = {"prelim": "初审", "review": "复审", "final": "终审"}


@bp.get("/api/admin/review-results")
def review_results():
    """全部作品的三阶段评分明细（审核结果管理页）。"""
    guard = _admin_guard()
    if guard:
        return guard
    items = []
    for s in list_submissions():
        by_stage = {"prelim": [], "review": [], "final": []}
        for sc in list_scores(s["id"]):
            if sc["stage"] in by_stage:
                by_stage[sc["stage"]].append({
                    "reviewer_id": sc["reviewer_id"],
                    "reviewer_name": sc["reviewer_name"],
                    "dims": json.loads(sc["dims"]) if sc["dims"] else {},
                    "total": sc["total"],
                    "verdict": sc["verdict"],
                    "comment": sc["comment"] or "",
                    "updated_at": sc["updated_at"],
                })
        author = db.get_user(s["user_id"])
        assignments = {"prelim": [], "review": [], "final": []}
        for a in list_assignments(sub_id=s["id"]):
            if a["stage"] in assignments:
                assignments[a["stage"]].append({
                    "reviewer_id": a["reviewer_id"],
                    "reviewer_name": a["display_name"] or a["username"],
                })
        items.append({
            "id": s["id"], "title": s["title"], "status": s["status"],
            "work_type": s["work_type"],
            "author": (author["display_name"] or author["username"]) if author else f"#{s['user_id']}",
            "prelim_total": s["prelim_total"], "review_total": s["review_total"],
            "final_total": s["final_total"], "vba_bonus": s["vba_bonus"],
            "scores": by_stage,
            "assignments": assignments,
        })
    return ok(items)


@bp.post("/api/admin/review-results/<int:sub_id>/rollback")
def review_result_rollback(sub_id: int):
    """把作品退回指定评审环节：清空该环节及之后环节的评分，重置状态，重新评审。"""
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    stage = (request.get_json(silent=True) or {}).get("stage")
    if stage not in ("prelim", "review", "final"):
        return err("无效的评审环节")
    if stage == "prelim":
        delete_scores(sub_id, "prelim", "review", "final")
        update_submission(sub_id, status="submitted", prelim_total=None,
                          review_total=None, final_total=None, vba_bonus=0)
    elif stage == "review":
        delete_scores(sub_id, "review", "final")
        update_submission(sub_id, status="prelim_passed",
                          review_total=None, final_total=None, vba_bonus=0)
    else:  # final
        delete_scores(sub_id, "final")
        update_submission(sub_id, final_total=None, vba_bonus=0)
    ws_hub.push_live()
    try:
        mailer.notify_user(
            s["user_id"],
            f"作品《{s['title']}》已退回{_RESULT_STAGE_LABELS[stage]}环节",
            f"管理员已将你的作品退回{_RESULT_STAGE_LABELS[stage]}环节重新评审，"
            f"该环节及之后环节的评分已清空，评委将重新审核。",
            "/account/me",
        )
    except Exception:  # noqa: BLE001
        pass
    return ok({"stage": stage})


@bp.post("/api/admin/review-results/<int:sub_id>/score")
def review_result_score(sub_id: int):
    """管理员直接修改任一环节某位评委的评分与评语（沿用评审端同一套计分规则）。"""
    guard = _admin_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    p = request.get_json(silent=True) or {}
    stage = p.get("stage")
    reviewer_id = int(p.get("reviewer_id") or 0)
    dims = p.get("dims") or {}
    comment = (p.get("comment") or "").strip()
    if stage not in ("prelim", "review", "final"):
        return err("无效的评审环节")
    if not db.get_user(reviewer_id):
        return err("评委不存在")

    if stage == "prelim":
        total, clean = 0.0, {}
        for d in scoring.PRELIM_DIMS:
            v = dims.get(d["key"])
            if v is None:
                return err(f"请为「{d['name']}」打分")
            v = max(0, min(d["max"], float(v)))
            clean[d["key"]] = v
            total += v
        verdict = "fail" if total <= scoring.PRELIM_PASS_LINE else "pass"
        upsert_score(submission_id=sub_id, reviewer_id=reviewer_id, stage="prelim",
                     dims=clean, total=round(total, 1), verdict=verdict, comment=comment)
        update_submission(sub_id, prelim_total=round(total, 1))
    elif stage == "review":
        total, clean = 0.0, {}
        for d in scoring.category_dims(s["work_type"]):
            v = dims.get(d["key"])
            if v is None:
                return err(f"请为「{d['name']}」打分")
            v = max(0, min(d["max"], float(v)))
            clean[d["key"]] = v
            total += v
        upsert_score(submission_id=sub_id, reviewer_id=reviewer_id, stage="review",
                     dims=clean, total=round(total, 1), verdict=None, comment=comment)
        review_avg, _n = avg_scores(sub_id, "review")
        update_submission(sub_id, review_total=round(review_avg, 1))
    else:  # final：仅 VBA 附加分，重算最终总分
        vba = max(0, min(scoring.VBA_MAX, float(dims.get("vba") or 0)))
        upsert_score(submission_id=sub_id, reviewer_id=reviewer_id, stage="final",
                     dims={"vba": vba}, total=vba, verdict=None, comment=comment)
        prelim_avg, _np = avg_scores(sub_id, "prelim")
        review_avg, review_n = avg_scores(sub_id, "review")
        if review_n > 0:
            final_total = round(min(100.0, prelim_avg + review_avg + vba), 1)
            update_submission(sub_id, final_total=final_total, vba_bonus=vba)
        else:
            update_submission(sub_id, vba_bonus=vba)
    ws_hub.push_live()
    return ok({"done": True})


# ---------------- 通知 / SMTP ----------------
@bp.post("/api/admin/notify")
def admin_notify():
    """发送站内通知：带 user_id 发单人，否则广播给所有用户（邮件后台逐发）。"""
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    title = (p.get("title") or "").strip()
    body = (p.get("body") or "").strip()
    link = (p.get("link") or "").strip()
    if not title:
        return err("请填写通知标题")
    uid = p.get("user_id")
    if uid:
        try:
            uid = int(uid)
        except (TypeError, ValueError):
            return err("无效的 user_id")
        if not db.get_user(uid):
            return err("用户不存在", 404)
        mailer.notify_user(uid, title, body, link)
        return ok({"sent": 1})
    users = db.list_users()
    for u in users:
        mailer.notify_user(u["id"], title, body, link, background=True)
    return ok({"sent": len(users)})


@bp.post("/api/admin/smtp-test")
def smtp_test():
    """同步发一封测试邮件；失败时把异常信息返回给管理员。"""
    guard = _admin_guard()
    if guard:
        return guard
    to = ((request.get_json(silent=True) or {}).get("to") or "").strip()
    if not to:
        return err("请填写收件邮箱")
    if not mailer.is_configured():
        return err("SMTP 未启用或未配置完整（启用开关 / 服务器 / 发件人地址）")
    site = db.get_setting("site_name", "IPOA 赛事系统")
    try:
        mailer.send_mail_strict(
            to, f"【{site}】SMTP 测试邮件",
            mailer.render_notify_html("SMTP 测试邮件", "这是一封测试邮件，收到即说明 SMTP 配置正确。"),
        )
    except Exception as e:  # noqa: BLE001
        return err(f"发送失败：{e}", 500)
    return ok(True)


# ---------------- 群发邮件（可视化编辑器 HTML） ----------------
@bp.post("/api/admin/broadcast")
def broadcast_mail():
    """群发可视化邮件：站内通知即时落库，邮件后台异步发送并返回 job_id。"""
    guard = _admin_guard()
    if guard:
        return guard
    p = request.get_json(silent=True) or {}
    subject = (p.get("subject") or "").strip()
    body = (p.get("body") or "").strip()
    audience = (p.get("audience") or "all").strip()
    user_ids = p.get("user_ids") or []
    if not subject:
        return err("请填写邮件主题")
    if not body:
        return err("请编辑邮件正文")
    if audience not in ("all", "specific"):
        return err("收件人范围无效")
    if audience == "specific" and not user_ids:
        return err("请至少选择一位收件人")
    if not mailer.is_configured():
        return err("SMTP 未启用或未配置完整，请先在「赛程设置」中配置", 503)

    # 候选收件人：未封禁且已绑定邮箱
    candidates = [u for u in db.list_users() if (u.get("email") or "").strip() and not u.get("is_banned")]
    if audience == "specific":
        wanted = {int(i) for i in user_ids if str(i).isdigit()}
        candidates = [u for u in candidates if u["id"] in wanted]
    if not candidates:
        return err("没有符合条件的收件人（需要已绑定邮箱且未被封禁）")

    # 站内通知即时下发（去标签纯文本摘要，站内信不渲染 HTML）
    notify_body = mailer.html_to_text(body)
    if len(notify_body) > 500:
        notify_body = notify_body[:500] + "…"
    for u in candidates:
        try:
            db.create_notification(u["id"], subject, notify_body, "")
            ws_hub.push(u["id"], {"type": "notify", "title": subject, "link": ""})
        except Exception:  # noqa: BLE001
            pass

    emails = [u["email"].strip() for u in candidates]
    job_id = mail_queue.start_broadcast(
        emails, subject, body, base_url=request.host_url.rstrip("/"),
    )
    return ok({"job_id": job_id, "total": len(emails), "candidates": len(candidates)})


@bp.get("/api/admin/broadcast/progress")
def broadcast_progress():
    """轮询群发进度：?job_id=xxx。"""
    guard = _admin_guard()
    if guard:
        return guard
    job_id = (request.args.get("job_id") or "").strip()
    if not job_id:
        return err("缺少 job_id")
    progress = mail_queue.get_progress(job_id)
    if progress is None:
        return err("任务不存在或已过期", 404)
    return ok(progress)
