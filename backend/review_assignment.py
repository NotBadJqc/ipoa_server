"""评委自动分配：按评委阶段标记（初审/复审/终审）随机分配。

规则：
- 仅带有对应阶段标记、未封禁、角色为审核员及以上的账号进入候选评委池；
- 每件作品每个阶段至少分配 1 名评委，在候选中随机挑选，并在当前阶段做负载均衡（优先分给件数最少者）；
- 同一件作品的初审、复审、终审不能是同一评委（依据其他阶段已分配/已评分记录回避）；
- 重跑分配时保留已有分配，只补分未分配作品；reset=True 时清空该阶段重新随机。
"""
from __future__ import annotations

import random

import db
from services import mailer
from submissions_store import (
    add_assignment, avg_scores, get_submission, list_assignments,
    list_submissions, remove_assignments, reviewer_stage_load,
    work_other_stage_reviewer_ids,
)

STAGES = ("prelim", "review", "final")
STAGE_LABELS = {"prelim": "初审", "review": "复审", "final": "终审"}


def eligible_submissions(stage: str) -> list[dict]:
    """该阶段待审作品。"""
    if stage == "prelim":
        return list_submissions("submitted")
    passed = list_submissions("prelim_passed")
    if stage == "review":
        return passed
    # 终审：已通过初审且复审已出分（至少 1 条复审评分）
    return [s for s in passed if avg_scores(s["id"], "review")[1] > 0]


def stage_reviewers(stage: str) -> list[dict]:
    """带该阶段标记的候选评委。"""
    return [
        u for u in db.list_users()
        if stage in db.parse_review_stages(u.get("review_stages"))
        and not u["is_banned"]
        and db.ROLE_WEIGHT.get(u["role"], 0) >= db.ROLE_WEIGHT["reviewer"]
    ]


def work_assigned(sub_id: int, stage: str) -> bool:
    return bool(list_assignments(stage=stage, sub_id=sub_id))


def auto_assign(stage: str, *, reset: bool = False) -> dict:
    works = eligible_submissions(stage)
    reviewers = stage_reviewers(stage)
    if reset:
        remove_assignments(stage=stage)

    load = reviewer_stage_load(stage)
    for r in reviewers:
        load.setdefault(r["id"], 0)

    rng = random.SystemRandom()
    pool = list(works)
    rng.shuffle(pool)
    assigned, already, skipped = 0, 0, []
    for s in pool:
        if work_assigned(s["id"], stage):
            already += 1
            continue
        excluded = work_other_stage_reviewer_ids(s["id"], stage)
        eligible = [r for r in reviewers if r["id"] not in excluded]
        if not eligible:
            skipped.append({
                "id": s["id"], "title": s["title"],
                "reason": "评委不足或均已参与该作品其他阶段，无法回避",
            })
            continue
        least = min(load[r["id"]] for r in eligible)
        candidates = [r for r in eligible if load[r["id"]] == least]
        pick = rng.choice(candidates)
        add_assignment(s["id"], pick["id"], stage)
        load[pick["id"]] += 1
        assigned += 1
        # 通知被分配的评委（站内信，WebSocket 实时弹出）
        try:
            mailer.notify_user(
                pick["id"],
                f"新的{STAGE_LABELS[stage]}任务：《{s['title']}》",
                f"系统已将作品《{s['title']}》分配给你进行{STAGE_LABELS[stage]}，请前往审核中心处理。",
                f"/account/review?tab={stage}",
            )
        except Exception:  # noqa: BLE001
            pass

    return {
        "stage": stage,
        "assigned": assigned,
        "already": already,
        "skipped": skipped,
        "eligible_total": len(works),
        "reviewer_count": len(reviewers),
    }


def assign_manual(sub_id: int, stage: str, reviewer_id: int) -> tuple[bool, str]:
    """管理员手动指派：校验阶段标记与同作品三阶段回避，替换该阶段现有分配。"""
    if stage not in STAGES:
        return False, "无效的评审阶段"
    s = get_submission(sub_id)
    if not s:
        return False, "作品不存在"
    u = db.get_user(reviewer_id)
    if not u:
        return False, "评委不存在"
    if u["is_banned"]:
        return False, "该评委已被封禁"
    if db.ROLE_WEIGHT.get(u["role"], 0) < db.ROLE_WEIGHT["reviewer"]:
        return False, "该用户不是审核员"
    if stage not in db.parse_review_stages(u.get("review_stages")):
        return False, f"该评委未标记为{STAGE_LABELS[stage]}审核员"
    # 同一作品的初审/复审/终审互斥：不能已负责其它阶段
    if reviewer_id in work_other_stage_reviewer_ids(sub_id, stage):
        return False, "该评委已负责该作品的其它评审阶段，同一作品三阶段须回避"
    # 幂等：替换该作品该阶段的旧分配（旧评委已提交的评分按 reviewer 归属保留）
    remove_assignments(stage=stage, sub_id=sub_id)
    add_assignment(sub_id, reviewer_id, stage)
    try:
        mailer.notify_user(
            reviewer_id,
            f"新的{STAGE_LABELS[stage]}任务：《{s['title']}》",
            f"管理员已将作品《{s['title']}》分配给你进行{STAGE_LABELS[stage]}，请前往审核中心处理。",
            f"/account/review?tab={stage}",
        )
    except Exception:  # noqa: BLE001
        pass
    return True, ""


def stage_overview(stage: str) -> dict:
    """管理端：该阶段作品-评委分配与评分进度。"""
    conn = db._get_conn()
    works = eligible_submissions(stage)
    reviewers = stage_reviewers(stage)
    assigns = list_assignments(stage=stage)

    scored_rows = conn.execute(
        "SELECT submission_id, reviewer_id, total, verdict FROM scores WHERE stage=?",
        (stage,),
    ).fetchall()
    scored_map = {
        (r["submission_id"], r["reviewer_id"]):
            {"total": round(float(r["total"]), 1), "verdict": r["verdict"]}
        for r in scored_rows
    }

    items = []
    for w in works:
        rows = [a for a in assigns if a["submission_id"] == w["id"]]
        items.append({
            "submission_id": w["id"],
            "title": w["title"],
            "status": w["status"],
            "reviewers": [
                {
                    "id": a["reviewer_id"],
                    "name": a["display_name"] or a["username"],
                    **scored_map.get((w["id"], a["reviewer_id"]), {"total": None, "verdict": None}),
                }
                for a in rows
            ],
        })

    assigned_cnt = sum(1 for it in items if it["reviewers"])
    scored_cnt = 0
    total_score_slots = 0
    for it in items:
        for rv in it["reviewers"]:
            total_score_slots += 1
            if rv["total"] is not None:
                scored_cnt += 1

    return {
        "stage": stage,
        "label": STAGE_LABELS[stage],
        "eligible_total": len(works),
        "reviewers": [
            {"id": r["id"], "name": r["display_name"] or r["username"]} for r in reviewers
        ],
        "assigned_works": assigned_cnt,
        "total_slots": total_score_slots,
        "scored_slots": scored_cnt,
        "items": items,
    }


def overview() -> dict:
    return {stage: stage_overview(stage) for stage in STAGES}


def auto_assign_all(*, reset: bool = False) -> dict:
    """全流程全自动分配：依次对 初审 → 复审 → 终审 执行自动分配。
    每个阶段仅分配当前符合条件的作品（复审需初审已评分，终审需复审已评分）。"""
    results = {}
    for st in STAGES:
        results[st] = auto_assign(st, reset=reset)
    results["overview"] = overview()
    return results
