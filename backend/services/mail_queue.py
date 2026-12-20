"""后台群发邮件队列与进度追踪。

- 每个群发任务单起一个 daemon 线程串行发送（SMTP 本身串行，避免瞬时打爆邮件服务）；
- 边发边更新进度字典，前端用 job_id 轮询 /api/admin/broadcast/progress；
- 不依赖 Flask 请求上下文：base_url 在入队时（请求线程内）捕获，供生成 logo 绝对地址。
"""
from __future__ import annotations

import threading
import time
import uuid
from typing import Optional

from services import mailer

# job_id -> {total, sent, failed, done, status, started_at, finished_at}
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()
_JOB_TTL = 60 * 30  # 完成后保留 30 分钟供前端读取


def _prune_jobs():
    now = time.time()
    stale = [
        jid
        for jid, j in _jobs.items()
        if j.get("done") and (now - j.get("finished_at", now)) > _JOB_TTL
    ]
    for jid in stale:
        _jobs.pop(jid, None)


def start_broadcast(
    emails: list[str],
    subject: str,
    html_body: str,
    *,
    base_url: str = "",
) -> str:
    """启动后台群发任务，立即返回 job_id。html_body 为可视化编辑器产出的内联 HTML。"""
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _prune_jobs()
        _jobs[job_id] = {
            "total": len(emails),
            "sent": 0,
            "failed": 0,
            "done": False,
            "status": "running",
            "started_at": time.time(),
            "finished_at": None,
        }

    def _run():
        site = mailer.db.get_setting("site_name", "IPOA 赛事系统")
        subj = f"【{site}】{subject}"
        text_body = f"{site}\n\n{subject}\n\n" + mailer.html_to_text(html_body)
        shell = mailer.render_broadcast_shell(subject, html_body, base_url=base_url)
        for e in emails:
            if not e:
                _bump(job_id, failed=True)
                continue
            if mailer.send_mail(e, subj, shell, text_body):
                _bump(job_id, sent=True)
            else:
                _bump(job_id, failed=True)
        with _jobs_lock:
            j = _jobs.get(job_id)
            if j:
                j["done"] = True
                j["status"] = "done"
                j["finished_at"] = time.time()

    t = threading.Thread(target=_run, name=f"ipoa-broadcast-{job_id[:8]}", daemon=True)
    t.start()
    return job_id


def _bump(job_id: str, *, sent: bool = False, failed: bool = False):
    with _jobs_lock:
        j = _jobs.get(job_id)
        if not j:
            return
        if sent:
            j["sent"] += 1
        if failed:
            j["failed"] += 1


def get_progress(job_id: str) -> Optional[dict]:
    """返回群发进度快照；未知 job_id 返回 None。"""
    with _jobs_lock:
        j = _jobs.get(job_id)
        if not j:
            return None
        processed = j["sent"] + j["failed"]
        total = j["total"] or 0
        percent = 100 if j["done"] else (round(processed / total * 100) if total else 100)
        return {
            "total": total,
            "sent": j["sent"],
            "failed": j["failed"],
            "processed": processed,
            "percent": percent,
            "done": j["done"],
            "status": j["status"],
        }
