"""IPOA 数据层：SQLite 连接 + 建表 + 通用查询。"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager

from config import Config

_conn: sqlite3.Connection | None = None
_conn_lock = threading.Lock()
_write_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS ipoa_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  warfr_uid INTEGER UNIQUE,
  username TEXT NOT NULL,
  display_name TEXT NOT NULL DEFAULT '',
  avatar TEXT,
  email TEXT,
  qq TEXT,
  password_hash TEXT,
  role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','reviewer','admin','superadmin')),
  is_newcomer INTEGER NOT NULL DEFAULT 1,
  is_banned INTEGER NOT NULL DEFAULT 0,
  review_stages TEXT NOT NULL DEFAULT '[]',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  work_type TEXT NOT NULL CHECK (work_type IN ('original','adapt')),
  adapt_from TEXT,
  version TEXT NOT NULL DEFAULT 'v1.0',
  finish_date DATE,
  tool TEXT NOT NULL DEFAULT 'PowerPoint',
  has_vba INTEGER NOT NULL DEFAULT 0,
  download_link TEXT,
  file_path TEXT,
  file_name TEXT,
  file_size INTEGER,
  screenshots TEXT NOT NULL DEFAULT '[]',
  intro TEXT NOT NULL DEFAULT '',
  qq TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'ipoa',
  warfr_work_id INTEGER,
  agree INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'submitted'
    CHECK (status IN ('submitted','prelim_passed','prelim_failed','disqualified')),
  ai_status TEXT NOT NULL DEFAULT 'pending' CHECK (ai_status IN ('pending','running','done','failed')),
  ai_score REAL,
  ai_comment TEXT,
  ai_detail TEXT,
  ai_error TEXT,
  ai_scored_at DATETIME,
  prelim_total REAL,
  review_total REAL,
  final_total REAL,
  vba_bonus REAL NOT NULL DEFAULT 0,
  award TEXT,
  judge_comment TEXT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  submitted_at DATETIME,
  FOREIGN KEY (user_id) REFERENCES ipoa_users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sub_user ON submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_sub_status ON submissions(status);

CREATE TABLE IF NOT EXISTS scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submission_id INTEGER NOT NULL,
  reviewer_id INTEGER NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('prelim','review','final')),
  dims TEXT NOT NULL DEFAULT '{}',
  total REAL NOT NULL DEFAULT 0,
  verdict TEXT CHECK (verdict IN ('pass','fail')),
  comment TEXT NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (submission_id, reviewer_id, stage),
  FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE
);

-- 评委分配：每件作品在每个阶段（prelim 初审 / review 复审 / final 终审）单独指派评委
CREATE TABLE IF NOT EXISTS review_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submission_id INTEGER NOT NULL,
  reviewer_id INTEGER NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('prelim','review','final')),
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (submission_id, reviewer_id, stage),
  FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE,
  FOREIGN KEY (reviewer_id) REFERENCES ipoa_users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_ra_reviewer ON review_assignments(reviewer_id, stage);
CREATE INDEX IF NOT EXISTS idx_ra_sub ON review_assignments(submission_id, stage);

CREATE TABLE IF NOT EXISTS votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submission_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  vote_date DATE NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (submission_id, user_id),
  FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);

CREATE TABLE IF NOT EXISTS ipoa_notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  link TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES ipoa_users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_notif_user ON ipoa_notifications(user_id, read);
"""

DEFAULT_SETTINGS = {
    "stage": "submission",          # submission/preliminary/vote/final/publicize/ended
    "submission_deadline": "",      # ISO: 2026-08-09T23:59:59+08:00（由提交阶段结束时间同步）
    "prelim_deadline": "",          # 由初审阶段结束时间同步
    "vote_deadline": "",            # 由人气投票阶段结束时间同步
    # 各阶段起止窗口（赛程设置；结束时间同步到上方旧截止键，保持提交/投票校验兼容）
    "stage_submission_start": "", "stage_submission_end": "",
    "stage_preliminary_start": "", "stage_preliminary_end": "",
    "stage_vote_start": "", "stage_vote_end": "",
    "stage_final_start": "", "stage_final_end": "",
    "stage_publicize_start": "", "stage_publicize_end": "",
    "announcement": "",
    "ai_enabled": "1",
    "ai_standard": "",              # 覆盖内置评分标准（留空用内置）
    "site_name": "IPOA 赛事系统",
    "site_desc": "界面生态 PPT OS 创意设计大赛（Intereco PowerPoint OS Awards）",
    "site_logo": "",
    "site_favicon": "",
    "oauth_icon": "",               # 登录页第三方账号入口图标
    "smtp_enabled": "0",            # 1 启用 SMTP 邮件通知
    "smtp_host": "",
    "smtp_port": "465",             # 留空则按加密方式取默认（ssl=465，starttls/无=587）
    "smtp_security": "ssl",         # ssl / starttls / none（与 warfr 一致）
    "smtp_user": "",
    "smtp_pass": "",
    "smtp_from_addr": "",           # 发件人地址，留空则用 smtp_user
    "smtp_from_name": "",           # 发件人名称，留空则用站点名称
    "site_base_url": "",            # 站点基础 URL（邮件链接/logo 绝对地址），留空用环境变量或请求地址
    "warfr_base_url": "",           # WARFR 服务地址，留空用环境变量/默认 http://127.0.0.1:5001
    "warfr_client_id": "",          # WARFR OAuth Client ID，留空用环境变量
    "warfr_client_secret": "",      # WARFR OAuth Client Secret，留空用环境变量
}

# 旧库迁移：把 warfr_uid NOT NULL 的用户表重建为可空（支持本地账户 warfr_uid=NULL）
_REBUILD_USERS_SQL = """
CREATE TABLE ipoa_users_new (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  warfr_uid INTEGER UNIQUE,
  username TEXT NOT NULL,
  display_name TEXT NOT NULL DEFAULT '',
  avatar TEXT,
  email TEXT,
  qq TEXT,
  password_hash TEXT,
  role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','reviewer','admin','superadmin')),
  is_newcomer INTEGER NOT NULL DEFAULT 1,
  is_banned INTEGER NOT NULL DEFAULT 0,
  review_stages TEXT NOT NULL DEFAULT '[]',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO ipoa_users_new
  (id, warfr_uid, username, display_name, avatar, email, qq, role, is_newcomer, is_banned, created_at)
SELECT id, warfr_uid, username, display_name, avatar, email, qq, role, is_newcomer, is_banned, created_at
FROM ipoa_users;
DROP TABLE ipoa_users;
ALTER TABLE ipoa_users_new RENAME TO ipoa_users;
"""


def _migrate(conn: sqlite3.Connection) -> None:
    info = conn.execute("PRAGMA table_info(ipoa_users)").fetchall()
    cols = {r["name"]: r for r in info}
    # 旧版 warfr_uid 为 NOT NULL，需重建表以容纳本地账户
    if "warfr_uid" in cols and cols["warfr_uid"]["notnull"] == 1:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.executescript(_REBUILD_USERS_SQL)
        conn.execute("PRAGMA foreign_keys=ON")
        info = conn.execute("PRAGMA table_info(ipoa_users)").fetchall()
        cols = {r["name"]: r for r in info}
    if "password_hash" not in cols:
        conn.execute("ALTER TABLE ipoa_users ADD COLUMN password_hash TEXT")
    if "review_stages" not in cols:
        conn.execute("ALTER TABLE ipoa_users ADD COLUMN review_stages TEXT NOT NULL DEFAULT '[]'")
    # submissions：评委意见列（获奖作品公示展示）
    sinfo = conn.execute("PRAGMA table_info(submissions)").fetchall()
    scols = {r["name"] for r in sinfo}
    if "judge_comment" not in scols:
        conn.execute("ALTER TABLE submissions ADD COLUMN judge_comment TEXT")
    if "has_vba" not in scols:
        conn.execute("ALTER TABLE submissions ADD COLUMN has_vba INTEGER NOT NULL DEFAULT 0")
    if "review_total" not in scols:
        conn.execute("ALTER TABLE submissions ADD COLUMN review_total REAL")

    # scores：阶段从 prelim/final 扩展为 prelim/review/final（SQLite 无法改 CHECK，需重建表）
    score_sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='scores'"
    ).fetchone()
    if score_sql and "'review'" not in (score_sql["sql"] or ""):
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.executescript("""
CREATE TABLE scores_new (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submission_id INTEGER NOT NULL,
  reviewer_id INTEGER NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('prelim','review','final')),
  dims TEXT NOT NULL DEFAULT '{}',
  total REAL NOT NULL DEFAULT 0,
  verdict TEXT CHECK (verdict IN ('pass','fail')),
  comment TEXT NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (submission_id, reviewer_id, stage),
  FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE
);
INSERT INTO scores_new
  (id, submission_id, reviewer_id, stage, dims, total, verdict, comment, created_at, updated_at)
SELECT id, submission_id, reviewer_id, stage, dims, total, verdict, comment, created_at, updated_at FROM scores;
DROP TABLE scores;
ALTER TABLE scores_new RENAME TO scores;
""")
        conn.execute("PRAGMA foreign_keys=ON")
        _split_legacy_final_scores(conn)


def _split_legacy_final_scores(conn: sqlite3.Connection) -> None:
    """旧版 final 阶段一行同时含分类分与 VBA 分：拆出 review（复审分类分）行，final 行仅保留 VBA。"""
    import json as _json

    from scoring import ADAPT_DIMS, ORIGINAL_DIMS

    cat_keys = {d["key"] for d in ORIGINAL_DIMS} | {d["key"] for d in ADAPT_DIMS}
    rows = conn.execute("SELECT * FROM scores WHERE stage='final'").fetchall()
    for r in rows:
        try:
            dims = _json.loads(r["dims"] or "{}")
        except (ValueError, TypeError):
            continue
        cat = {k: v for k, v in dims.items() if k in cat_keys}
        if not cat:
            continue
        exists = conn.execute(
            "SELECT 1 FROM scores WHERE submission_id=? AND reviewer_id=? AND stage='review'",
            (r["submission_id"], r["reviewer_id"]),
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO scores(submission_id, reviewer_id, stage, dims, total, verdict, comment) "
                "VALUES(?,?, 'review', ?, ?, NULL, ?)",
                (r["submission_id"], r["reviewer_id"],
                 _json.dumps(cat, ensure_ascii=False),
                 round(sum(float(v) for v in cat.values()), 1), r["comment"]),
            )
        conn.execute(
            "UPDATE scores SET dims=?, total=? WHERE id=?",
            (_json.dumps({"vba": dims.get("vba", 0)}, ensure_ascii=False),
             float(dims.get("vba") or 0), r["id"]),
        )


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        with _conn_lock:
            if _conn is None:
                os.makedirs(os.path.dirname(Config.SQLITE_PATH), exist_ok=True)
                conn = sqlite3.connect(
                    Config.SQLITE_PATH, check_same_thread=False, timeout=30,
                    isolation_level=None,
                )
                conn.row_factory = lambda cur, row: {
                    col[0]: row[idx] for idx, col in enumerate(cur.description)
                }
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA busy_timeout=30000")
                conn.execute("PRAGMA synchronous=NORMAL")
                _conn = conn
    return _conn


@contextmanager
def get_conn():
    conn = _get_conn()
    _write_lock.acquire()
    try:
        conn.execute("BEGIN")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        _write_lock.release()


def init_db() -> None:
    conn = _get_conn()
    conn.executescript(SCHEMA)
    _migrate(conn)
    with get_conn() as c:
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (k, v))


# ---------------- settings ----------------
def get_setting(key: str, default: str = "") -> str:
    conn = _get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row and row["value"] is not None else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as c:
        c.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


def all_settings() -> dict:
    conn = _get_conn()
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}


# ---------------- users ----------------
def get_user_by_warfr_uid(warfr_uid: int) -> dict | None:
    conn = _get_conn()
    return conn.execute("SELECT * FROM ipoa_users WHERE warfr_uid=?", (warfr_uid,)).fetchone()


def get_user_by_username(username: str) -> dict | None:
    conn = _get_conn()
    return conn.execute(
        "SELECT * FROM ipoa_users WHERE lower(username)=lower(?)", (username.strip(),)
    ).fetchone()


def get_user(uid: int) -> dict | None:
    conn = _get_conn()
    return conn.execute("SELECT * FROM ipoa_users WHERE id=?", (uid,)).fetchone()


def create_local_user(*, username: str, password_hash: str, email: str = "") -> dict:
    """注册本地账户；站内首个用户自动成为超级管理员。"""
    role = "superadmin" if count_users() == 0 else "user"
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO ipoa_users(warfr_uid, username, display_name, email, "
            "password_hash, role, is_newcomer) VALUES(NULL, ?, ?, ?, ?, ?, 1)",
            (username.strip(), username.strip(), email.strip(), password_hash, role),
        )
        new_id = cur.lastrowid
    return get_user(new_id)


def upsert_user(*, warfr_uid: int, username: str, display_name: str,
                avatar: str | None, email: str | None) -> dict:
    """OAuth 登录时同步用户资料；新用户 is_newcomer=1（黑马突围奖依据）。"""
    conn = _get_conn()
    row = get_user_by_warfr_uid(warfr_uid)
    with get_conn() as c:
        if row:
            c.execute(
                "UPDATE ipoa_users SET username=?, display_name=?, avatar=?, email=? WHERE id=?",
                (username, display_name or username, avatar, email, row["id"]),
            )
        else:
            c.execute(
                "INSERT INTO ipoa_users(warfr_uid, username, display_name, avatar, email) "
                "VALUES(?,?,?,?,?)",
                (warfr_uid, username, display_name or username, avatar, email),
            )
    return get_user_by_warfr_uid(warfr_uid)


def set_role(uid: int, role: str) -> None:
    with get_conn() as c:
        c.execute("UPDATE ipoa_users SET role=? WHERE id=?", (role, uid))


def bind_warfr_identity(user_id: int, *, warfr_uid: int, display_name: str = "",
                        avatar: str | None = None, email: str | None = None) -> dict:
    """把 warfr 身份绑定到本地用户；email 仅在当前为空时写入。返回更新后的用户。"""
    with get_conn() as c:
        c.execute(
            "UPDATE ipoa_users SET warfr_uid=?, display_name=COALESCE(NULLIF(?, ''), display_name), "
            "avatar=COALESCE(?, avatar), "
            "email=CASE WHEN (email IS NULL OR email='') AND ? IS NOT NULL AND ? != '' THEN ? ELSE email END "
            "WHERE id=?",
            (warfr_uid, display_name, avatar, email, email, email, user_id),
        )
    return get_user(user_id)


def unbind_warfr_identity(user_id: int) -> dict:
    """解除 warfr 绑定（warfr_uid 置 NULL）。返回更新后的用户。"""
    with get_conn() as c:
        c.execute("UPDATE ipoa_users SET warfr_uid=NULL WHERE id=?", (user_id,))
    return get_user(user_id)


REVIEW_STAGES = ("prelim", "review", "final")
REVIEW_STAGE_LABELS = {"prelim": "初审审核员", "review": "复审审核员", "final": "终审审核员"}


def parse_review_stages(raw) -> list[str]:
    import json as _json
    if isinstance(raw, list):
        vals = raw
    else:
        try:
            vals = _json.loads(raw or "[]")
        except (ValueError, TypeError):
            vals = []
    return [s for s in vals if s in REVIEW_STAGES]


def set_review_stages(uid: int, stages: list[str]) -> None:
    import json as _json
    clean = [s for s in stages if s in REVIEW_STAGES]
    with get_conn() as c:
        c.execute("UPDATE ipoa_users SET review_stages=? WHERE id=?",
                  (_json.dumps(clean, ensure_ascii=False), uid))


def set_banned(uid: int, banned: bool) -> None:
    with get_conn() as c:
        c.execute("UPDATE ipoa_users SET is_banned=? WHERE id=?", (1 if banned else 0, uid))


def list_users() -> list[dict]:
    conn = _get_conn()
    return list(conn.execute("SELECT * FROM ipoa_users ORDER BY id ASC"))


def count_users() -> int:
    conn = _get_conn()
    return int(conn.execute("SELECT COUNT(*) AS c FROM ipoa_users").fetchone()["c"])


ROLE_WEIGHT = {"user": 0, "reviewer": 1, "admin": 2, "superadmin": 3}
ROLE_LABELS = {"user": "参赛选手", "reviewer": "审核员", "admin": "管理员", "superadmin": "超级管理员"}


def serialize_user(u: dict) -> dict:
    return {
        "id": u["id"],
        "warfr_uid": u["warfr_uid"],
        "login_type": "local" if not u.get("warfr_uid") else "warfr",
        "username": u["username"],
        "display_name": u["display_name"],
        "avatar": u.get("avatar"),
        "email": u.get("email"),
        "qq": u.get("qq"),
        "role": u["role"],
        "role_label": ROLE_LABELS.get(u["role"], u["role"]),
        "role_weight": ROLE_WEIGHT.get(u["role"], 0),
        "is_newcomer": bool(u.get("is_newcomer")),
        "is_banned": bool(u.get("is_banned")),
        "review_stages": parse_review_stages(u.get("review_stages")),
        "review_stage_labels": [REVIEW_STAGE_LABELS[s] for s in parse_review_stages(u.get("review_stages"))],
        "created_at": str(u["created_at"]),
    }


# ---------------- notifications ----------------
def create_notification(user_id: int, title: str, body: str = "", link: str = "") -> int:
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO ipoa_notifications(user_id, title, body, link) VALUES(?,?,?,?)",
            (user_id, title, body, link),
        )
        return cur.lastrowid


def list_notifications(user_id: int, limit: int = 50) -> list[dict]:
    """新在前。"""
    conn = _get_conn()
    return list(conn.execute(
        "SELECT * FROM ipoa_notifications WHERE user_id=? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ))


def unread_count(user_id: int) -> int:
    conn = _get_conn()
    return int(conn.execute(
        "SELECT COUNT(*) AS c FROM ipoa_notifications WHERE user_id=? AND read=0",
        (user_id,),
    ).fetchone()["c"])


def mark_read(notif_id: int, user_id: int) -> bool:
    """校验归属；返回是否真的命中了一条通知。"""
    with get_conn() as c:
        cur = c.execute(
            "UPDATE ipoa_notifications SET read=1 WHERE id=? AND user_id=?",
            (notif_id, user_id),
        )
        return cur.rowcount > 0


def mark_all_read(user_id: int) -> None:
    with get_conn() as c:
        c.execute("UPDATE ipoa_notifications SET read=1 WHERE user_id=?", (user_id,))
