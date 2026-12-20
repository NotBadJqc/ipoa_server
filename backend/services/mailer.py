"""SMTP 邮件通知：配置读取、发送、HTML 模板与 notify_user 联动。

- 配置在管理后台 settings（smtp_* 键），465 走 SSL，587 走 starttls
- 业务侧统一调 notify_user()：先落库站内通知，再按需发邮件
- 邮件发送失败只记日志、不阻断业务（smtp-test 除外，用 strict 版回显错误）
"""
from __future__ import annotations

import re
import smtplib
import threading
from html import escape, unescape
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

import db
from services import ws_hub


def is_configured() -> bool:
    return (
        db.get_setting("smtp_enabled", "0") == "1"
        and bool(db.get_setting("smtp_host").strip())
        and bool(
            (db.get_setting("smtp_from_addr") or "").strip()
            or db.get_setting("smtp_user").strip()
        )
    )


def _deliver(to: str, subject: str, html: str, text: str = "") -> None:
    """底层发送（与 warfr 同款）：加密方式独立配置（ssl/starttls/none），
    SSL 与 STARTTLS 均使用系统证书上下文，starttls 握手后二次 ehlo。
    text 非空时附带纯文本备用正文。失败抛异常。"""
    import ssl

    host = db.get_setting("smtp_host").strip()
    username = db.get_setting("smtp_user").strip()
    password = db.get_setting("smtp_pass")
    from_addr = (db.get_setting("smtp_from_addr") or "").strip() or username
    from_name = (db.get_setting("smtp_from_name") or "").strip() \
        or db.get_setting("site_name", "IPOA 赛事系统")
    security = (db.get_setting("smtp_security", "ssl") or "ssl").strip().lower()
    default_port = 465 if security == "ssl" else 587
    try:
        port = int((db.get_setting("smtp_port") or "").strip() or default_port)
    except ValueError:
        port = default_port

    site = db.get_setting("site_name", "IPOA 赛事系统")
    if text:
        msg = MIMEMultipart("alternative")
        msg.attach(MIMEText(text, "plain", "utf-8"))
        msg.attach(MIMEText(html, "html", "utf-8"))
    else:
        msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr((str(Header(from_name, "utf-8")), from_addr))
    msg["To"] = to

    if security == "ssl":
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, timeout=15, context=ctx) as server:
            if username:
                server.login(username, password)
            server.sendmail(from_addr, [to], msg.as_string())
    else:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            if security == "starttls":
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if username:
                server.login(username, password)
            server.sendmail(from_addr, [to], msg.as_string())


def send_mail(to: str, subject: str, html: str, text: str = "") -> bool:
    """同步发送；异常吞掉返回 False（记日志），不阻断业务。"""
    try:
        _deliver(to, subject, html, text)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[mailer] 发送邮件失败 to={to}: {e}")
        return False


def send_mail_strict(to: str, subject: str, html: str, text: str = "") -> None:
    """同步发送，失败抛异常（供 /api/admin/smtp-test 回显错误）。"""
    _deliver(to, subject, html, text)


def render_notify_html(title: str, body: str = "", link: str = "") -> str:
    """通知模板：与群发外壳一致的卡片样式（品牌栏 + 正文 + 页脚，GitHub light 风格）。"""
    site = db.get_setting("site_name", "IPOA 赛事系统")
    btn = ""
    if link:
        btn = (
            f'<p style="margin:24px 0 0"><a href="{escape(link)}" '
            'style="display:inline-block;padding:10px 24px;background:#2563eb;color:#fff;'
            'text-decoration:none;border-radius:6px;font-size:14px">查看详情</a></p>'
        )
    return f"""\
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f6f8fa;-webkit-font-smoothing:antialiased;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,'PingFang SC','Microsoft YaHei',sans-serif;color:#1f2328;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f8fa;padding:40px 0;">
    <tr><td align="center">
      <table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:94%;background:#ffffff;border:1px solid #d0d7de;border-radius:12px;overflow:hidden;">
        <tr><td style="padding:16px 28px;background:#f6f8fa;border-bottom:1px solid #d0d7de;">
          <table role="presentation" cellpadding="0" cellspacing="0"><tr>
            {_brand_cells(site)}
          </tr></table>
        </td></tr>
        <tr><td style="padding:28px 30px 10px;">
          <h1 style="margin:0 0 14px;font-size:20px;font-weight:600;line-height:1.3;color:#1f2328;">{escape(title)}</h1>
          <p style="margin:0;font-size:14px;line-height:1.8;color:#4b5563">{escape(body).replace(chr(10), '<br>')}</p>
          {btn}
        </td></tr>
        <tr><td style="padding:20px 30px 24px;border-top:1px solid #d0d7de;">
          <p style="margin:0;font-size:12px;line-height:1.6;color:#8c959f;">
            本邮件由 {escape(site)} 系统自动发送，请勿直接回复。<br/>&copy; {escape(site)}
          </p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


def send_notify_mail(to: str, title: str, body: str = "", link: str = "") -> bool:
    site = db.get_setting("site_name", "IPOA 赛事系统")
    return send_mail(to, f"【{site}】{title}", render_notify_html(title, body, link))


def notify_user(user_id: int, title: str, body: str = "", link: str = "",
                *, background: bool = False) -> None:
    """落库站内通知；用户有邮箱且已配置 SMTP 时再发邮件。

    background=True 时邮件在后台线程发送（广播场景避免阻塞响应）。
    """
    db.create_notification(user_id, title, body, link)
    # WebSocket 实时提醒在线用户（弹窗 + 刷新铃铛；离线则前端轮询兜底）
    try:
        ws_hub.push(user_id, {"type": "notify", "title": title, "body": body, "link": link})
    except Exception:  # noqa: BLE001
        pass
    if not is_configured():
        return
    u = db.get_user(user_id)
    email = (u.get("email") or "").strip() if u else ""
    if not email:
        return
    if background:
        threading.Thread(
            target=send_notify_mail, args=(email, title, body, link), daemon=True,
        ).start()
    else:
        send_notify_mail(email, title, body, link)


# ============================================================
# 群发邮件（可视化编辑器产出 HTML）
# ============================================================
def html_to_text(html: str) -> str:
    """可视化邮件 HTML → 纯文本（text/plain 备用正文 / 站内通知摘要）。"""
    if not html:
        return ""
    t = re.sub(r"(?i)<br\s*/?>", "\n", html)
    t = re.sub(r"(?i)</(p|div|tr|table|h[1-6]|ul|ol|li)>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = unescape(t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _abs_url(path: str, base_url: str = "") -> str:
    """邮件客户端没有站点上下文，相对路径必须拼成绝对地址。
    优先级：显式 base_url > site_base_url 设置 > 当前请求上下文。"""
    path = (path or "").strip()
    if not path:
        return ""
    if path.startswith("http"):
        return path
    base = (base_url or db.get_setting("site_base_url") or "").strip().rstrip("/")
    if not base:
        try:
            from flask import has_request_context, request

            if has_request_context():
                base = request.host_url.rstrip("/")
        except Exception:  # noqa: BLE001
            base = ""
    if not base:
        return ""
    return f"{base}{path}" if path.startswith("/") else f"{base}/{path}"


def _logo_url(base_url: str = "") -> str:
    return _abs_url(db.get_setting("site_logo"), base_url)


def _favicon_url(base_url: str = "") -> str:
    return _abs_url(db.get_setting("site_favicon"), base_url)


def _brand_cells(site: str, base_url: str = "") -> str:
    """品牌栏单元格：有 site_logo 用 logo，否则用 favicon 圆角小图标，
    都没有时只显示系统名文字。"""
    icon = ""
    logo = _logo_url(base_url)
    if logo:
        icon = (
            f'<img src="{escape(logo)}" alt="{escape(site)}" width="28" height="28" '
            'style="display:block;border:0;border-radius:6px;object-fit:contain;" />'
        )
    else:
        favicon = _favicon_url(base_url)
        if favicon:
            icon = (
                f'<img src="{escape(favicon)}" alt="{escape(site)}" width="22" height="22" '
                'style="display:block;border:0;border-radius:5px;object-fit:contain;" />'
            )
    icon_td = (
        f'<td style="vertical-align:middle;padding-right:10px;">{icon}</td>' if icon else ""
    )
    return (
        icon_td
        + f'<td style="vertical-align:middle;font-size:15px;font-weight:600;'
          f'color:#1f2328;">{escape(site)}</td>'
    )


def render_broadcast_shell(subject: str, body_html: str, *, base_url: str = "") -> str:
    """群发外层容器：浅灰底 + 白色卡片 + 顶部品牌栏 + 页脚（GitHub 风格）。"""
    site = db.get_setting("site_name", "IPOA 赛事系统")
    return f"""\
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f6f8fa;-webkit-font-smoothing:antialiased;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,'PingFang SC','Microsoft YaHei',sans-serif;color:#1f2328;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f8fa;padding:40px 0;">
    <tr><td align="center">
      <table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:94%;background:#ffffff;border:1px solid #d0d7de;border-radius:12px;overflow:hidden;">
        <tr><td style="padding:16px 28px;background:#f6f8fa;border-bottom:1px solid #d0d7de;">
          <table role="presentation" cellpadding="0" cellspacing="0"><tr>
            {_brand_cells(site, base_url)}
          </tr></table>
        </td></tr>
        <tr><td style="padding:28px 30px 10px;">
          <h1 style="margin:0 0 14px;font-size:20px;font-weight:600;line-height:1.3;color:#1f2328;">{escape(subject)}</h1>
          {body_html}
        </td></tr>
        <tr><td style="padding:20px 30px 24px;border-top:1px solid #d0d7de;">
          <p style="margin:0;font-size:12px;line-height:1.6;color:#8c959f;">
            此邮件由系统自动发送，请勿直接回复。<br/>&copy; {escape(site)}
          </p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""
