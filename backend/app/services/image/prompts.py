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


def to_image_prompt(visual_point: str) -> str:
    """把单个视觉要点转成豆包生图的 prompt。"""
    return f"{_STYLE_PREFIX}\n\n本张卡片主题：{visual_point}\n\n要求：标题区放主题，中间用图标和色块表达核心信息，底部留总结区域。"


def to_image_prompts(visual_points: list[str]) -> list[str]:
    """把多个视觉要点批量转成豆包生图 prompt。"""
    return [to_image_prompt(p) for p in visual_points]
