"""WACLOS —— WARFR 自研的 Python 用户隐私保护引擎。

WACLOS 全称 WARFR Confidential Layer & Obfuscation Shield（WARFR 机密层与混淆护盾），
深度内嵌于平台的每一次请求与页面渲染，在数据采集、传输、存储、展示四个环节构建
纵深防御体系。本模块提供引擎元信息下发与统一隐私安全响应头注入。
"""
from __future__ import annotations

ENGINE_NAME = "WACLOS"
ENGINE_FULL_NAME = "WARFR Confidential Layer & Obfuscation Shield"
VERSION = "1.0.0"
VENDOR = "WARFR"
RUNTIME = "Python"

DESCRIPTION = (
    "WACLOS（WARFR Confidential Layer & Obfuscation Shield，沃盾机密层与混淆护盾）"
    "是 WARFR 自主研发的一款 Python 用户隐私保护引擎，深度内嵌于平台的每一次请求与"
    "页面渲染。引擎以“数据最小化、传输加密、全程脱敏、离屏遮蔽”为核心设计原则，"
    "在数据采集、传输、存储、展示四个环节构建纵深防御体系：传输层经 HTTPS（TLS）"
    "全程加密，并下发 HSTS、CSP、X-Frame-Options 等全套隐私安全响应头、为 Cookie "
    "附加 HttpOnly / SameSite / Secure 标志；存储层对口令执行 PBKDF2-SHA256 加盐"
    "哈希、对敏感凭证实行一次性令牌化；展示层对手机号、邮箱、IP 等信息动态脱敏，"
    "完整 IP 仅本人显式查看；接入层以滑块人机校验叠加登录失败锁定机制，拦截自动化"
    "爬虫、撞库与验证码穷举。当鼠标指针离开页面、窗口失焦或触发截图录屏快捷键等"
    "离屏场景时，WACLOS 会在渲染层瞬间叠加超高斯半径视觉遮蔽层并展示引擎标识，"
    "令旁观、投屏与录屏通常只能捕获到一团柔光，最大限度守护你的隐私数据。"
)

FEATURES = [
    "HTTPS（TLS）传输加密与 CSP/HSTS 全套隐私安全响应头",
    "手机号 / 邮箱 / IP 动态脱敏，完整 IP 仅本人显式查看",
    "口令 PBKDF2-SHA256 加盐哈希与一次性令牌化凭证",
    "滑块人机校验 + 登录失败锁定，拦截爬虫与撞库",
    "离屏 / 失焦 / 疑似录屏超高斯半径视觉遮蔽",
    "数据最小化采集，默认不收集多余信息",
]


# 主站 SPA / API 统一内容安全策略：
# - 脚本只允许同源（Vite 构建产物无内联脚本）；
# - 样式允许内联（Vue 动态 style 绑定）及 jsDelivr 上的自托管字体 CSS；
# - 图片 / 媒体允许 data:、blob: 与 https:（头像、外链图标）；
# - frame-ancestors 'none' 与 X-Frame-Options: DENY 双重防点击劫持。
CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: blob: https:; "
    "font-src 'self' data: https://cdn.jsdelivr.net; "
    "media-src 'self' blob:; "
    "connect-src 'self' ws: wss: https:; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


def security_headers() -> dict:
    """随主站每个响应下发的隐私安全响应头（不泄露任何用户数据）。"""
    return {
        "X-WACLOS-Protected": "1",
        "X-Privacy-Engine": f"{ENGINE_NAME}/{VERSION}",
        "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), browsing-topics=()",
        "X-DNS-Prefetch-Control": "off",
        "Content-Security-Policy": CSP,
    }


def public_info() -> dict:
    """下发给前端 /api/public/meta 的引擎公开信息（不含任何秘密）。"""
    return {
        "name": ENGINE_NAME,
        "full_name": ENGINE_FULL_NAME,
        "version": VERSION,
        "vendor": VENDOR,
        "runtime": RUNTIME,
        "description": DESCRIPTION,
        "features": FEATURES,
    }
