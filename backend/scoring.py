"""IPOA 评分标准（依据 gz/评分标准.mdx）—— 供 DeepSeek 提示词与评审表单共用。"""

# 通用基础评分（初审，50 分）——所有作品必评
PRELIM_DIMS = [
    {"key": "compliance", "name": "合规性与完整性", "max": 10,
     "hint": "内容合规无抄袭侵权；作品提交完整、资料齐全；无违规低俗元素。10页以下且无完整操作逻辑链≤5分且基础总分≤10；提交不完整6-8分；完成度高9分及以上。"},
    {"key": "consistency", "name": "一致性与设计系统", "max": 10,
     "hint": "全局色彩/字体/间距/圆角/阴影统一规范；组件与布局全局统一且有合理变体；图标插画风格统一。评判依据为组件参数是否有据可循。"},
    {"key": "visual", "name": "视觉语言与基础", "max": 10,
     "hint": "配色和谐、功能色准确、对比度达标；字体层级清晰；对齐精确、间距有系统节奏；图标插画质量高且风格协调。"},
    {"key": "animation", "name": "动画设计", "max": 10,
     "hint": "动画有意义、引导视线；时长恰当、缓动自然；同类动效统一；动效精致流畅贴合界面风格。"},
    {"key": "interaction", "name": "交互设计与可用性", "max": 10,
     "hint": "跳转正确无死胡同；反馈即时；演示顺序符合习惯；同类组件交互全局一致。"},
]
PRELIM_MAX = sum(d["max"] for d in PRELIM_DIMS)  # 50
PRELIM_PASS_LINE = 20  # 通用基础评分结果不超过 20 分的作品不进入下一阶段

# 分类特色评分（复审，50 分）
ORIGINAL_DIMS = [
    {"key": "creativity", "name": "设计创意与新颖性", "max": 20,
     "hint": "设计理念独特、有个人风格；视觉形式新颖；创意贴合主题落地自然。是否在系统界面领域提出差异化方案，而非单纯配色好看。"},
    {"key": "fidelity", "name": "界面还原适配性", "max": 15,
     "hint": "贴合真实系统界面布局逻辑与元素规范；元素设计规范、尺寸比例合理；页面切换与动画精准模拟系统交互流程无逻辑断层。"},
    {"key": "practicality", "name": "界面实用性", "max": 15,
     "hint": "功能定位清晰、贴合真实系统实用需求；无多余无效设计元素；整体呈现简洁实用无违和感。"},
]
ADAPT_DIMS = [
    {"key": "understanding", "name": "原作系统理解与保留度", "max": 15,
     "hint": "精准理解原作核心布局、功能逻辑、视觉特色；保留核心识别元素（核心按钮、菜单布局、主色调）；改编基于合理设计思考。"},
    {"key": "creativity", "name": "改编创意与合理性", "max": 20,
     "hint": "改编思路新颖、不局限原作框架；与真实系统需求有效结合不脱节；较原作有优化提升。"},
    {"key": "fusion", "name": "整体融合度", "max": 15,
     "hint": "改编元素与保留元素风格比例统一、无割裂；动画交互与原作逻辑匹配、过渡自然；整体无生硬拼接感。"},
]
CATEGORY_MAX = 50

# 附加分数（VBA，最高 10 分，加分后总分不超过 100）
VBA_MAX = 10
VBA_HINT = ("VBA 功能与 PPT 模拟的系统界面高度适配：无法运行或与主题无关 0 分；"
            "可运行但效果基础、关联性弱 1-4 分；含 1 项贴合系统的实用功能、交互基本流畅 5-7 分；"
            "功能完整且含 2 项及以上实用功能、交互流畅 8-10 分。")

WORK_TYPE_LABELS = {"original": "原创作品", "adapt": "改编作品"}

# 奖项比例（按通过初审作品总数向上取整；不足则各取 1 名）
AWARD_RATIOS = [
    {"key": "first", "name": "一等奖", "ratio": 0.10},
    {"key": "second", "name": "二等奖", "ratio": 0.10},
    {"key": "third", "name": "三等奖", "ratio": 0.20},
    {"key": "excellent", "name": "优秀奖", "ratio": 0.60},
]


def category_dims(work_type: str) -> list[dict]:
    return ORIGINAL_DIMS if work_type == "original" else ADAPT_DIMS


def standard_text(override: str = "") -> str:
    """完整评分标准文本（作为 DeepSeek 系统提示词的一部分）。"""
    if override.strip():
        return override.strip()
    lines = ["IPOA 赛事作品评分标准（满分 100 = 通用基础 50 + 分类特色 50 + 附加 ≤10）：", ""]
    lines.append("【一、通用基础评分（50 分，所有作品必评）】")
    for d in PRELIM_DIMS:
        lines.append(f"- {d['name']}（{d['max']} 分）：{d['hint']}")
    lines.append("注意：通用基础评分结果不超过 20 分的作品不予通过、不进入下一阶段评分；需明确标注「不予通过」并说明理由。")
    lines.append("")
    lines.append("【二、分类特色评分（50 分）】")
    lines.append("原创作品：")
    for d in ORIGINAL_DIMS:
        lines.append(f"- {d['name']}（{d['max']} 分）：{d['hint']}")
    lines.append("改编作品：")
    for d in ADAPT_DIMS:
        lines.append(f"- {d['name']}（{d['max']} 分）：{d['hint']}")
    lines.append("")
    lines.append("【三、附加分数（VBA，最高 10 分，不实现不扣分）】")
    lines.append(f"- {VBA_HINT}")
    lines.append("")
    lines.append("评分原则：基础分保底线（技术完成度与制作规范性）、分类分定高下（设计策略与内容合理性）；"
                 "严格按档次打分，避免主观审美偏好；加分后总分不得超过 100。")
    return "\n".join(lines)
