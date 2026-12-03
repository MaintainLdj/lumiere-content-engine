"""图片生成 MCP Server（端口 8001，配置项 MCP_IMAGE_PORT）。

暴露工具：
- generate_image        : 生成单张图片
- generate_images_batch : 批量并行生成多张图片

底层复用 app/services/image/ 的 Provider 抽象（ark=火山豆包 / mock=占位图），
跟主应用共用同一套 .env 配置，IMAGE_PROVIDER 切换即生效。

启动：cd backend && .venv/bin/python -m mcp_servers.image_server
"""

from __future__ import annotations

# 1. 最先导入公共层：模块加载时执行 load_dotenv，把 .env 注入进程环境
#    （必须发生在导入 langchain 相关模块之前）
from mcp_servers import common as _common  # noqa: F401

# 2. 再导入 MCP SDK 与业务模块
from mcp.server.fastmcp import FastMCP

from app.core.config import settings
from app.services.image import get_image_provider

# MCP Server 实例：对外名称 image-service，端口走 .env/默认配置
mcp = FastMCP(
    name="image-service",
    instructions=(
        "图片生成服务：输入图片描述 prompt 与可选的尺寸/风格参数，"
        "返回生成图片的 URL。"
    ),
    port=settings.MCP_IMAGE_PORT,
)


@mcp.tool()
async def generate_image(prompt: str, size: str = "", style: str = "") -> str:
    """生成一张图片，返回图片 URL。

    Args:
        prompt: 图片内容描述（中文即可），如「早 C 晚 A 护肤流程信息图」
        size: 图片尺寸，如 "1024x1024"；留空使用服务端默认配置
        style: 风格预设，可选 xhs(小红书信息图)/realistic(写实摄影)/
               illustration(扁平插画)/none(prompt 原样直传)；留空 = 默认小红书风格
    """
    provider = get_image_provider()
    # size 空串转 None：None 表示沿用服务端全局默认尺寸
    return await provider.generate_image(prompt, size=size or None, style=style)


@mcp.tool()
async def generate_images_batch(
    prompts: list[str], size: str = "", style: str = ""
) -> list[str]:
    """批量并行生成多张图片，返回 URL 列表（与 prompts 一一对应）。

    Args:
        prompts: 多个图片内容描述
        size: 图片尺寸；留空使用服务端默认
        style: 风格预设，可选值同 generate_image
    """
    provider = get_image_provider()
    return await provider.generate_images(prompts, size=size or None, style=style)


if __name__ == "__main__":
    # streamable-http 传输模式：端点 http://localhost:<port>/mcp
    mcp.run(transport="streamable-http")
