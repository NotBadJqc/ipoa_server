"""提交 / 评分 / 投票 DAL。"""
from __future__ import annotations

import json
from datetime import date

from db import get_conn


# ---------------- submissions ----------------
def create_submission(*, user_id: int, **fields) -> int:
    cols = ["user_id"]
    vals: list = [user_id]
    allowed = {
        "title", "work_type", "adapt_from", "version", "finish_date", "tool",
        "has_vba",
        "download_link", "file_path", "file_name", "file_size", "screenshots",
        "intro", "qq", "source", "warfr_work_id", "agree", "status", "submitted_at",
    }
    for k, v in fields.items():
        if k in allowed and v is not None:
            cols.append(k)
            vals.append(v)
    with get_conn() as c:
        cur = c.execute(
            f"INSERT INTO submissions({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
            tuple(vals),
        )
        return cur.lastrowid


def update_submission(sub_id: int, **fields) -> None:
    allowed = {
        "title", "work_type", "adapt_from", "version", "finish_date", "tool",
        "has_vba",
        "download_link", "file_path", "file_name", "file_size", "screenshots",
        "intro", "qq", "agree", "status", "ai_status", "ai_score", "ai_comment",
        "ai_detail", "ai_error", "ai_scored_at", "prelim_total", "final_total",
        "review_total",
        "vba_bonus", "award", "judge_comment", "submitted_at",
    }
    sets, vals = [], []
    for k, v in fields.items():
        if k in allowed:
            sets.append(f"{k}=?")
            vals.append(v)
    if not sets:
        return
    sets.append("updated_at=CURRENT_TIMESTAMP")
    vals.append(sub_id)
    with get_conn() as c:
        c.execute(f"UPDATE submissions SET {','.join(sets)} WHERE id=?", tuple(vals))


def get_submission(sub_id: int) -> dict | None:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return conn.execute("SELECT * FROM submissions WHERE id=?", (sub_id,)).fetchone()


def get_submission_by_user(uid: int) -> dict | None:
    """每人（每队）仅可提交 1 件作品（章程二（二）3）。"""
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return conn.execute(
        "SELECT * FROM submissions WHERE user_id=? ORDER BY id DESC LIMIT 1", (uid,)
    ).fetchone()


def list_submissions(status: str | None = None) -> list[dict]:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    if status:
        return list(conn.execute(
            "SELECT s.*, u.username, u.display_name, u.avatar AS user_avatar "
            "FROM submissions s JOIN ipoa_users u ON u.id=s.user_id "
            "WHERE s.status=? ORDER BY s.id DESC", (status,)))
    return list(conn.execute(
        "SELECT s.*, u.username, u.display_name, u.avatar AS user_avatar "
        "FROM submissions s JOIN ipoa_users u ON u.id=s.user_id ORDER BY s.id DESC"))


def list_public_submissions() -> list[dict]:
    """公示/展示：通过初审的作品。"""
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return list(conn.execute(
        "SELECT s.*, u.username, u.display_name, u.avatar AS user_avatar "
        "FROM submissions s JOIN ipoa_users u ON u.id=s.user_id "
        "WHERE s.status IN ('prelim_passed','disqualified') AND s.status='prelim_passed' "
        "ORDER BY s.final_total DESC, s.id DESC"))


def count_submissions(status: str | None = None) -> int:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    if status:
        row = conn.execute("SELECT COUNT(*) AS c FROM submissions WHERE status=?", (status,)).fetchone()
    else:
        row = conn.execute("SELECT COUNT(*) AS c FROM submissions").fetchone()
    return int(row["c"])


# ---------------- scores ----------------
def upsert_score(*, submission_id: int, reviewer_id: int, stage: str,
                 dims: dict, total: float, verdict: str | None, comment: str) -> None:
    with get_conn() as c:
        c.execute(
            "INSERT INTO scores(submission_id, reviewer_id, stage, dims, total, verdict, comment) "
            "VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(submission_id, reviewer_id, stage) DO UPDATE SET "
            "dims=excluded.dims, total=excluded.total, verdict=excluded.verdict, "
            "comment=excluded.comment, updated_at=CURRENT_TIMESTAMP",
            (submission_id, reviewer_id, stage, json.dumps(dims, ensure_ascii=False),
             total, verdict, comment),
        )


def get_score(sub_id: int, reviewer_id: int, stage: str) -> dict | None:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return conn.execute(
        "SELECT * FROM scores WHERE submission_id=? AND reviewer_id=? AND stage=?",
        (sub_id, reviewer_id, stage),
    ).fetchone()


def list_scores(sub_id: int, stage: str | None = None) -> list[dict]:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    if stage:
        return list(conn.execute(
            "SELECT sc.*, u.display_name AS reviewer_name FROM scores sc "
            "JOIN ipoa_users u ON u.id=sc.reviewer_id "
            "WHERE sc.submission_id=? AND sc.stage=? ORDER BY sc.id",
            (sub_id, stage)))
    return list(conn.execute(
        "SELECT sc.*, u.display_name AS reviewer_name FROM scores sc "
        "JOIN ipoa_users u ON u.id=sc.reviewer_id "
        "WHERE sc.submission_id=? ORDER BY sc.id", (sub_id,)))


def avg_scores(sub_id: int, stage: str) -> tuple[float, int]:
    """该阶段所有评委的平均分与已评人数。"""
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    row = conn.execute(
        "SELECT AVG(total) AS avg_t, COUNT(*) AS n FROM scores "
        "WHERE submission_id=? AND stage=?", (sub_id, stage),
    ).fetchone()
    return (float(row["avg_t"] or 0), int(row["n"]))


def delete_scores(sub_id: int, *stages: str) -> int:
    """管理端退回环节用：删除该作品指定阶段的全部评分。"""
    if not stages:
        return 0
    marks = ",".join("?" * len(stages))
    with get_conn() as c:
        cur = c.execute(
            f"DELETE FROM scores WHERE submission_id=? AND stage IN ({marks})",
            (sub_id, *stages),
        )
        return cur.rowcount


# ---------------- review assignments ----------------
def add_assignment(sub_id: int, reviewer_id: int, stage: str) -> bool:
    """新增分配；已存在返回 False。"""
    with get_conn() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO review_assignments(submission_id, reviewer_id, stage) VALUES(?,?,?)",
            (sub_id, reviewer_id, stage),
        )
        return cur.rowcount > 0


def remove_assignments(*, stage: str | None = None, sub_id: int | None = None) -> int:
    where, vals = [], []
    if stage:
        where.append("stage=?"); vals.append(stage)
    if sub_id:
        where.append("submission_id=?"); vals.append(sub_id)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    with get_conn() as c:
        cur = c.execute(f"DELETE FROM review_assignments{clause}", tuple(vals))
        return cur.rowcount


def list_assignments(*, stage: str | None = None, sub_id: int | None = None,
                     reviewer_id: int | None = None) -> list[dict]:
    from db import _get_conn  # noqa: PLC0415

    where, vals = [], []
    if stage:
        where.append("ra.stage=?"); vals.append(stage)
    if sub_id:
        where.append("ra.submission_id=?"); vals.append(sub_id)
    if reviewer_id:
        where.append("ra.reviewer_id=?"); vals.append(reviewer_id)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    conn = _get_conn()
    return list(conn.execute(
        "SELECT ra.*, u.username, u.display_name "
        "FROM review_assignments ra JOIN ipoa_users u ON u.id=ra.reviewer_id"
        + clause + " ORDER BY ra.submission_id, ra.id", tuple(vals)))


def assignment_exists(sub_id: int, reviewer_id: int, stage: str) -> bool:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return bool(conn.execute(
        "SELECT 1 FROM review_assignments WHERE submission_id=? AND reviewer_id=? AND stage=?",
        (sub_id, reviewer_id, stage),
    ).fetchone())


def assigned_sub_ids(reviewer_id: int, stage: str) -> list[int]:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return [r["submission_id"] for r in conn.execute(
        "SELECT submission_id FROM review_assignments WHERE reviewer_id=? AND stage=?",
        (reviewer_id, stage))]


def work_other_stage_reviewer_ids(sub_id: int, stage: str) -> set[int]:
    """该作品在其他阶段的评委（已评分或已分配）——用于同作品三阶段不同评委回避。"""
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    ids = set()
    for r in conn.execute(
        "SELECT reviewer_id FROM review_assignments WHERE submission_id=? AND stage!=?",
        (sub_id, stage),
    ):
        ids.add(r["reviewer_id"])
    for r in conn.execute(
        "SELECT reviewer_id FROM scores WHERE submission_id=? AND stage!=?",
        (sub_id, stage),
    ):
        ids.add(r["reviewer_id"])
    return ids


def reviewer_stage_load(stage: str) -> dict[int, int]:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return {r["reviewer_id"]: int(r["c"]) for r in conn.execute(
        "SELECT reviewer_id, COUNT(*) AS c FROM review_assignments WHERE stage=? GROUP BY reviewer_id",
        (stage,))}


# ---------------- votes ----------------
def cast_vote(sub_id: int, uid: int) -> tuple[bool, str]:
    """人气之星投票：每人每日限 1 票，共最多 3 票，同一作品不可重复投。"""
    today = date.today().isoformat()
    with get_conn() as c:
        row = c.execute(
            "SELECT 1 FROM votes WHERE submission_id=? AND user_id=?", (sub_id, uid)
        ).fetchone()
        if row:
            return False, "你已经为该作品投过票"
        daily = c.execute(
            "SELECT COUNT(*) AS c FROM votes WHERE user_id=? AND vote_date=?",
            (uid, today),
        ).fetchone()["c"]
        if daily >= 1:
            return False, "每人每日限投 1 票，明天再来吧"
        total = c.execute(
            "SELECT COUNT(*) AS c FROM votes WHERE user_id=?", (uid,)
        ).fetchone()["c"]
        if total >= 3:
            return False, "你的 3 票已用完"
        c.execute(
            "INSERT INTO votes(submission_id, user_id, vote_date) VALUES(?,?,?)",
            (sub_id, uid, today),
        )
    return True, "投票成功"


def vote_count(sub_id: int) -> int:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return int(conn.execute(
        "SELECT COUNT(*) AS c FROM votes WHERE submission_id=?", (sub_id,)
    ).fetchone()["c"])


def user_votes_left(uid: int) -> int:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    used = int(conn.execute("SELECT COUNT(*) AS c FROM votes WHERE user_id=?", (uid,)).fetchone()["c"])
    return max(0, 3 - used)


def my_vote_sub_ids(uid: int) -> list[int]:
    from db import _get_conn  # noqa: PLC0415

    conn = _get_conn()
    return [r["submission_id"] for r in conn.execute(
        "SELECT submission_id FROM votes WHERE user_id=?", (uid,))]


# ---------------- 序列化 ----------------
def _screenshots(raw) -> list[str]:
    try:
        data = json.loads(raw or "[]")
        return data if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def serialize_submission(s: dict, *, public: bool = False, with_ai: bool = False) -> dict:
    data = {
        "id": s["id"],
        "user_id": s["user_id"],
        "title": s["title"],
        "work_type": s["work_type"],
        "adapt_from": s.get("adapt_from"),
        "version": s["version"],
        "finish_date": str(s["finish_date"]) if s.get("finish_date") else None,
        "tool": s["tool"],
        "has_vba": bool(s.get("has_vba")),
        "download_link": s.get("download_link"),
        "file_name": s.get("file_name"),
        "file_size": s.get("file_size"),
        "screenshots": _screenshots(s.get("screenshots")),
        "intro": s["intro"],
        "qq": s.get("qq"),
        "source": s["source"],
        "status": s["status"],
        "created_at": str(s["created_at"]),
        "updated_at": str(s["updated_at"]),
        "submitted_at": str(s["submitted_at"]) if s.get("submitted_at") else None,
    }
    if s.get("username") is not None:
        data["author"] = s.get("display_name") or s.get("username")
        data["author_username"] = s.get("username")
        data["author_avatar"] = s.get("user_avatar")
    data["judge_comment"] = s.get("judge_comment")  # 公示页展示评委意见
    if not public:
        data["agree"] = bool(s.get("agree"))
        data["warfr_work_id"] = s.get("warfr_work_id")
        data["prelim_total"] = s.get("prelim_total")
        data["final_total"] = s.get("final_total")
        data["vba_bonus"] = s.get("vba_bonus")
        data["award"] = s.get("award")
    if with_ai:
        detail = None
        try:
            detail = json.loads(s.get("ai_detail") or "null")
        except (ValueError, TypeError):
            detail = None
        data["ai"] = {
            "status": s.get("ai_status"),
            "score": s.get("ai_score"),
            "comment": s.get("ai_comment"),
            "detail": detail,
            "error": s.get("ai_error"),
            "scored_at": str(s["ai_scored_at"]) if s.get("ai_scored_at") else None,
        }
    return data
