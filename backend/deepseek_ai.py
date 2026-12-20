"""DeepSeek 开放平台集成：提交作品后自动评分。

流程：作品简介 + 截图（vision 消息格式，base64）→ DeepSeek →
严格按评分标准返回 JSON：{score, max, comment, dims: [{name, score, max, comment}], pass}
若模型不支持图片输入，自动降级为纯文本评分。
"""
from __future__ import annotations

import base64
import json
import re
import threading

import requests

import db
import scoring
from config import Config


class DeepSeekError(Exception):
    pass


def _chat(messages: list, model: str, temperature: float = 0.3) -> str:
    key = Config.DEEPSEEK_API_KEY or db.get_setting("deepseek_api_key")
    if not key:
        raise DeepSeekError("未配置 DeepSeek API Key")
    try:
        resp = requests.post(
            f"{Config.DEEPSEEK_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": 4096,
                "response_format": {"type": "json_object"},
            },
            timeout=180,
        )
    except requests.RequestException as e:
        raise DeepSeekError(f"请求 DeepSeek 失败：{e}") from e
    if resp.status_code != 200:
        raise DeepSeekError(f"DeepSeek 返回 {resp.status_code}：{resp.text[:300]}")
    return resp.json()["choices"][0]["message"]["content"]


def _image_data_url(url: str) -> str | None:
    """下载截图并转 base64 data URL；失败返回 None。"""
    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code != 200 or not resp.content:
            return None
        ctype = resp.headers.get("Content-Type", "image/png").split(";")[0]
        if not ctype.startswith("image/"):
            return None
        b64 = base64.b64encode(resp.content).decode("ascii")
        return f"data:{ctype};base64,{b64}"
    except requests.RequestException:
        return None


def _build_user_content(submission: dict) -> list | str:
    """文本 + 截图（vision 格式）。"""
    text = _build_prompt_text(submission)
    shots: list[str] = []
    try:
        shots = json.loads(submission.get("screenshots") or "[]")
    except (ValueError, TypeError):
        shots = []
    images = []
    for url in shots[:6]:
        data_url = _image_data_url(url)
        if data_url:
            images.append({"type": "image_url", "image_url": {"url": data_url}})
    if not images:
        return text
    content: list = [{"type": "text", "text": text}]
    content.extend(images)
    return content


def _build_prompt_text(submission: dict) -> str:
    work_type = submission.get("work_type") or "original"
    lines = [
        "请依据以下参赛作品信息进行评分。",
        "",
        f"作品名称：{submission.get('title', '')}",
        f"作品类型：{scoring.WORK_TYPE_LABELS.get(work_type, work_type)}",
    ]
    if work_type == "adapt" and submission.get("adapt_from"):
        lines.append(f"改编自：{submission['adapt_from']}")
    lines.append(f"制作/演示工具：{submission.get('tool', '')}")
    lines.append(f"是否含有 VBA 高级功能（宏/加载项/自动化等）：{'是' if submission.get('has_vba') else '否'}")
    lines.append(f"作品版本：{submission.get('version', '')}")
    lines.append("")
    lines.append("【作品介绍】")
    lines.append(submission.get("intro") or "（未填写）")
    lines.append("")
    lines.append("（已随附作品截图，如无法查看请仅依据文字信息评分）")
    lines.append("")
    lines.append(
        "请严格按照评分标准逐维度打分，并输出 JSON（不要输出任何其它文字）：\n"
        "{\n"
        '  "dims": [{"name": "维度名", "score": 数字, "max": 满分, "comment": "一句话评语"}],\n'
        '  "prelim_total": 数字,           // 通用基础评分合计（50分制）\n'
        f'  "prelim_pass": true或false,     // 通用基础评分是否高于 {scoring.PRELIM_PASS_LINE} 分\n'
        '  "category_total": 数字,         // 分类特色评分合计（50分制）\n'
        '  "vba_bonus": 数字,              // 附加 VBA 分（0-10，无依据给 0）\n'
        '  "score": 数字,                  // 最终总分（合计，封顶 100）\n'
        '  "comment": "总体评语，200 字以内，指出优点与最需要改进之处"\n'
        "}"
    )
    return "\n".join(lines)


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    m = re.search(r"\{[\s\S]*\}", raw)
    if m:
        raw = m.group(0)
    return json.loads(raw)


def score_submission(submission: dict) -> dict:
    """同步调用 DeepSeek 评分（供后台线程调用）。返回解析后的结果。"""
    wt = submission.get("work_type") or "original"
    category = scoring.category_dims(wt)
    standard = scoring.standard_text(db.get_setting("ai_standard"))
    system = (
        "你是 IPOA（界面生态 PPT OS 创意设计大赛）的 AI 初评助手，精通 PPT OS "
        "系统界面设计评审。你必须严格依据下面给出的评分标准打分，不得自行发明标准；"
        "先评通用基础 5 个维度（50 分制），再评该作品类型"
        f"（{'原创' if wt == 'original' else '改编'}）的分类特色 3 个维度（50 分制），"
        "分类维度为：" + "、".join(f"{d['name']}({d['max']})" for d in category) + "。"
        "评语使用中文，客观、具体、有建设性。\n\n"
        "===== 评分标准 =====\n" + standard
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": _build_user_content(submission)},
    ]
    # 先带图请求（若被拒绝/报错则降级为纯文本）
    try:
        raw = _chat(messages, Config.DEEPSEEK_VISION_MODEL)
    except DeepSeekError:
        messages[1]["content"] = _build_prompt_text(submission)
        raw = _chat(messages, Config.DEEPSEEK_MODEL)
    result = _parse_json(raw)
    # 兜底校验数值
    def _num(v, lo, hi, default=0.0):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return default
        return max(lo, min(hi, v))

    result["score"] = _num(result.get("score"), 0, 100)
    result["prelim_total"] = _num(result.get("prelim_total"), 0, 50)
    result["category_total"] = _num(result.get("category_total"), 0, 50)
    result["vba_bonus"] = _num(result.get("vba_bonus"), 0, 10)
    result["prelim_pass"] = bool(result.get("prelim_pass", result["prelim_total"] > scoring.PRELIM_PASS_LINE))
    result["dims"] = result.get("dims") if isinstance(result.get("dims"), list) else []
    result["comment"] = str(result.get("comment") or "")
    return result


def score_async(submission_id: int) -> None:
    """后台线程评分并写回。"""
    def _run():
        import json as _json

        from submissions_store import get_submission, update_submission

        update_submission(submission_id, ai_status="running")
        try:
            sub = get_submission(submission_id)
            result = score_submission(sub)
            update_submission(
                submission_id,
                ai_status="done",
                ai_score=result["score"],
                ai_comment=result["comment"],
                ai_detail=_json.dumps(result, ensure_ascii=False),
                ai_scored_at=None,
            )
        except Exception as e:  # noqa: BLE001
            update_submission(
                submission_id, ai_status="failed",
                ai_error=str(e)[:500],
            )

    threading.Thread(target=_run, daemon=True).start()
