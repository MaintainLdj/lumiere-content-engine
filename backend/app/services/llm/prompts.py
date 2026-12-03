"""Prompt 模板集中管理。

用 Jinja2 渲染，便于运营/产品直接改文案不动代码。
"""

from __future__ import annotations

# 合规红线禁用词（生成文案时需规避）
BANNED_WORDS: list[str] = [
    "最好", "第一", "顶级", "唯一", "全网最", "最佳",
    "治疗", "治愈", "药用", "特效", "消炎", "修复皮肤",
]

_SYSTEM = (
    "你是一位资深美妆内容编辑，深谙小红书和微信公众号的爆款逻辑。"
    "输出内容必须严格遵守中国美妆广告合规要求。"
    f"绝对禁止使用以下词汇：{','.join(BANNED_WORDS)}。"
    "禁止医疗暗示，禁止绝对化用词，禁止夸大宣传。"
)


def system_prompt() -> str:
    return _SYSTEM


def _build_reference_block(references: list[str] | None) -> str:
    """把知识库检索到的参考片段拼接成 prompt 注入段落。

    references 为空时返回空字符串，prompt 保持原样 ——
    这样 RAG 未启用 / 检索无结果 / 检索失败降级时，生成的 prompt 与之前完全一致。
    """
    if not references:
        return ""
    ref_lines = "\n".join(f"- {r}" for r in references)
    return (
        f"\n【知识库参考】以下是检索到的相关内容片段，"
        f"可借鉴角度、结构与表达，但禁止抄袭原文：\n{ref_lines}\n"
    )


def plan_topics_prompt(
    topic_direction: str,
    target_audience: str,
    references: list[str] | None = None,
) -> list[dict]:
    # RAG：把知识库检索到的参考选题/文章注入 prompt（无检索结果时为空段）
    ref_block = _build_reference_block(references)
    return [
        {"role": "system", "content": _SYSTEM},
        {
            "role": "user",
            "content": (
                f"目标受众：{target_audience}\n"
                f"内容方向：{topic_direction}\n"
                f"{ref_block}\n"
                "请生成 5 个美妆选题，要求：\n"
                "1. 标题 ≤ 25 字，带数字/疑问/对比/场景感\n"
                "2. 贴合目标受众痛点\n"
                "3. 适合小红书种草或公众号深度文\n\n"
                "严格按以下 JSON 数组格式输出，不要任何额外说明：\n"
                '["选题1", "选题2", "选题3", "选题4", "选题5"]'
            ),
        },
    ]


def write_draft_prompt(
    selected_topic: str,
    review_feedback: str = "",
    references: list[str] | None = None,
) -> list[dict]:
    revise = ""
    if review_feedback and review_feedback != "APPROVE":
        revise = (
            f"\n\n【审核修改意见】\n{review_feedback}\n"
            "请严格按上述意见重写，并在文章开头加一行引用：\n"
            "> 【根据意见已修改】\n"
        )

    # RAG：把知识库检索到的范文片段注入 prompt（无检索结果时为空段）
    ref_block = _build_reference_block(references)

    return [
        {"role": "system", "content": _SYSTEM},
        {
            "role": "user",
            "content": (
                f"选题：{selected_topic}\n"
                f"{ref_block}\n"
                "请撰写一篇美妆长文，要求：\n"
                "1. Markdown 格式，含 # 大标题、## 章节、### 小节\n"
                "2. 1500-2500 字，适合微信公众号\n"
                "3. 含代码块/表格/引用块等丰富排版（如适用）\n"
                "4. 语气亲切、专业、有干货\n"
                "5. 结尾加 `---` 分隔线和一句免责声明\n"
                f"{revise}"
            ),
        },
    ]


def extract_visuals_prompt(article_content: str) -> list[dict]:
    return [
        {"role": "system", "content": _SYSTEM},
        {
            "role": "user",
            "content": (
                "请从下面的美妆文章中提炼 5 个视觉要点，"
                "用于生成小红书信息图卡片（每个要点对应一张图）：\n\n"
                f"{article_content}\n\n"
                "要求：\n"
                "1. 第 1 个要点是封面图主题\n"
                "2. 后续要点是文章的核心知识点/步骤/对比\n"
                "3. 每个要点 ≤ 30 字，含「标题：内容」格式\n\n"
                "严格按 JSON 数组格式输出，不要任何额外说明：\n"
                '["要点1", "要点2", "要点3", "要点4", "要点5"]'
            ),
        },
    ]
