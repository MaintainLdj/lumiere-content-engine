"""把 LLM 提炼的视觉要点转换成豆包生图的 prompt。

visual_points 是中文描述（如「核心成分解析：透明质酸·神经酰胺·角鲨烷」），
豆包生图需要更具体的视觉提示词。这里统一包装成小红书信息图卡片风格。
"""

from __future__ import annotations

# 通用风格前缀：小红书竖图 + 美妆调性 + 信息图卡片
_STYLE_PREFIX = (
    "小红书竖图信息图卡片，1080x1350 比例，柔和莫兰迪色系，大留白，圆角，"
    "细字体，美妆调性，专业感，简洁现代风格。"
    "画面用图标、色块、几何图形表达内容，文字用占位符或简短英文避免中文渲染错误。"
)

# 预设风格映射：key 是对外暴露的风格名，value 是生图 prompt 的风格包装说明。
# - ""          ：默认，沿用小红书信息图卡片风格（与工作流内行为一致）
# - "xhs"       ：同默认，显式指定小红书风格
# - "realistic" ：写实摄影风格
# - "illustration"：扁平插画风格
# - "none"      ：不做任何包装，prompt 原样直传（调用方自己控制完整 prompt）
STYLE_PRESETS: dict[str, str] = {
    "": _STYLE_PREFIX,
    "xhs": _STYLE_PREFIX,
    "realistic": "写实摄影风格，柔和自然光，高级感产品特写，浅景深，杂志级质感。",
    "illustration": "扁平插画风格，柔和配色，简洁图形化表达，适合知识科普卡片。",
    "none": "",
}


def to_image_prompt(visual_point: str, style: str = "") -> str:
    """把单个视觉要点转成豆包生图的 prompt。

    style 取值见 STYLE_PRESETS：默认""沿用小红书信息图风格；
    "none"表示原样直传；未知风格名直接报错，让调用方尽快发现拼写问题。
    另外如果 prompt 已经是包装过的（以“小红书竖图”开头），不再重复包装。
    """
    if style not in STYLE_PRESETS:
        raise ValueError(
            f"未知 style={style!r}，可选值："
            + ", ".join(repr(k) for k in STYLE_PRESETS)
        )

    # 已包装过的 prompt 直接返回，避免套两层风格描述
    if visual_point.startswith("小红书竖图"):
        return visual_point

    prefix = STYLE_PRESETS[style]
    if style == "none":
        return visual_point  # 原样直传

    return (
        f"{prefix}\n\n本张卡片主题：{visual_point}\n\n"
        "要求：标题区放主题，中间用图标和色块表达核心信息，底部留总结区域。"
    )


def to_image_prompts(visual_points: list[str], style: str = "") -> list[str]:
    """把多个视觉要点批量转成豆包生图 prompt（style 含义同 to_image_prompt）。"""
    return [to_image_prompt(p, style) for p in visual_points]
