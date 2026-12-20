"""评审中心：初审（通用基础评分）/ 复审（分类特色评分）/ 终审（VBA 附加与总分核定）。

评委只能看到/评审管理员分配给自己的作品；同一件作品的三个阶段不会分配给同一评委。
"""
from __future__ import annotations

import json

from flask import Blueprint, jsonify, request

import db
import review_assignment
import scoring
from blueprints.auth import current_user, require_login
from services import mailer, ws_hub
from submissions_store import (
    assigned_sub_ids, assignment_exists, avg_scores, get_score, get_submission,
    serialize_submission, upsert_score, update_submission, vote_count,
)

bp = Blueprint("review", __name__)

STAGES = ("prelim", "review", "final")


def ok(data=None):
    return jsonify({"ok": True, "data": data})


def err(message: str, code: int = 400):
    return jsonify({"ok": False, "error": message}), code


def _reviewer_guard():
    resp = require_login()
    if resp:
        return resp
    u = current_user()
    if db.ROLE_WEIGHT.get(u["role"], 0) < db.ROLE_WEIGHT["reviewer"]:
        return err("仅审核员及以上可访问", 403)
    return None


def _is_manager(u: dict) -> bool:
    return db.ROLE_WEIGHT.get(u["role"], 0) >= db.ROLE_WEIGHT["admin"]


def _ai_block(s: dict) -> dict | None:
    """评审页顶部展示的 AI 建议方块：AI 建议 xxx分 评语：xxx。"""
    if s.get("ai_status") != "done":
        return {
            "status": s.get("ai_status"),
            "score": None, "comment": None, "detail": None,
            "error": s.get("ai_error"),
        }
    try:
        detail = json.loads(s.get("ai_detail") or "null")
    except (ValueError, TypeError):
        detail = None
    return {
        "status": "done",
        "score": s.get("ai_score"),
        "comment": s.get("ai_comment"),
        "detail": detail,
        "error": None,
    }


@bp.get("/api/review/queue")
def queue():
    guard = _reviewer_guard()
    if guard:
        return guard
    stage = request.args.get("stage", "prelim")
    if stage not in STAGES:
        return err("无效的评审阶段")
    u = current_user()
    sub_ids = assigned_sub_ids(u["id"], stage)
    out = []
    for sid in sub_ids:
        s = get_submission(sid)
        if not s:
            continue
        data = serialize_submission(s)
        avg, n = avg_scores(sid, stage)
        my = get_score(sid, u["id"], stage)
        data["avg"] = round(avg, 1)
        data["reviewers"] = n
        data["my_scored"] = bool(my)
        data["my_total"] = round(float(my["total"]), 1) if my else None
        data["votes"] = vote_count(sid)
        data["ai"] = _ai_block(s)
        out.append(data)
    out.sort(key=lambda d: (d["my_scored"], d["id"]))  # 未评在前
    return ok(out)


@bp.get("/api/review/submissions/<int:sub_id>")
def detail(sub_id: int):
    guard = _reviewer_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    u = current_user()
    assigned_stages = [st for st in STAGES if assignment_exists(sub_id, u["id"], st)]
    if not assigned_stages and not _is_manager(u):
        return err("该作品未分配给你审核", 403)

    data = serialize_submission(s, with_ai=False)
    data["ai"] = _ai_block(s)
    data["file_path"] = s.get("file_path")
    data["assigned_stages"] = assigned_stages

    my_scores = {}
    for st in STAGES:
        row = get_score(sub_id, u["id"], st)
        my_scores[st] = {
            "dims": json.loads(row["dims"]) if row else None,
            "total": round(float(row["total"]), 1) if row else None,
            "verdict": row["verdict"] if row else None,
            "comment": row["comment"] if row else "",
        }
    data["my_scores"] = my_scores
    data["prelim_avg"], data["prelim_n"] = avg_scores(sub_id, "prelim")
    data["review_avg"], data["review_n"] = avg_scores(sub_id, "review")
    data["final_avg"], data["final_n"] = avg_scores(sub_id, "final")
    data["prelim_total"] = s.get("prelim_total")
    data["review_total"] = s.get("review_total")
    data["final_total"] = s.get("final_total")
    data["votes"] = vote_count(sub_id)
    return ok(data)


@bp.post("/api/review/submissions/<int:sub_id>/score")
def score(sub_id: int):
    guard = _reviewer_guard()
    if guard:
        return guard
    u = current_user()
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)

    p = request.get_json(silent=True) or {}
    stage = p.get("stage")
    dims = p.get("dims") or {}
    comment = (p.get("comment") or "").strip()
    if stage not in STAGES:
        return err("无效的评审阶段")
    if not assignment_exists(sub_id, u["id"], stage) and not _is_manager(u):
        return err("该作品未分配给你审核", 403)

    if stage == "prelim":
        # 允许在状态推进后修改初审分与评语（取消资格除外）
        if s["status"] == "disqualified":
            return err("作品已被取消资格，不能再评分")
        total, clean = 0.0, {}
        for d in scoring.PRELIM_DIMS:
            v = dims.get(d["key"])
            if v is None:
                return err(f"请为「{d['name']}」打分")
            v = max(0, min(d["max"], float(v)))
            clean[d["key"]] = v
            total += v
        verdict = "fail" if total <= scoring.PRELIM_PASS_LINE else "pass"
        upsert_score(submission_id=sub_id, reviewer_id=u["id"], stage="prelim",
                     dims=clean, total=round(total, 1), verdict=verdict, comment=comment)
        update_submission(sub_id, prelim_total=round(total, 1))
        return ok({"verdict": verdict, "total": round(total, 1)})

    if stage == "review":
        if s["status"] != "prelim_passed":
            return err("该作品未通过初审，不能复审")
        category = scoring.category_dims(s["work_type"])
        total, clean = 0.0, {}
        for d in category:
            v = dims.get(d["key"])
            if v is None:
                return err(f"请为「{d['name']}」打分")
            v = max(0, min(d["max"], float(v)))
            clean[d["key"]] = v
            total += v
        upsert_score(submission_id=sub_id, reviewer_id=u["id"], stage="review",
                     dims=clean, total=round(total, 1), verdict=None, comment=comment)
        review_avg, n = avg_scores(sub_id, "review")
        update_submission(sub_id, review_total=round(review_avg, 1))
        # 复审出分后作品自动进入终审队列（系统按「终审审核员」标记自动分配）
        try:
            review_assignment.auto_assign("final")
        except Exception:  # noqa: BLE001
            pass
        return ok({"total": round(total, 1), "avg": round(review_avg, 1), "reviewers": n})

    # 终审：VBA 附加分，核定最终总分
    if s["status"] != "prelim_passed":
        return err("该作品未通过初审")
    review_avg, review_n = avg_scores(sub_id, "review")
    if review_n == 0:
        return err("该作品尚未完成复审评分，不能终审")
    prelim_avg, _n = avg_scores(sub_id, "prelim")
    vba = max(0, min(scoring.VBA_MAX, float(dims.get("vba") or 0)))
    final_total = round(min(100.0, prelim_avg + review_avg + vba), 1)
    upsert_score(submission_id=sub_id, reviewer_id=u["id"], stage="final",
                 dims={"vba": vba}, total=vba, verdict=None, comment=comment)
    update_submission(sub_id, final_total=final_total, vba_bonus=vba)
    ws_hub.push_live()
    return ok({"vba": vba, "prelim_avg": round(prelim_avg, 1),
               "review_avg": round(review_avg, 1), "final_total": final_total})


@bp.post("/api/review/submissions/<int:sub_id>/status")
def set_status(sub_id: int):
    """审核员/管理员标记：取消资格（违规）或恢复。"""
    guard = _reviewer_guard()
    if guard:
        return guard
    s = get_submission(sub_id)
    if not s:
        return err("作品不存在", 404)
    u = current_user()
    if not _is_manager(u) and not any(
        assignment_exists(sub_id, u["id"], st) for st in STAGES
    ):
        return err("该作品未分配给你审核", 403)
    p = request.get_json(silent=True) or {}
    status = p.get("status")
    if status not in ("submitted", "prelim_passed", "prelim_failed", "disqualified"):
        return err("无效状态")
    # 标记初审结论前，须先提交本阶段评分
    if status in ("prelim_passed", "prelim_failed"):
        stage = p.get("stage") if p.get("stage") in STAGES else "prelim"
        if not get_score(sub_id, u["id"], stage):
            return err("请先提交评分再标记结果")
    if status == "prelim_passed" and (s.get("prelim_total") or 0) <= scoring.PRELIM_PASS_LINE:
        return err(f"通用基础评分未超过 {scoring.PRELIM_PASS_LINE} 分，不能通过初审")
    update_submission(sub_id, status=status)
    ws_hub.push_live()
    # 初审通过后作品自动进入复审队列（系统按「复审审核员」标记自动分配）
    if status == "prelim_passed":
        try:
            review_assignment.auto_assign("review")
        except Exception:  # noqa: BLE001
            pass
    # 状态变化时通知作者（站内信 + 邮件）
    if status != s["status"]:
        title = s["title"]
        if status == "prelim_passed":
            mailer.notify_user(s["user_id"], f"作品《{title}》已通过初审",
                               "恭喜！你的作品已通过初审，进入复审及人气投票阶段。",
                               "/account/me")
        elif status == "prelim_failed":
            mailer.notify_user(s["user_id"], f"作品《{title}》未通过初审",
                               "很遗憾，你的作品未通过初审，可登录查看评审意见。",
                               "/account/me")
        elif status == "disqualified":
            mailer.notify_user(s["user_id"], f"作品《{title}》已被取消资格",
                               "你的作品因违反赛事规则被取消资格，如有疑问请联系管理员。",
                               "/account/me")
    return ok(True)
