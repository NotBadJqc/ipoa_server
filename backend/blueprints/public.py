"""公开接口：站点信息、作品画廊、人气投票、公示结果。"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

import db
import scoring
from services import waclos, ws_hub
from blueprints.auth import current_user, require_login
from submissions_store import (
    cast_vote, get_submission, list_public_submissions, my_vote_sub_ids,
    serialize_submission, update_submission, user_votes_left, vote_count,
)

bp = Blueprint("public", __name__)


@bp.get("/api/public/meta")
def meta():
    settings = db.all_settings()
    logo = settings.get("site_logo", "") or ""
    favicon = settings.get("site_favicon", "") or ""
    return jsonify({"ok": True, "data": {
        "site_name": settings.get("site_name", "IPOA 赛事系统"),
        "site_desc": settings.get("site_desc", ""),
        "logo": logo,
        "favicon": favicon,
        "has_logo": bool(logo),
        "oauth_icon": settings.get("oauth_icon", "") or "",
        "stage": settings.get("stage", "submission"),
        "stage_labels": {
            "submission": "报名及作品提交", "preliminary": "作品初审",
            "vote": "复审及人气投票", "final": "终审", "publicize": "结果公示", "ended": "已结束",
        },
        "submission_deadline": settings.get("submission_deadline", ""),
        "prelim_deadline": settings.get("prelim_deadline", ""),
        "vote_deadline": settings.get("vote_deadline", ""),
        "stage_windows": {
            k: {
                "start": settings.get(f"stage_{k}_start", "") or "",
                "end": settings.get(f"stage_{k}_end", "") or "",
            }
            for k in ("submission", "preliminary", "vote", "final", "publicize")
        },
        "announcement": settings.get("announcement", ""),
        "rules_content": settings.get("rules_content", "") or "",
        "theme_colors": settings.get("theme_colors", "") or "",
        "total_submissions": _count_prelim_passed(),
        "waclos": waclos.public_info(),
    }})


def _count_prelim_passed() -> int:
    from submissions_store import count_submissions

    return count_submissions("prelim_passed")


@bp.get("/api/public/works")
def gallery():
    """初审通过的作品展示（人气之星投票在此范围内）。"""
    rows = list_public_submissions()
    u = current_user()
    voted = my_vote_sub_ids(u["id"]) if u else []
    out = []
    for s in rows:
        data = serialize_submission(s, public=True)
        data["votes"] = vote_count(s["id"])
        data["voted"] = s["id"] in voted
        data["final_total"] = s.get("final_total")
        data["award"] = s.get("award")
        out.append(data)
    return jsonify({"ok": True, "data": out})


@bp.post("/api/public/works/<int:sub_id>/vote")
def vote(sub_id: int):
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    if db.get_setting("stage") != "vote":
        return jsonify({"ok": False, "error": "当前不在投票阶段"}), 403
    s = get_submission(sub_id)
    if not s or s["status"] != "prelim_passed":
        return jsonify({"ok": False, "error": "作品不在投票范围内"}), 404
    okv, msg = cast_vote(sub_id, u["id"])
    if not okv:
        return jsonify({"ok": False, "error": msg}), 400
    ws_hub.push_live()
    return jsonify({"ok": True, "data": {"votes": vote_count(sub_id), "left": user_votes_left(u["id"])}})


@bp.get("/api/public/results")
def results():
    """公示阶段：获奖名单（按奖项分组）。"""
    rows = list_public_submissions()
    out = []
    for s in rows:
        data = serialize_submission(s, public=True)
        data["votes"] = vote_count(s["id"])
        out.append(data)
    out.sort(key=lambda x: (x.get("final_total") or 0), reverse=True)
    return jsonify({"ok": True, "data": out})


@bp.get("/api/public/scoring-standard")
def scoring_standard():
    """评分标准结构（前端评审/展示用）。"""
    return jsonify({"ok": True, "data": {
        "prelim_dims": scoring.PRELIM_DIMS,
        "original_dims": scoring.ORIGINAL_DIMS,
        "adapt_dims": scoring.ADAPT_DIMS,
        "vba_max": scoring.VBA_MAX,
        "prelim_pass_line": scoring.PRELIM_PASS_LINE,
    }})
